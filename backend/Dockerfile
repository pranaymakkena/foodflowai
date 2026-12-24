# ── Stage 1: build deps ───────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

# System libs needed by psycopg2, numpy, XGBoost
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libpq-dev libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt

# ── Stage 2: runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# libpq (psycopg2 runtime), libgomp1 (XGBoost OpenMP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /install /usr/local
COPY . .

# Azure App Service injects PORT; default to 8000 for local runs
ARG GIT_SHA=dev
ENV GIT_SHA=${GIT_SHA} \
    PORT=8000 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

# 2 workers: enough for B1 (1 vCPU, 1.75 GB RAM) without OOM.
# Increase to 3 on B2.  --preload shares the loaded ML model across workers.
CMD gunicorn -w 2 -k uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:${PORT} \
    --timeout 120 \
    --keep-alive 5 \
    --preload \
    --access-logfile - \
    --error-logfile - \
    wsgi:app
