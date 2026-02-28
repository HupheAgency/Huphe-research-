"""
Celery app for ingest worker.
Runs on local_net — no internet egress.
"""
import os
from celery import Celery

broker_url = os.environ["CELERY_BROKER_URL"]
result_backend = os.environ["CELERY_RESULT_BACKEND"]

app = Celery(
    "ingest_worker",
    broker=broker_url,
    backend=result_backend,
    include=["workers.ingest_worker.tasks.pipeline"],
)

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_queues={
        "ingest": {"exchange": "ingest", "routing_key": "ingest"},
    },
    task_default_queue="ingest",
    worker_max_tasks_per_child=50,      # Prevent memory leaks
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
)
