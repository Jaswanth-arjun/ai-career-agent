"""Celery application + Celery Beat schedule."""
from __future__ import annotations

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "ai_career_agent",
    broker=settings.broker_url,
    backend=settings.result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone=settings.scheduler_timezone,
    enable_utc=True,
    task_always_eager=settings.celery_task_always_eager,
    task_eager_propagates=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_time_limit=60 * 30,
    task_soft_time_limit=60 * 25,
    broker_connection_retry_on_startup=True,
    result_expires=60 * 60 * 24,
    task_default_retry_delay=60,
    task_annotations={"*": {"max_retries": 3}},
)

celery_app.conf.beat_schedule = {
    "daily-startup-discovery": {
        "task": "app.workers.tasks.daily_discovery_task",
        "schedule": crontab(hour=settings.daily_scan_hour, minute=settings.daily_scan_minute),
    },
    "reply-check": {
        "task": "app.workers.tasks.check_replies_task",
        "schedule": crontab(minute="*/30"),
    },
    "housekeeping": {
        "task": "app.workers.tasks.housekeeping_task",
        "schedule": crontab(hour=2, minute=30),
    },
}
