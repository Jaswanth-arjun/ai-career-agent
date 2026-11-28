"""Run Celery Beat with a 10-second verification schedule over the filesystem broker."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("CELERY_BROKER_URL", "filesystem://")
os.environ.setdefault("CELERY_RESULT_BACKEND", "cache+memory://")
os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "false")
# The default keeps the plumbing check fast and offline. Set
# CELERY_VERIFY_LIVE_DISCOVERY=1 (narrowing ENABLE_SOURCE_* as needed) to prove
# that a scheduled task performs real external discovery.
if os.environ.get("CELERY_VERIFY_LIVE_DISCOVERY") != "1":
    os.environ.setdefault("ENABLE_LIVE_DISCOVERY", "false")

from app.workers.celery_app import celery_app  # noqa: E402
from scripts.celery_fs_common import configure  # noqa: E402

configure(celery_app)

# The production schedule is daily at 08:00 Asia/Kolkata. For the runtime
# verification we use a 10-second interval so Beat actually fires during a
# short observation window; the task body is identical.
celery_app.conf.beat_schedule = {
    "verification-daily-discovery": {
        "task": "app.workers.tasks.daily_discovery_task",
        "schedule": float(os.environ.get("CELERY_VERIFY_SCHEDULE_SECONDS", "10")),
    }
}

celery_app.start(argv=["beat", "--loglevel=INFO", "--pidfile="])
