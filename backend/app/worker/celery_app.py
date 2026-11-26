"""Celery application instance."""
from __future__ import annotations

from celery import Celery

from ..config import settings

celery_app = Celery(
    "transcribe_it",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.worker.tasks"],
)

celery_app.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60 * 60 * 2,        # hard kill after 2h
    task_soft_time_limit=60 * 60,       # soft warn after 1h
    broker_connection_retry_on_startup=True,
    task_default_queue="default",
    worker_max_tasks_per_child=10,      # release memory periodically
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=settings.celery_task_always_eager,
)
