"""Mark discovery runs stuck in 'running' as failed.

A process killed mid-run (deploy, Ctrl+C, OOM) leaves a run row at 'running'.
The housekeeping task closes these after two hours; this script does it on
demand so the dashboard never shows a permanently in-progress run.

Usage:
    python -m scripts.repair_stuck_runs [--older-than-minutes 20]
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.timeutils import utc_or_min  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import DiscoveryRun  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--older-than-minutes", type=int, default=20)
    args = parser.parse_args()

    cutoff = datetime.now(timezone.utc) - timedelta(minutes=args.older_than_minutes)
    db = SessionLocal()
    closed = 0
    try:
        runs = list(
            db.execute(select(DiscoveryRun).where(DiscoveryRun.status == "running")).scalars()
        )
        for run in runs:
            if utc_or_min(run.started_at) >= cutoff:
                continue
            run.status = "failed"
            run.finished_at = datetime.now(timezone.utc)
            run.errors = (run.errors or []) + [
                "run was interrupted before completion (marked failed by repair script)"
            ]
            closed += 1
        db.commit()
    finally:
        db.close()
    print(f"closed {closed} stuck run(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
