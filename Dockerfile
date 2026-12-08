FROM python:3.12-slim

ARG INSTALL_LOCAL_JINA=false

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    OMP_NUM_THREADS=8

WORKDIR /app

COPY backend/requirements.txt backend/requirements-local-jina.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && if [ "$INSTALL_LOCAL_JINA" = "true" ]; then \
        pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
        && pip install --no-cache-dir -r backend/requirements-local-jina.txt \
        && pip install --no-cache-dir --force-reinstall torchvision --index-url https://download.pytorch.org/whl/cpu \
        && python -c "from transformers import AutoModel; AutoModel.from_pretrained('jinaai/jina-clip-v2', trust_remote_code=True)"; \
    fi

COPY backend ./backend
COPY frontend ./frontend
COPY datos/conocimiento ./datos/conocimiento

EXPOSE 8000

CMD ["sh", "-c", "python -m backend.init_db && python -m backend.load_conocimiento && exec uvicorn backend.main:app --host 0.0.0.0 --port 8000"]