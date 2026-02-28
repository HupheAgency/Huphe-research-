FROM python:3.12-slim

WORKDIR /app

RUN groupadd -r worker && useradd -r -g worker worker

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app/workers/research_worker/

# SECURITY NOTE:
# - No local database connection strings are available in this container.
# - No file_store volume is mounted.
# - No Qdrant connection is configured.
# - Only Redis (for Celery) is accessible via local_net.
# - Internet access via research_net ONLY.

RUN chown -R worker:worker /app

USER worker

ENV PYTHONPATH=/app

CMD ["celery", "-A", "workers.research_worker.celery_app", "worker", \
     "--queues=research", "--concurrency=2", "--loglevel=info"]
