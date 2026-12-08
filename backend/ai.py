# ENTREGA II
"""Embeddings (Jina API, local jina-clip-v2, or hash fallback) and Groq chat completions."""

from __future__ import annotations

import base64
import hashlib
from io import BytesIO
import json
import math
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any, Literal

from fastapi import HTTPException

EMBEDDING_MODEL = "jina-clip-v2"
LOCAL_EMBEDDING_MODEL = "hash-local"
EMBEDDING_DIMENSIONS = 1024
_TOKEN = re.compile(r"\w+", re.UNICODE)
_jina_model = None


def _post_json(url: str, api_key: str, payload: dict[str, Any], *, retries: int = 4) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "User-Agent": "DermAssist/1.0",
    }
    for attempt in range(retries + 1):
        request = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code in {429, 500, 502, 503, 504} and attempt < retries:
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                try:
                    wait = float(retry_after) if retry_after else 2.0 * (2**attempt)
                except ValueError:
                    wait = 2.0 * (2**attempt)
                time.sleep(min(wait, 30.0))
                continue
            raise HTTPException(
                status_code=502, detail=f"El proveedor externo respondió HTTP {exc.code}."
            ) from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < retries:
                time.sleep(min(2.0 * (2**attempt), 20.0))
                continue
            raise HTTPException(status_code=502, detail="No fue posible conectar con el proveedor externo.") from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=502, detail="El proveedor externo devolvió una respuesta no válida.") from exc
    raise HTTPException(status_code=502, detail="No fue posible completar la solicitud al proveedor externo.")


def active_embedding_backend() -> Literal["api", "local", "hash"]:
    """Selects how embeddings are computed.

    EMBEDDING_BACKEND accepts:
    - "auto" (default): Jina HTTP API when JINA_API_KEY is set, otherwise hash-local.
    - "api": Jina HTTP API (requires JINA_API_KEY).
    - "local": open-weight jinaai/jina-clip-v2 via torch/transformers (no API quota).
    - "hash": lightweight local bag-of-words fallback for development/testing.
    """
    configured = (os.getenv("EMBEDDING_BACKEND") or "auto").strip().lower()
    if configured in {"api", "local", "hash"}:
        return configured  # type: ignore[return-value]
    return "api" if os.getenv("JINA_API_KEY") else "hash"


def active_embedding_model() -> str:
    return EMBEDDING_MODEL if active_embedding_backend() in {"api", "local"} else LOCAL_EMBEDDING_MODEL


def supports_image_embeddings() -> bool:
    return active_embedding_backend() in {"api", "local"}


def local_text_embedding(text: str) -> list[float]:
    """1024-d hash of the words in the text, in the same slot the Jina vector uses.

    It lets vector search run before JINA_API_KEY or EMBEDDING_BACKEND=local is set.
    """
    vector = [0.0] * EMBEDDING_DIMENSIONS
    tokens = _TOKEN.findall(text.lower())
    if not tokens:
        vector[0] = 1.0
        return vector
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:2], "big") % EMBEDDING_DIMENSIONS
        sign = 1.0 if digest[2] & 1 else -1.0
        vector[bucket] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _local_jina():
    """Open weights of jina-clip-v2 (1024-d) for local/offline execution without Jina quota."""
    global _jina_model
    if _jina_model is None:
        try:
            import torch
            from transformers import AutoModel
        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail=(
                    "EMBEDDING_BACKEND=local requiere torch y backend/requirements-local-jina.txt "
                    "(transformers, einops, timm, pillow)."
                ),
            ) from exc
        torch.set_num_threads(max(1, os.cpu_count() or 1))
        _jina_model = AutoModel.from_pretrained("jinaai/jina-clip-v2", trust_remote_code=True)
        _jina_model.eval()
    return _jina_model


def _rows(result: Any) -> list[list[float]]:
    if hasattr(result, "detach"):
        result = result.detach().cpu().tolist()
    elif hasattr(result, "tolist"):
        result = result.tolist()
    if result and isinstance(result[0], (int, float)):
        result = [result]
    vectors: list[list[float]] = []
    for row in result:
        values = [float(value) for value in row]
        if len(values) != EMBEDDING_DIMENSIONS or any(not math.isfinite(value) for value in values):
            raise HTTPException(
                status_code=502,
                detail="jina-clip-v2 no devolvió un vector válido de 1024 dimensiones.",
            )
        vectors.append(values)
    return vectors


def _jina_api_key() -> str:
    key = os.getenv("JINA_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="Configure JINA_API_KEY o use EMBEDDING_BACKEND=local para generar embeddings.",
        )
    return key


def _get_vectors(payload: dict[str, Any]) -> list[list[float]]:
    response = _post_json("https://api.jina.ai/v1/embeddings", _jina_api_key(), payload)
    try:
        vectors = [item["embedding"] for item in response["data"]]
    except (KeyError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="La respuesta de embeddings no tiene el formato esperado.") from exc
    if any(
        not isinstance(vector, list)
        or len(vector) != EMBEDDING_DIMENSIONS
        or any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in vector)
        for vector in vectors
    ):
        raise HTTPException(status_code=502, detail="Jina devolvió un vector inválido; se esperaban 1024 valores numéricos.")
    return vectors


def embed_texts(texts: list[str], *, as_query: bool = False) -> list[list[float]]:
    if not texts:
        return []
    backend = active_embedding_backend()
    if backend == "hash":
        return [local_text_embedding(text) for text in texts]
    if backend == "local":
        import torch

        model = _local_jina()
        kwargs: dict[str, Any] = {"truncate_dim": None}
        if as_query:
            kwargs["task"] = "retrieval.query"
        vectors: list[list[float]] = []
        with torch.inference_mode():
            for start in range(0, len(texts), 32):
                encoded = model.encode_text(texts[start : start + 32], **kwargs)
                vectors.extend(_rows(encoded))
        if len(vectors) != len(texts):
            raise HTTPException(status_code=502, detail="jina-clip-v2 devolvió una cantidad inesperada de embeddings.")
        return vectors
    vectors = []
    for start in range(0, len(texts), 64):
        batch = texts[start : start + 64]
        payload: dict[str, Any] = {
            "model": EMBEDDING_MODEL,
            "dimensions": EMBEDDING_DIMENSIONS,
            "input": [{"text": text} for text in batch],
        }
        if as_query:
            payload["task"] = "retrieval.query"
        batch_vectors = _get_vectors(payload)
        if len(batch_vectors) != len(batch):
            raise HTTPException(status_code=502, detail="Jina devolvió una cantidad inesperada de embeddings.")
        vectors.extend(batch_vectors)
    return vectors


def embed_image_query(text: str) -> list[float]:
    """Text vector in the same 1024-d space as the stored photographs."""
    return embed_texts([text], as_query=True)[0]


def embed_image(image: bytes, content_type: str) -> list[float]:
    backend = active_embedding_backend()
    if backend == "local":
        try:
            from PIL import Image
            import torch
        except ImportError as exc:
            raise HTTPException(
                status_code=503,
                detail="EMBEDDING_BACKEND=local requiere Pillow y PyTorch para vectorizar imágenes.",
            ) from exc
        picture = Image.open(BytesIO(image)).convert("RGB")
        with torch.inference_mode():
            encoded = _local_jina().encode_image([picture], truncate_dim=None)
        vectors = _rows(encoded)
        if len(vectors) != 1:
            raise HTTPException(status_code=502, detail="jina-clip-v2 no devolvió el embedding de la imagen.")
        return vectors[0]
    encoded = base64.b64encode(image).decode("ascii")
    vector = _get_vectors(
        {
            "model": EMBEDDING_MODEL,
            "dimensions": EMBEDDING_DIMENSIONS,
            "input": [{"image": f"data:{content_type};base64,{encoded}"}],
        }
    )
    if len(vector) != 1:
        raise HTTPException(status_code=502, detail="Jina no devolvió el embedding de la imagen.")
    return vector[0]


def _prefer_english(question: str, idioma: str | None = None) -> bool:
    if re.search(r"\b(in english|en ingl[eé]s|englush)\b", question, re.IGNORECASE):
        return True
    if re.search(r"\b(en espa[ñn]ol|in spanish)\b", question, re.IGNORECASE):
        return False
    tokens = set(re.findall(r"[a-záéíóúñü]+", question.lower()))
    en_words = {
        "what", "how", "why", "when", "where", "which", "who", "show", "me", "the", "of",
        "are", "is", "can", "do", "does", "image", "images", "photo", "photos", "picture",
        "pictures", "please", "about", "with", "for", "symptoms", "treatment", "skin",
        "rash", "allergy", "causes", "tell", "warts", "wart", "spots", "moles", "medicine",
        "medications", "recommend",
    }
    es_words = {
        "qué", "que", "cómo", "como", "cuál", "cual", "cuáles", "cuales", "por", "para",
        "de", "la", "el", "los", "las", "un", "una", "es", "son", "del", "muestra",
        "mostrar", "foto", "fotos", "imagen", "imágenes", "síntomas", "sintomas",
        "tratamiento", "piel", "manchas", "verrugas", "lunares", "enfermedad",
        "medicamentos", "alergia", "recomiendame", "recomiéndame", "dime", "explica",
    }
    en_score = len(tokens & en_words)
    es_score = len(tokens & es_words)
    if en_score != es_score:
        return en_score > es_score
    return (idioma or "").strip().lower() == "en"


def generate_answer(
    question: str,
    contexts: list[dict[str, Any]],
    *,
    visual_matches: list[dict[str, Any]] | None = None,
    idioma: str | None = None,
    reference_image_count: int = 0,
    language_source: str | None = None,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Configure GROQ_API_KEY para generar respuestas RAG.")
    use_english = _prefer_english(language_source or question, idioma)
    source_label = "Source" if use_english else "Fuente"
    context_text = "\n\n".join(
        f"[{source_label} {index}: {item.get('nombre_archivo', item.get('doc_id', 'sin fuente'))}]\n"
        f"{item['chunk_texto']}"
        for index, item in enumerate(contexts, start=1)
    )
    visual_block = ""
    visual_guidance = ""
    if visual_matches:
        match_lines = []
        for index, item in enumerate(visual_matches, start=1):
            parts = []
            if item.get("diagnostico"):
                parts.append(f"{'associated diagnosis' if use_english else 'diagnóstico asociado'}: {item['diagnostico']}")
            if item.get("pie"):
                parts.append(f"{'caption' if use_english else 'pie de figura'}: {item['pie']}")
            if item.get("archivo"):
                parts.append(f"{'file' if use_english else 'archivo'}: {item['archivo']}")
            score = item.get("score")
            score_str = (
                f" ({'visual similarity' if use_english else 'similitud visual'} {score:.2f})"
                if isinstance(score, (int, float))
                else ""
            )
            match_lines.append(f"- {'Similar image' if use_english else 'Imagen similar'} {index}{score_str}: " + "; ".join(parts))
        if use_english:
            visual_block = (
                "\n\nVisual matches for the uploaded image (computed by multimodal jina-clip-v2 in Atlas Vector Search):\n"
                + "\n".join(match_lines)
            )
            visual_guidance = (
                "The user attached an image already vectorized by jina-clip-v2 and matched against the reference visual atlas; "
                "do NOT say you cannot view or access the image, and do NOT claim visual signs you cannot directly confirm. "
                "Instead: (1) report the closest reference matches and scores, (2) summarize their clinical features from [Source N] "
                "so the user can compare visually, and (3) note that the current reference atlas is limited and does not replace a medical exam. "
            )
        else:
            visual_block = (
                "\n\nCoincidencias visuales de la imagen adjunta (calculadas por el modelo multimodal "
                "jina-clip-v2 en Atlas Vector Search):\n" + "\n".join(match_lines)
            )
            visual_guidance = (
                "El usuario adjuntó una fotografía que ya fue vectorizada por jina-clip-v2 y comparada con el "
                "atlas visual de referencia; NO digas que no tienes acceso a la imagen, pero tampoco afirmes "
                "que la foto del usuario presenta signos específicos (como humedad, pústulas o escamas) que "
                "no puedes verificar directamente. En su lugar: (1) indica cuáles fueron las imágenes de "
                "referencia más similares y su puntaje, (2) resume los rasgos clínicos de esas afecciones "
                "según [Fuente N] para que el usuario los contraste visualmente, y (3) advierte que el atlas "
                "de referencia actual tiene un número limitado de fotografías (por lo que fotos con manos, "
                "guantes, iluminación general o afecciones poco representadas pueden arrojar coincidencias "
                "aproximadas) y que no sustituye una valoración médica presencial. "
            )
    elif reference_image_count > 0:
        if use_english:
            visual_guidance = (
                f"The interface is already displaying {reference_image_count} reference images from the database "
                "directly below your answer; do NOT say you cannot show images. Briefly introduce the reference "
                "images shown below and summarize the key visual features from [Source N]. "
            )
        else:
            visual_guidance = (
                f"La interfaz ya está mostrando {reference_image_count} imágenes de referencia de la base justo "
                "debajo de tu respuesta; NO digas que no puedes mostrar imágenes. Preséntalas brevemente y "
                "describe los rasgos visuales clave según [Fuente N]. "
            )
    if use_english:
        system_msg = (
            "You are DermAssist, an academic dermatology RAG assistant. Reply strictly in English using only "
            "the provided context and visual matches if present, even if partial. "
            f"{visual_guidance}"
            "If details are missing, say so without discarding what the context provides. "
            "Cite sources as [Source N]. Use clear paragraphs or simple bullet points (avoid Markdown tables). "
            "Remind the user this information is academic and does not replace professional medical advice."
        )
        user_msg = f"Context:\n{context_text}{visual_block}\n\nQuestion: {question}"
    else:
        system_msg = (
            "Eres DermAssist, un asistente RAG académico de dermatología. Responde en español únicamente con "
            "la información del contexto y las coincidencias visuales si las hay, incluso si es parcial. "
            f"{visual_guidance}"
            "Si falta algún dato para responder completamente, indícalo sin descartar lo que el contexto sí aporta. "
            "Cita las fuentes como [Fuente N]. Usa párrafos claros o viñetas simples (evita tablas en Markdown). "
            "La respuesta es informativa y no sustituye la valoración de un profesional de salud."
        )
        user_msg = f"Contexto:\n{context_text}{visual_block}\n\nPregunta: {question}"
    model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    for max_tokens in (2048, 4096):
        payload: dict[str, Any] = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_msg},
                {"role": "user", "content": user_msg},
            ],
            "temperature": 0.2,
            "max_tokens": max_tokens,
        }
        if model.startswith("openai/gpt-oss"):
            payload["reasoning_effort"] = "low"
        response = _post_json(
            "https://api.groq.com/openai/v1/chat/completions",
            api_key,
            payload,
        )
        try:
            answer = response["choices"][0]["message"].get("content")
        except (KeyError, IndexError, TypeError) as exc:
            raise HTTPException(status_code=502, detail="La respuesta del modelo de lenguaje no tiene el formato esperado.") from exc
        if isinstance(answer, str) and answer.strip():
            return answer
    raise HTTPException(status_code=502, detail="El modelo de lenguaje devolvió una respuesta vacía.")
