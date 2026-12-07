"""Generate datos/conocimiento/CORPUS.md: what the RAG corpus contains and where it comes from.

Counts documents by language, type and category, counts chunks per strategy
(fixed-size and sentence-aware are deterministic; semantic depends on the
embedding model, so it is read from MongoDB when MONGODB_URI is set), and lists
each cited source with its license status.

Usage:
    python scripts/resumen_corpus.py
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.chunking import chunk_text  # noqa: E402

CORPUS = ROOT / "datos" / "conocimiento" / "documentos_conocimiento.json"
OUTPUT = ROOT / "datos" / "conocimiento" / "CORPUS.md"

# Estado de licencia por dominio. "Verificar" = no se pudo confirmar; revisar
# los términos de uso del sitio antes de la entrega.
LICENCIAS = {
    "medlineplus.gov": (
        "Mixta: páginas de la NLM en dominio público; la enciclopedia (/ency/) es © A.D.A.M.",
        "Las páginas /ency/ no son reutilizables sin licencia; las de temas de salud sí, con atribución.",
    ),
    "mayoclinic.org": ("© Mayo Foundation, todos los derechos reservados", "Solo referencia citada; no copiar texto."),
    "niams.nih.gov": ("Dominio público (gobierno de EE. UU.)", "Reutilizable con atribución."),
    "cdc.gov": ("Dominio público (gobierno de EE. UU.)", "Reutilizable con atribución."),
    "cancer.gov": ("Dominio público (NCI, sumarios PDQ)", "Reutilizable con atribución."),
    "msdmanuals.com": ("© Merck & Co., todos los derechos reservados", "Solo referencia citada."),
    "who.int": ("© OMS; muchas publicaciones CC BY-NC-SA 3.0 IGO", "Verificar cada documento."),
    "kidshealth.org": ("© Nemours, todos los derechos reservados", "Solo referencia citada."),
    "ncbi.nlm.nih.gov": ("StatPearls: CC BY-NC-ND 4.0", "Uso no comercial, sin obras derivadas, con atribución."),
}
SIN_CONFIRMAR = ("Verificar", "Revisar términos de uso del sitio o de la revista.")


def miles(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def sources(document: dict) -> list[str]:
    text = document.get("fuente") or ""
    domains = [urlparse(url).netloc.replace("www.", "") for url in re.findall(r"https?://[^\s;,)]+", text)]
    if domains:
        return domains
    if "StatPearls" in text or "NCBI Bookshelf" in text:
        return ["ncbi.nlm.nih.gov"]
    return [text.strip() or "(sin fuente)"]


def semantic_counts() -> dict[str, int]:
    if not os.getenv("MONGODB_URI"):
        return {}
    try:
        from backend.mongo import close_client, get_database

        database = get_database()
        rows = database["chunks"].aggregate(
            [{"$group": {"_id": {"e": "$estrategia_chunking", "m": "$modelo"}, "n": {"$sum": 1}}}]
        )
        counts = {f"{row['_id']['e']} ({row['_id']['m']})": row["n"] for row in rows}
        close_client()
        return counts
    except Exception as exc:  # report generation must not fail on a missing DB
        print(f"Aviso: no se pudieron leer los chunks de MongoDB ({exc}).", file=sys.stderr)
        return {}


def main() -> None:
    documents = json.loads(CORPUS.read_text(encoding="utf-8"))
    by_language = Counter(item["idioma"] for item in documents)
    by_type = Counter((item["tipo_documento"], item["idioma"]) for item in documents)
    by_category = Counter(item.get("categoria") or "" for item in documents)
    topics = {item.get("tema") for item in documents if not (item.get("tema") or "").startswith("transversal")}
    words = sum(len(item["contenido_texto"].split()) for item in documents)

    fixed = sum(len(chunk_text(item["contenido_texto"], "fixed-size")) for item in documents)
    sentence = sum(len(chunk_text(item["contenido_texto"], "sentence-aware")) for item in documents)

    cited: dict[str, set[str]] = defaultdict(set)
    for item in documents:
        for source in sources(item):
            cited[source].add(item["nombre_archivo"])

    lines = [
        "# Corpus del RAG de DermAssist",
        "",
        "Generado con `python scripts/resumen_corpus.py` a partir de `documentos_conocimiento.json`.",
        "",
        "## Volumen",
        "",
        "| Medida | Valor |",
        "|---|---:|",
        f"| Documentos | {len(documents)} |",
        f"| En español / en inglés | {by_language['es']} / {by_language['en']} |",
        f"| Textos redactados (es / en) | {by_type[('Texto', 'es')]} / {by_type[('Texto', 'en')]} |",
        f"| Artículos y guías en PDF (es / en) | {by_type[('PDF', 'es')]} / {by_type[('PDF', 'en')]} |",
        f"| Afecciones cubiertas | {len(topics)} |",
        f"| Palabras en total | {miles(words)} |",
        f"| Chunks fixed-size (256 palabras, solape 32) | {miles(fixed)} |",
        f"| Chunks sentence-aware (5 oraciones, solape 1) | {miles(sentence)} |",
    ]
    for label, count in sorted(semantic_counts().items()):
        if label.startswith("semantic"):
            lines.append(f"| Chunks {label} | {miles(count)} |")
    lines += [
        "",
        "Los chunks semantic dependen del modelo de embeddings (umbral 0,8 entre oraciones consecutivas), "
        "por eso se cuentan desde MongoDB después de la ingesta.",
        "",
        "Documentos por categoría: "
        + ", ".join(f"{name or 'sin categoría'} ({count})" for name, count in by_category.most_common())
        + ".",
        "",
        "## Idioma (RF02)",
        "",
        "El corpus es bilingüe: el núcleo está en español y hay un resumen en inglés por afección, más artículos "
        "en inglés. jina-clip-v2 es multilingüe, así que una pregunta en español puede recuperar texto en inglés; "
        "el filtro `idioma` del índice vectorial permite restringirlo cuando se quiera.",
        "",
        "## Fuentes y licencias",
        "",
        "Los textos `.txt` resumen estas fuentes y las citan en el campo `fuente`. Para las fuentes con derechos "
        "reservados, el texto debe ser una redacción propia (paráfrasis con cita), no una copia literal. Los PDF "
        "son artículos y guías completos: se usan solo con fines académicos y no deben publicarse.",
        "",
        "| Fuente | Documentos que la citan | Licencia | Reutilización |",
        "|---|---:|---|---|",
    ]
    for source, files in sorted(cited.items(), key=lambda pair: (-len(pair[1]), pair[0])):
        license_text, reuse = LICENCIAS.get(source, SIN_CONFIRMAR)
        lines.append(f"| {source} | {len(files)} | {license_text} | {reuse} |")
    lines.append("")
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Escrito {OUTPUT.relative_to(ROOT)} ({len(documents)} documentos, {len(cited)} fuentes).")


if __name__ == "__main__":
    main()
