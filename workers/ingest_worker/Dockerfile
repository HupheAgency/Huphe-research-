FROM python:3.12-slim

WORKDIR /app

RUN groupadd -r worker && useradd -r -g worker worker

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download embedding model (no runtime network calls)
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"

COPY . /app/workers/ingest_worker/

# Copy shared api models (needed for DB access)
COPY ../../api /app/api

RUN mkdir -p /app/file_store && chown -R worker:worker /app

USER worker

ENV PYTHONPATH=/app

CMD ["celery", "-A", "workers.ingest_worker.celery_app", "worker", \
     "--queues=ingest", "--concurrency=2", "--loglevel=info"]
