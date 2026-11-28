"""Run a real Celery worker over the filesystem broker (no Redis required)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("CELERY_BROKER_URL", "filesystem://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "false")
os.environ.setdefault("ENABLE_LIVE_DISCOVERY", "false")

from app.workers.celery_app import celery_app  # noqa: E402
from scripts.celery_fs_common import configure  # noqa: E402

configure(celery_app)

celery_app.worker_main(
    [
        "worker",
        "--pool=solo",
        "--loglevel=INFO",
        "--concurrency=1",
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
    ]
)
