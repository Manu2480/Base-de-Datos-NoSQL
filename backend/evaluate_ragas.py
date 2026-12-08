# ENTREGA II
"""Automatic RAG pipeline evaluation with RAGAS (extra credit, §8 of project spec).

Runs at least 20 curated (pregunta, ground_truth) pairs through DermAssist's
real RAG pipeline (MongoDB Atlas Vector Search + jina-clip-v2 + Groq), logs
each RAG query in `consultas`, scores every response with RAGAS metrics:
  - faithfulness (0.0 – 1.0)
  - answer_relevancy (0.0 – 1.0)
  - context_recall (0.0 – 1.0)

Stores both the per-query RAGAS evaluation documents (with `id_consulta`,
`faithfulness`, `answer_relevancy`, `context_recall`, `modelo_eval`, `fecha`)
and an experiment summary document in `evaluaciones`, and writes a Markdown
report to `datos/conocimiento/evaluacion/resultados_ragas.md`.

Usage:
    pip install -r backend/requirements-ragas.txt
    python -m backend.evaluate_ragas
    python -m backend.evaluate_ragas --strategy fixed-size --top-k 4
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import ObjectId

from .ai import active_embedding_model, embed_texts, generate_answer
from .chunking import STRATEGIES
from .mongo import close_client, get_database

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

EVAL_DIR = Path(__file__).resolve().parents[1] / "datos" / "conocimiento" / "evaluacion"
DATASET_PATH = EVAL_DIR / "dataset_ragas.json"
METRIC_KEYS = ("faithfulness", "answer_relevancy", "context_recall")


def _clean_score(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return round(max(0.0, min(1.0, number)), 4)


def summarize_ragas(rows: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {"n_pares": len(rows)}
    for key in METRIC_KEYS:
        values = [row[key] for row in rows if isinstance(row.get(key), (int, float)) and math.isfinite(row[key])]
        summary[key] = round(sum(values) / len(values), 4) if values else None
        summary[f"{key}_validos"] = len(values)
    return summary


def build_query_evaluation_doc(
    *,
    experiment_id: str,
    strategy: str,
    embedding_model: str,
    eval_model: str,
    top_k: int,
    fecha: datetime,
    pair: dict[str, Any],
    consulta_id: ObjectId,
    scores: dict[str, float | None],
    answer: str,
    retrieved_files: list[str],
) -> dict[str, Any]:
    """Document stored in `evaluaciones` per RAGAS pair.

    Satisfies both the collection's `$jsonSchema` validator (`experimento_id`,
    `estrategia_chunking`, `modelo`, `metricas`, `fecha`) and the spec's §8.2
    fields (`id_consulta`, `faithfulness`, `answer_relevancy`, `context_recall`,
    `modelo_eval`, `fecha`).
    """
    metricas = {key: scores.get(key) for key in METRIC_KEYS}
    return {
        "experimento_id": f"{experiment_id}-{pair['id']}",
        "estrategia_chunking": strategy,
        "modelo": embedding_model,
        "tipo": "ragas",
        "top_k": top_k,
        "consulta_referencia_id": pair["id"],
        "id_consulta": consulta_id,
        "pregunta": pair["pregunta"],
        "ground_truth": pair["ground_truth"],
        "respuesta": answer,
        "documentos_recuperados": retrieved_files,
        "faithfulness": metricas["faithfulness"],
        "answer_relevancy": metricas["answer_relevancy"],
        "context_recall": metricas["context_recall"],
        "metricas": metricas,
        "modelo_eval": eval_model,
        "fecha": fecha,
    }


def render_ragas_report(
    *,
    experiment_id: str,
    strategy: str,
    embedding_model: str,
    rag_model: str,
    eval_model: str,
    top_k: int,
    rows: list[dict[str, Any]],
) -> str:
    summary = summarize_ragas(rows)

    def _fmt(val: float | None) -> str:
        return f"{val:.4f}" if isinstance(val, (int, float)) else "—"

    lines = [
        "# Resultados de evaluación automática con RAGAS (DermAssist)",
        "",
        f"Experimento `{experiment_id}` · estrategia `{strategy}` · `top_k={top_k}` · "
        f"embeddings `{embedding_model}` · LLM RAG `{rag_model}` · evaluador `{eval_model}` · "
        f"{len(rows)} pares `(pregunta, ground_truth)`.",
        "",
        "## Resumen global",
        "",
        "| Métrica | Promedio (0.0 – 1.0) | Evaluados válidos | Descripción |",
        "|---|---:|---:|---|",
        f"| **Faithfulness** | {_fmt(summary['faithfulness'])} | {summary['faithfulness_validos']}/{len(rows)} | Consistencia factual de la respuesta respecto al contexto recuperado. |",
        f"| **Answer Relevancy** | {_fmt(summary['answer_relevancy'])} | {summary['answer_relevancy_validos']}/{len(rows)} | Pertinencia y completitud de la respuesta frente a la pregunta original. |",
        f"| **Context Recall** | {_fmt(summary['context_recall'])} | {summary['context_recall_validos']}/{len(rows)} | Cobertura del contexto recuperado frente al `ground_truth` esperado. |",
        "",
        "## Detalle por par evaluado (R01–R20)",
        "",
        "| ID | Tema | Faithfulness | Answer Relevancy | Context Recall | `id_consulta` |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | {row.get('tema', '')} | {_fmt(row.get('faithfulness'))} | "
            f"{_fmt(row.get('answer_relevancy'))} | {_fmt(row.get('context_recall'))} | "
            f"`{row.get('id_consulta', '')}` |"
        )
    lines += [
        "",
        "## Trazabilidad en MongoDB Atlas",
        "",
        f"- Cada una de las {len(rows)} ejecuciones RAG quedó registrada en `consultas` (`experimento_id: \"{experiment_id}\"`).",
        f"- Cada evaluación individual (`id_consulta`, `faithfulness`, `answer_relevancy`, `context_recall`, `modelo_eval`, `fecha`) y el resumen global (`{experiment_id}`) quedaron guardados en `evaluaciones`.",
        "",
    ]
    return "\n".join(lines)


def _make_judge_llm(judge_model: str, groq_api_key: str) -> Any:
    from langchain_openai import ChatOpenAI
    from ragas.llms import LangchainLLMWrapper

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        return LangchainLLMWrapper(
            ChatOpenAI(
                model=judge_model,
                api_key=groq_api_key,
                base_url="https://api.groq.com/openai/v1",
                temperature=0,
                max_tokens=8192,
                extra_body={"reasoning_effort": "low"},
            ),
            bypass_n=True,
        )


def _score_single_sample(
    sample: Any,
    judge_model: str,
    groq_api_key: str,
    embeddings: Any,
    run_config: Any,
    *,
    retries: int = 3,
) -> dict[str, float | None]:
    from ragas import EvaluationDataset, evaluate
    from ragas.metrics import Faithfulness, LLMContextRecall, ResponseRelevancy

    scores: dict[str, float | None] = {key: None for key in METRIC_KEYS}
    for attempt in range(retries):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            all_metrics = [
                ("faithfulness", Faithfulness()),
                ("answer_relevancy", ResponseRelevancy(strictness=1)),
                ("context_recall", LLMContextRecall()),
            ]
        missing_metrics = [metric for key, metric in all_metrics if scores[key] is None]
        if not missing_metrics:
            break
        try:
            # Fresh ChatOpenAI client per evaluate() avoids closed asyncio loop errors.
            llm = _make_judge_llm(judge_model, groq_api_key)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", DeprecationWarning)
                result = evaluate(
                    dataset=EvaluationDataset(samples=[sample]),
                    metrics=missing_metrics,
                    llm=llm,
                    embeddings=embeddings,
                    run_config=run_config,
                    show_progress=False,
                    raise_exceptions=False,
                )
            record = result.to_pandas().to_dict(orient="records")[0]
            for key in METRIC_KEYS:
                if scores[key] is None and key in record:
                    cleaned = _clean_score(record[key])
                    if cleaned is not None:
                        scores[key] = cleaned
        except Exception as exc:
            logger.warning("Intento %s de RAGAS falló: %s", attempt + 1, exc)
        if any(scores[key] is None for key in METRIC_KEYS) and attempt < retries - 1:
            time.sleep(5.0 * (attempt + 1))
    return scores


def run(strategy: str = "fixed-size", top_k: int = 4, limit: int | None = None) -> Path:
    try:
        import ragas
        from ragas import RunConfig, SingleTurnSample
        from ragas.embeddings import BaseRagasEmbeddings
    except ImportError as exc:
        raise SystemExit(
            "RAGAS no está instalado. Instálelo con: pip install -r backend/requirements-ragas.txt"
        ) from exc

    from .main import SearchInput, _vector_search

    groq_api_key = os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        raise SystemExit("Configure GROQ_API_KEY en .env para ejecutar la evaluación RAGAS.")
    if strategy not in STRATEGIES:
        raise SystemExit(f"Estrategia no válida: {strategy}. Use una de {STRATEGIES}.")

    pairs = json.loads(DATASET_PATH.read_text(encoding="utf-8"))["pares"]
    if limit is not None:
        pairs = pairs[:limit]

    database = get_database()
    embedding_model = active_embedding_model()
    rag_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    judge_model = os.getenv("RAGAS_JUDGE_MODEL", rag_model)
    eval_model = f"ragas-{ragas.__version__} ({judge_model})"
    now = datetime.now(timezone.utc)
    experiment_id = f"ragas-{now:%Y%m%d-%H%M}-{strategy}"

    class _JinaRagasEmbeddings(BaseRagasEmbeddings):
        def embed_query(self, text: str) -> list[float]:
            return embed_texts([text], as_query=True)[0]

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            return embed_texts(texts, as_query=False)

        async def aembed_query(self, text: str) -> list[float]:
            return self.embed_query(text)

        async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
            return self.embed_documents(texts)

    embeddings = _JinaRagasEmbeddings()
    run_config = RunConfig(max_workers=1, max_retries=5, timeout=120)

    rows: list[dict[str, Any]] = []
    for index, pair in enumerate(pairs, start=1):
        question = pair["pregunta"]
        started = time.perf_counter()
        query_vector = embed_texts([question], as_query=True)[0]
        request = SearchInput(query=question, estrategia_chunking=strategy, top_k=top_k)
        contexts = _vector_search(query_vector, request)
        answer = generate_answer(question, contexts) if contexts else "No se encontró contexto pertinente."
        latency = round((time.perf_counter() - started) * 1000, 1)

        consulta_res = database["consultas"].insert_one(
            {
                "texto": question,
                "modo": "rag",
                "estrategia_chunking": strategy,
                "top_k": top_k,
                "modelo": embedding_model,
                "origen": "experimento",
                "experimento_id": experiment_id,
                "consulta_referencia_id": pair["id"],
                "latencia_ms": latency,
                "fecha": now,
                "filtros": {},
                "resultados": [
                    {
                        "rank": rank,
                        "score": float(item.get("score") or 0.0),
                        "chunk_id": ObjectId(item["_id"]),
                        "doc_id": ObjectId(item["doc_id"]),
                        "nombre_archivo": item.get("nombre_archivo") or "",
                    }
                    for rank, item in enumerate(contexts, start=1)
                ],
            }
        )
        consulta_id = consulta_res.inserted_id

        sample = SingleTurnSample(
            user_input=question,
            response=answer,
            retrieved_contexts=[item.get("chunk_texto") or "" for item in contexts],
            reference=pair["ground_truth"],
        )
        scores = _score_single_sample(sample, judge_model, groq_api_key, embeddings, run_config)
        retrieved_files = [item.get("nombre_archivo") or "" for item in contexts]

        eval_doc = build_query_evaluation_doc(
            experiment_id=experiment_id,
            strategy=strategy,
            embedding_model=embedding_model,
            eval_model=eval_model,
            top_k=top_k,
            fecha=now,
            pair=pair,
            consulta_id=consulta_id,
            scores=scores,
            answer=answer,
            retrieved_files=retrieved_files,
        )
        database["evaluaciones"].replace_one(
            {"experimento_id": eval_doc["experimento_id"], "estrategia_chunking": strategy},
            eval_doc,
            upsert=True,
        )

        row = {
            "id": pair["id"],
            "tema": pair.get("tema", ""),
            "id_consulta": str(consulta_id),
            "latencia_ms": latency,
            **scores,
        }
        rows.append(row)
        logger.info(
            "[%s/%s] %s -> faithfulness=%s, answer_relevancy=%s, context_recall=%s",
            index,
            len(pairs),
            pair["id"],
            scores["faithfulness"],
            scores["answer_relevancy"],
            scores["context_recall"],
        )
        time.sleep(1.0)

    summary = summarize_ragas(rows)
    database["evaluaciones"].replace_one(
        {"experimento_id": experiment_id, "estrategia_chunking": strategy},
        {
            "experimento_id": experiment_id,
            "estrategia_chunking": strategy,
            "modelo": embedding_model,
            "tipo": "ragas_resumen",
            "modelo_eval": eval_model,
            "top_k": top_k,
            "fecha": now,
            "faithfulness": summary["faithfulness"],
            "answer_relevancy": summary["answer_relevancy"],
            "context_recall": summary["context_recall"],
            "metricas": summary,
            "por_consulta": rows,
        },
        upsert=True,
    )

    report = render_ragas_report(
        experiment_id=experiment_id,
        strategy=strategy,
        embedding_model=embedding_model,
        rag_model=rag_model,
        eval_model=eval_model,
        top_k=top_k,
        rows=rows,
    )
    report_path = EVAL_DIR / "resultados_ragas.md"
    report_path.write_text(report, encoding="utf-8")
    print(report)
    logger.info("Evaluación RAGAS %s guardada en evaluaciones (%s docs + resumen) y %s.", experiment_id, len(rows), report_path.name)
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluación automática del pipeline RAG con RAGAS.")
    parser.add_argument("--strategy", default="fixed-size", choices=STRATEGIES)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    run(strategy=args.strategy, top_k=args.top_k, limit=args.limit)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        logger.exception("La evaluación RAGAS falló.")
        sys.exit(1)
    finally:
        close_client()
