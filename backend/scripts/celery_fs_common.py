"""Shared filesystem-broker settings for worker/beat verification without Redis."""
from __future__ import annotations

import os
from pathlib import Path

BASE = Path(os.environ.get("CELERY_FS_DIR", str(Path(os.environ.get("TEMP", "/tmp")) / "aca-celery")))
for sub in ("queue", "processed", "control", "results"):
    (BASE / sub).mkdir(parents=True, exist_ok=True)


def configure(app) -> None:
    # A filesystem queue is shared between the producer and the consumer, so
    # both in and out must point at the same folder.
    app.conf.broker_transport_options = {
        "data_folder_in": str(BASE / "queue"),
        "data_folder_out": str(BASE / "queue"),
        "data_folder_processed": str(BASE / "processed"),
        "control_folder": str(BASE / "control"),
    }
    app.conf.task_ignore_result = True
    app.conf.worker_hijack_root_logger = False
    app.conf.beat_schedule_filename = str(BASE / "beat-schedule")
