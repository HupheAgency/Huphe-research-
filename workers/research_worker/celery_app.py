"""
Celery app for research worker.
Runs on research_net — internet access ENABLED.
Has NO access to local KB, Qdrant, or file store.
Only receives sanitized claims via Redis queue.
"""
import os
from celery import Celery

broker_url = os.environ["CELERY_BROKER_URL"]
result_backend = os.environ["CELERY_RESULT_BACKEND"]

app = Celery(
    "research_worker",
    broker=broker_url,
    backend=result_backend,
    include=["workers.research_worker.tasks.research"],
)

app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_queues={
        "research": {"exchange": "research", "routing_key": "research"},
    },
    task_default_queue="research",
    worker_max_tasks_per_child=20,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    # Result expiry: research results expire after 24h (not stored permanently in Redis)
    result_expires=86400,
)
