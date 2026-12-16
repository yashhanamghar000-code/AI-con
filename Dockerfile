# syntax=docker/dockerfile:1.7
# Admiro / AI-CON — production image
#   docker build -t admiro-api .
#   docker run --env-file .env -p 8000:8000 admiro-api

# ---- Stage 1: build the admiro-web SPA ----------------------------------------
FROM node:20.18-alpine AS frontend-builder
WORKDIR /app/admiro-web
COPY admiro-web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY admiro-web/ ./
RUN npm run build

# ---- Stage 2: Python runtime -----------------------------------------------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000 \
    ENVIRONMENT=production \
    LOG_FORMAT=json \
    HF_HOME=/app/.cache/huggingface

WORKDIR /app

# tesseract (+ Marathi/Hindi data): OCR for scanned PDFs and photos of scorecards/certificates.
RUN apt-get update && apt-get install -y --no-install-recommends curl tini \
        tesseract-ocr tesseract-ocr-eng tesseract-ocr-mar tesseract-ocr-hin \
    && rm -rf /var/lib/apt/lists/*

# CPU-only torch first so sentence-transformers does not pull CUDA wheels.
COPY constraints.txt ./
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -c constraints.txt torch

COPY requirements.txt requirements-prod.txt ./
RUN pip install -c constraints.txt -r requirements.txt -r requirements-prod.txt

# Unprivileged runtime user
RUN groupadd --system --gid 10001 admiro && useradd --system --uid 10001 --gid admiro --home /app admiro

COPY --chown=admiro:admiro scripts/ ./scripts/
COPY --chown=admiro:admiro admiro_backend/ ./admiro_backend/
COPY --chown=admiro:admiro model_artifacts/ ./model_artifacts/
COPY --chown=admiro:admiro cutoffs/ ./cutoffs/
COPY --chown=admiro:admiro data/ ./data/
COPY --chown=admiro:admiro vector_index/ ./vector_index/
COPY --chown=admiro:admiro gunicorn.conf.py ./
COPY --from=frontend-builder --chown=admiro:admiro /app/admiro-web/dist ./admiro-web/dist

# Pre-download the embedding model at build time (no network needed at runtime).
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')" \
    && chown -R admiro:admiro /app/.cache

# Speech-to-text model for voice questions (en/mr/hi). Override with --build-arg WHISPER_MODEL=base|medium,
# or WHISPER_MODEL=none to skip (voice then falls back to on-device recognition only).
ARG WHISPER_MODEL=small
ENV WHISPER_MODEL=${WHISPER_MODEL}
RUN if [ "$WHISPER_MODEL" != "none" ]; then \
      python -c "import os; from faster_whisper import WhisperModel; WhisperModel(os.environ['WHISPER_MODEL'], device='cpu', compute_type='int8')"; \
    fi && chown -R admiro:admiro /app/.cache

USER admiro
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS http://127.0.0.1:${PORT}/api/health || exit 1

# tini reaps zombies and forwards SIGTERM so Gunicorn can drain gracefully.
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["gunicorn", "-c", "gunicorn.conf.py", "scripts.api_server:app"]
