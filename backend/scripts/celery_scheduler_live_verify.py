"""Prove that Beat -> worker -> real discovery executes end to end.

Unlike `celery_beat_verify` (which disables live discovery and only proves the
message plumbing), this driver starts a real worker and Beat over Celery's
filesystem broker with **live discovery enabled**, pointed at a throwaway
database so the developer database is untouched.

Sources are narrowed with environment variables so each scheduled run finishes
in seconds; the task body is the production `daily_discovery_task`.

Usage:
    python -m scripts.celery_scheduler_live_verify
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
WAIT_SECONDS = 150


def _child_env(db_url: str, broker_dir: Path) -> dict[str, str]:
    env = {
        **os.environ,
        "DATABASE_URL": db_url,
        "CELERY_FS_DIR": str(broker_dir),
        "CELERY_VERIFY_LIVE_DISCOVERY": "1",
        "ENABLE_LIVE_DISCOVERY": "true",
        # Narrow the source set so a scheduled run completes quickly.
        "GREENHOUSE_BOARDS": "stripe",
        "ENABLE_SOURCE_LEVER": "false",
        "ENABLE_SOURCE_ASHBY": "false",
        "ENABLE_SOURCE_HN_HIRING": "false",
        "ENABLE_SOURCE_PRODUCT_HUNT": "false",
        "ENABLE_SOURCE_TECHRUNCH": "false",
        "ENABLE_SOURCE_GITHUB": "false",
        "ENABLE_SOURCE_REMOTIVE": "false",
        "ENABLE_SOURCE_ARBEITNOW": "false",
        "ENABLE_SOURCE_SEARCH_API": "false",
        "ENABLE_SOURCE_YC_DIRECTORY": "false",
        "OPENAI_API_KEY": "",
    }
    return env


def _run_rows(db_path: Path, retries: int = 8) -> list[dict]:
    """Read run rows, tolerating the brief lock left by a killed worker."""
    last_error: Exception | None = None
    for attempt in range(retries):
        conn = None
        try:
            # Not read-only: SQLite must be able to create/attach the -wal file.
            conn = sqlite3.connect(str(db_path), timeout=15)
            conn.row_factory = sqlite3.Row
            return [
                dict(row)
                for row in conn.execute(
                    "select id, status, triggered_by, sources_checked, companies_discovered, "
                    "companies_created, companies_updated, jobs_discovered, started_at, finished_at "
                    "from discovery_runs where triggered_by = 'scheduler' order by started_at"
                )
            ]
        except sqlite3.OperationalError as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
        finally:
            if conn is not None:
                conn.close()
    raise RuntimeError(f"could not read verification database: {last_error}")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="aca-sched-"))
    db_path = work / "scheduler_verify.db"
    broker_dir = work / "celery"
    db_url = f"sqlite:///{db_path.as_posix()}"
    env = _child_env(db_url, broker_dir)

    print(f"work dir: {work}")
    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND),
        env=env,
        capture_output=True,
        text=True,
    )
    if upgrade.returncode != 0:
        print("alembic upgrade failed")
        print(upgrade.stdout[-2000:])
        print(upgrade.stderr[-2000:])
        return 1

    worker = subprocess.Popen(
        [sys.executable, "-m", "scripts.celery_worker_verify"],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    time.sleep(6)  # let the worker subscribe before Beat publishes
    beat = subprocess.Popen(
        [sys.executable, "-m", "scripts.celery_beat_verify"],
        cwd=str(BACKEND),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    completed: list[dict] = []
    deadline = time.time() + WAIT_SECONDS
    try:
        while time.time() < deadline:
            time.sleep(5)
            rows = _run_rows(db_path)
            completed = [r for r in rows if r["status"] == "completed"]
            if completed and any((r["sources_checked"] or 0) > 0 for r in completed):
                break
    finally:
        for proc in (beat, worker):
            proc.terminate()
        for proc in (beat, worker):
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
        beat_out = (beat.stdout.read() if beat.stdout else "")[-1500:]
        worker_out = (worker.stdout.read() if worker.stdout else "")[-1500:]
        time.sleep(2)  # let SQLite release the killed worker's handles

    rows = _run_rows(db_path)
    real = [r for r in rows if (r["sources_checked"] or 0) > 0]
    print(json.dumps({
        "database": str(db_path),
        "scheduler_runs": len(rows),
        "runs_with_real_source_checks": len(real),
        "sample_runs": real[:3],
        "beat_log_tail": beat_out.splitlines()[-8:],
        "worker_log_tail": worker_out.splitlines()[-10:],
    }, indent=2, default=str))

    ok = bool(real) and all(r["status"] == "completed" for r in real)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
