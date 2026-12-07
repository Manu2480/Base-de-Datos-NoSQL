# ENTREGA II
"""Text chunking strategies used by the knowledge-ingestion pipeline."""

from __future__ import annotations

import re
from collections.abc import Sequence
from math import sqrt


STRATEGIES = ("fixed-size", "sentence-aware", "semantic")
# Súbalo cuando cambie cómo se parte el texto: el loader regenera los chunks.
CHUNKING_VERSION = "2"
_SENTENCE_PATTERN = re.compile(r"(?<=[.!?])\s+")

# Abreviaturas frecuentes en textos médicos (es/en). Un punto después de ellas
# no cierra la oración: "Dr. Pérez", "p. ej. la mupirocina", "500 mg. al día".
ABBREVIATIONS = frozenset(
    {
        "dr", "dra", "drs", "sr", "sra", "srta", "ud", "uds", "prof", "lic",
        "p", "ej", "etc", "aprox", "approx", "vs", "fig", "figs", "tab", "cap",
        "vol", "pág", "pag", "págs", "núm", "num", "nº", "ed", "eds",
        "mg", "mcg", "µg", "kg", "ml", "dl", "cm", "mm", "µm", "ui",
        "hr", "hrs", "min", "seg", "máx", "max", "mín", "e.g", "i.e",
        "cf", "al", "aplic", "v.o", "i.v", "i.m", "s.c",
    }
)
_LAST_TOKEN = re.compile(r"([^\s(\[¿¡\"'«]+)\.$")


def _ends_with_abbreviation(piece: str) -> bool:
    match = _LAST_TOKEN.search(piece)
    if not match:
        return False
    token = match.group(1).lower()
    return token in ABBREVIATIONS or (len(token) == 1 and token.isalpha())


def split_sentences(text: str) -> list[str]:
    """Split on . ! ? followed by whitespace, without cutting at abbreviations.

    A candidate cut is undone when the previous piece ends in a known
    abbreviation (or a single-letter initial) or when the next piece starts in
    lowercase, which in Spanish and English means the sentence continues.
    """
    pieces = [part.strip() for part in _SENTENCE_PATTERN.split(text.strip()) if part.strip()]
    sentences: list[str] = []
    for piece in pieces:
        if sentences and (
            (sentences[-1].endswith(".") and _ends_with_abbreviation(sentences[-1]))
            or piece[0].islower()
        ):
            sentences[-1] = f"{sentences[-1]} {piece}"
        else:
            sentences.append(piece)
    return sentences


def cap_sentences(sentences: Sequence[str], max_words: int = 256) -> list[str]:
    """Split any 'sentence' longer than max_words into word windows.

    PDF text (tables, references, lists without punctuation) can produce
    sentences of more than a thousand words, which would break the size cap of
    the sentence-aware and semantic strategies.
    """
    capped: list[str] = []
    for sentence in sentences:
        words = sentence.split()
        if len(words) <= max_words:
            capped.append(sentence)
            continue
        capped.extend(" ".join(words[start : start + max_words]) for start in range(0, len(words), max_words))
    return capped


def chunking_sentences(text: str) -> list[str]:
    """Sentences used by the sentence-aware and semantic strategies (capped in size)."""
    return cap_sentences(split_sentences(text))


def fixed_size_chunks(text: str, size: int = 256, overlap: int = 32) -> list[str]:
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("size debe ser positivo y overlap debe estar entre 0 y size - 1.")
    words = text.split()
    step = size - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + size]))
        if start + size >= len(words):
            break
    return chunks


def sentence_aware_chunks(
    text: str, max_sentences: int = 5, overlap_sentences: int = 1
) -> list[str]:
    if max_sentences < 1 or not 0 <= overlap_sentences < max_sentences:
        raise ValueError("La cantidad de oraciones y su solapamiento no son válidos.")
    sentences = chunking_sentences(text)
    step = max_sentences - overlap_sentences
    chunks = []
    for start in range(0, len(sentences), step):
        chunks.append(" ".join(sentences[start : start + max_sentences]))
        if start + max_sentences >= len(sentences):
            break
    return chunks


def _cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("Los embeddings semánticos deben tener igual dimensión.")
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def semantic_chunks(
    sentences: Sequence[str],
    sentence_embeddings: Sequence[Sequence[float]],
    threshold: float = 0.8,
    max_words: int = 256,
) -> list[str]:
    if len(sentences) != len(sentence_embeddings):
        raise ValueError("Se requiere un embedding por cada oración.")
    if not 0 <= threshold <= 1 or max_words < 1:
        raise ValueError("El umbral debe estar entre 0 y 1 y max_words debe ser positivo.")
    if not sentences:
        return []

    groups: list[list[str]] = []
    current: list[str] = []
    word_count = 0
    for index, sentence in enumerate(sentences):
        sentence_words = sentence.split()
        similarity = (
            _cosine_similarity(sentence_embeddings[index - 1], sentence_embeddings[index])
            if index > 0
            else 1.0
        )
        if current and (similarity < threshold or word_count + len(sentence_words) > max_words):
            groups.append(current)
            current = []
            word_count = 0
        current.append(sentence)
        word_count += len(sentence_words)
    if current:
        groups.append(current)
    return [" ".join(group) for group in groups]


def chunk_text(
    text: str,
    strategy: str,
    sentence_embeddings: Sequence[Sequence[float]] | None = None,
    threshold: float = 0.8,
) -> list[str]:
    if strategy == "fixed-size":
        return fixed_size_chunks(text)
    if strategy == "sentence-aware":
        return sentence_aware_chunks(text)
    if strategy == "semantic":
        sentences = chunking_sentences(text)
        if sentence_embeddings is None:
            raise ValueError("La estrategia semantic requiere embeddings de oraciones.")
        return semantic_chunks(sentences, sentence_embeddings, threshold=threshold)
    raise ValueError(f"Estrategia de chunking no soportada: {strategy}")
