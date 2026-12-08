"""Chunking experiment: compare fixed-size, sentence-aware and semantic retrieval.

For every query in datos/conocimiento/evaluacion/consultas_referencia.json and
every strategy, it runs the same vector search (same model, same top_k, only
the strategy filter changes) and measures:

- Hit@1, Hit@3, Hit@k: a chunk from a relevant document appears in the top n.
- MRR: mean of 1 / rank of the first relevant chunk (0 if none).
- Hit pasaje@k: a retrieved chunk contains the whole expected passage, i.e. the
  answer was not split between chunks.
- Chunk count and words per chunk, from the chunks collection.

Each query is stored in `consultas` (retrieved chunks, score, rank, hits) and
each strategy summary in `evaluaciones`. A Markdown report is written next to
the reference set.

Usage (after python -m backend.load_conocimiento):
    python -m backend.evaluate_chunking            # top_k = 5
    python -m backend.evaluate_chunking --top-k 10
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId

from .ai import active_embedding_model, embed_texts
from .chunking import STRATEGIES
from .mongo import close_client, get_database

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

EVAL_DIR = Path(__file__).resolve().parents[1] / "datos" / "conocimiento" / "evaluacion"
REFERENCE_PATH = EVAL_DIR / "consultas_referencia.json"


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def first_relevant_rank(results: list[dict[str, Any]], relevant: set[str]) -> int | None:
    for rank, item in enumerate(results, start=1):
        if item.get("nombre_archivo") in relevant:
            return rank
    return None


def passage_found(results: list[dict[str, Any]], passage: str) -> bool:
    target = normalize(passage)
    return any(target in normalize(item.get("chunk_texto") or "") for item in results)


def score_query(results: list[dict[str, Any]], reference: dict[str, Any]) -> dict[str, Any]:
    relevant = set(reference["documentos_relevantes"])
    rank = first_relevant_rank(results, relevant)
    return {
        "rank_primer_relevante": rank,
        "hit@1": rank is not None and rank <= 1,
        "hit@3": rank is not None and rank <= 3,
        "hit@k": rank is not None,
        "rr": 1.0 / rank if rank else 0.0,
        "hit_pasaje": passage_found(results, reference["pasaje"]),
    }


def summarize(rows: list[dict[str, Any]]) -> dict[str, float]:
    n = len(rows) or 1
    return {
        "hit@1": round(sum(row["hit@1"] for row in rows) / n, 3),
        "hit@3": round(sum(row["hit@3"] for row in rows) / n, 3),
        "hit@k": round(sum(row["hit@k"] for row in rows) / n, 3),
        "mrr": round(sum(row["rr"] for row in rows) / n, 3),
        "hit_pasaje@k": round(sum(row["hit_pasaje"] for row in rows) / n, 3),
    }


def chunk_stats(database, model: str) -> dict[str, dict[str, float]]:
    pipeline = [
        {"$match": {"modelo": model}},
        {
            "$project": {
                "estrategia_chunking": 1,
                "palabras": {"$size": {"$split": [{"$trim": {"input": "$chunk_texto"}}, " "]}},
            }
        },
        {
            "$group": {
                "_id": "$estrategia_chunking",
                "n_chunks": {"$sum": 1},
                "palabras_promedio": {"$avg": "$palabras"},
                "palabras_min": {"$min": "$palabras"},
                "palabras_max": {"$max": "$palabras"},
            }
        },
    ]
    return {
        row["_id"]: {
            "n_chunks": row["n_chunks"],
            "palabras_promedio": round(row["palabras_promedio"], 1),
            "palabras_min": row["palabras_min"],
            "palabras_max": row["palabras_max"],
        }
        for row in database["chunks"].aggregate(pipeline)
    }


def run(top_k: int) -> Path:
    # Imported here so the module can be unit-tested without FastAPI startup.
    from .main import SearchInput, _vector_search

    reference = json.loads(REFERENCE_PATH.read_text(encoding="utf-8"))["consultas"]
    database = get_database()
    model = active_embedding_model()
    now = datetime.now(timezone.utc)
    experiment_id = f"{now:%Y%m%d-%H%M}-{model}-k{top_k}"
    stats = chunk_stats(database, model)
    if not stats:
        raise SystemExit(
            f"No hay chunks con el modelo {model}. Ejecute antes: python -m backend.load_conocimiento"
        )

    query_vectors = embed_texts([item["consulta"] for item in reference], as_query=True)
    per_strategy: dict[str, list[dict[str, Any]]] = {}
    logging.getLogger("backend.main").setLevel(logging.ERROR)  # silence local-search fallback warnings
    for strategy in STRATEGIES:
        rows = []
        for item, vector in zip(reference, query_vectors):
            request = SearchInput(query=item["consulta"], estrategia_chunking=strategy, top_k=top_k)
            started = time.perf_counter()
            results = _vector_search(vector, request)
            latency = round((time.perf_counter() - started) * 1000, 1)
            scored = score_query(results, item)
            rows.append({"id": item["id"], **scored, "latencia_ms": latency})
            database["consultas"].insert_one(
                {
                    "texto": item["consulta"],
                    "modo": "vector",
                    "estrategia_chunking": strategy,
                    "top_k": top_k,
                    "modelo": model,
                    "origen": "experimento",
                    "experimento_id": experiment_id,
                    "consulta_referencia_id": item["id"],
                    "latencia_ms": latency,
                    "fecha": now,
                    "filtros": {},
                    "resultados": [
                        {
                            "rank": rank,
                            "score": float(result.get("score") or 0.0),
                            "chunk_id": ObjectId(result["_id"]),
                            "doc_id": ObjectId(result["doc_id"]),
                            "nombre_archivo": result.get("nombre_archivo") or "",
                        }
                        for rank, result in enumerate(results, start=1)
                    ],
                    "hit_documento": scored["hit@k"],
                    "hit_pasaje": scored["hit_pasaje"],
                }
            )
        per_strategy[strategy] = rows
        database["evaluaciones"].replace_one(
            {"experimento_id": experiment_id, "estrategia_chunking": strategy},
            {
                "experimento_id": experiment_id,
                "estrategia_chunking": strategy,
                "modelo": model,
                "top_k": top_k,
                "fecha": now,
                "metricas": {**summarize(rows), **stats.get(strategy, {})},
                "por_consulta": rows,
            },
            upsert=True,
        )

    report = render_report(experiment_id, model, top_k, reference, per_strategy, stats)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    path = EVAL_DIR / f"resultados_{model}.md"
    path.write_text(report, encoding="utf-8")
    print(report)
    logger.info("Experimento %s guardado en consultas, evaluaciones y %s.", experiment_id, path.name)
    return path


def _mark(value: bool) -> str:
    return "✔" if value else "✘"


def render_report(
    experiment_id: str,
    model: str,
    top_k: int,
    reference: list[dict[str, Any]],
    per_strategy: dict[str, list[dict[str, Any]]],
    stats: dict[str, dict[str, float]],
) -> str:
    lines = [
        f"# Resultados del experimento de chunking ({model})",
        "",
        f"Experimento `{experiment_id}` · modelo de embeddings `{model}` · top_k = {top_k} · "
        f"{len(reference)} consultas · sin filtro de idioma.",
        "",
        "## Resumen por estrategia",
        "",
        f"| Estrategia | Chunks | Palabras/chunk (prom · mín–máx) | Hit@1 | Hit@3 | Hit@{top_k} | MRR | Pasaje completo@{top_k} |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for strategy, rows in per_strategy.items():
        summary = summarize(rows)
        stat = stats.get(strategy, {})
        lines.append(
            f"| {strategy} | {stat.get('n_chunks', 0)} | {stat.get('palabras_promedio', 0)} · "
            f"{stat.get('palabras_min', 0)}–{stat.get('palabras_max', 0)} | {summary['hit@1']:.2f} | "
            f"{summary['hit@3']:.2f} | {summary['hit@k']:.2f} | {summary['mrr']:.2f} | {summary['hit_pasaje@k']:.2f} |"
        )
    lines += [
        "",
        "## Detalle por consulta",
        "",
        "Posición del primer chunk de un documento relevante (— si no aparece en el top_k) "
        "y si algún chunk recuperado contiene el pasaje completo (✔/✘).",
        "",
        "| Consulta | " + " | ".join(per_strategy) + " |",
        "|---|" + "---|" * len(per_strategy),
    ]
    for index, item in enumerate(reference):
        cells = []
        for rows in per_strategy.values():
            row = rows[index]
            rank = row["rank_primer_relevante"] or "—"
            cells.append(f"{rank} · pasaje {_mark(row['hit_pasaje'])}")
        lines.append(f"| {item['id']} | " + " | ".join(cells) + " |")
    lines += [
        "",
        "## Cómo leerlo",
        "",
        "- **Hit@n**: proporción de consultas con al menos un chunk de un documento relevante entre los n primeros.",
        "- **MRR**: promedio de 1/posición del primer chunk relevante; premia recuperarlo arriba.",
        "- **Pasaje completo**: el chunk recuperado contiene el pasaje de referencia entero; "
        "mide si la estrategia partió la respuesta entre fragmentos.",
        "- Cada consulta quedó en la colección `consultas` (chunks, puntaje y posición) y cada resumen en `evaluaciones`.",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()
    run(args.top_k)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        logger.exception("El experimento de chunking falló.")
        sys.exit(1)
    finally:
        close_client()
