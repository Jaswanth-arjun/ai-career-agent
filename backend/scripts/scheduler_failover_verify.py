"""Failover drill: trigger a run, kill the worker, restart it, audit duplicates.

Timeline produced by this script:

  1. a discovery task is enqueued on the real broker and picked up by a worker;
  2. the worker is terminated mid-run (simulating a deploy or Ctrl+C);
  3. the worker is restarted while Beat keeps ticking;
  4. the next scheduled run must complete;
  5. the database is audited for duplicate companies, jobs and runs.

Everything runs against a throwaway SQLite database; the developer database and
any running services are untouched.

Usage:
    python -m scripts.scheduler_failover_verify
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SCHEDULE_SECONDS = "20"
WAIT_FOR_SCHEDULED_RUN = 240


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%H:%M:%S")


def _log(message: str) -> None:
    print(f"[{_stamp()}] {message}", flush=True)


def _child_env(db_url: str, broker_dir: Path) -> dict[str, str]:
    return {
        **os.environ,
        "DATABASE_URL": db_url,
        "CELERY_FS_DIR": str(broker_dir),
        # The parent process enqueues tasks too, so it needs the same broker.
        "CELERY_BROKER_URL": "filesystem://",
        "CELERY_RESULT_BACKEND": "cache+memory://",
        "CELERY_TASK_ALWAYS_EAGER": "false",
        "CELERY_VERIFY_LIVE_DISCOVERY": "1",
        "CELERY_VERIFY_SCHEDULE_SECONDS": SCHEDULE_SECONDS,
        "ENABLE_LIVE_DISCOVERY": "true",
        # One small source keeps each run short; the task body is production code.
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
        "PYTHONUNBUFFERED": "1",
    }


def _query(db_path: Path, sql: str, params: tuple = (), retries: int = 10):
    last: Exception | None = None
    for attempt in range(retries):
        conn = None
        try:
            conn = sqlite3.connect(str(db_path), timeout=20)
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute(sql, params)]
        except sqlite3.OperationalError as exc:
            last = exc
            time.sleep(1.0 + attempt)
        finally:
            if conn is not None:
                conn.close()
    raise RuntimeError(f"query failed: {last}")


def _runs(db_path: Path) -> list[dict]:
    return _query(
        db_path,
        "select id, run_type, triggered_by, status, sources_checked, companies_created, "
        "companies_updated, jobs_created, errors, started_at, finished_at "
        "from discovery_runs order by started_at",
    )


def _tail(path: Path, lines: int = 12) -> list[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:]
    except FileNotFoundError:
        return []


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="aca-failover-"))
    db_path = work / "failover.db"
    broker_dir = work / "celery"
    db_url = f"sqlite:///{db_path.as_posix()}"
    env = _child_env(db_url, broker_dir)
    worker_log = work / "worker.log"
    beat_log = work / "beat.log"

    _log(f"work dir: {work}")
    upgrade = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND), env=env, capture_output=True, text=True,
    )
    if upgrade.returncode != 0:
        print(upgrade.stdout[-1500:], upgrade.stderr[-1500:])
        return 1
    _log("schema at head; empty database ready")

    def start_worker():
        handle = open(worker_log, "a", encoding="utf-8")
        proc = subprocess.Popen(
            [sys.executable, "-m", "scripts.celery_worker_verify"],
            cwd=str(BACKEND), env=env, stdout=handle, stderr=subprocess.STDOUT,
        )
        return proc

    worker = start_worker()
    _log(f"worker started pid={worker.pid}")
    time.sleep(8)

    beat_handle = open(beat_log, "a", encoding="utf-8")
    beat = subprocess.Popen(
        [sys.executable, "-m", "scripts.celery_beat_verify"],
        cwd=str(BACKEND), env=env, stdout=beat_handle, stderr=subprocess.STDOUT,
    )
    _log(f"beat started pid={beat.pid} (schedule every {SCHEDULE_SECONDS}s)")

    # --- 1. trigger a discovery run through the real broker -------------------
    sys.path.insert(0, str(BACKEND))
    for key, value in env.items():
        os.environ[key] = value
    from app.workers.celery_app import celery_app  # noqa: E402
    from scripts.celery_fs_common import configure  # noqa: E402

    configure(celery_app)
    result = celery_app.send_task("app.workers.tasks.daily_discovery_task")
    _log(f"enqueued daily_discovery_task id={result.id}")

    # --- 2. wait until it is actually running, then kill the worker ----------
    killed_run = None
    deadline = time.time() + 90
    while time.time() < deadline:
        time.sleep(3)
        rows = _runs(db_path)
        running = [r for r in rows if r["status"] == "running"]
        if running:
            killed_run = running[-1]
            break
    if killed_run is None:
        _log("run never reached 'running'; aborting drill")
        for proc in (beat, worker):
            proc.terminate()
        return 2

    _log(f"run {killed_run['id'][:8]} is running — terminating worker pid={worker.pid} mid-run")
    worker.terminate()
    try:
        worker.wait(timeout=20)
    except subprocess.TimeoutExpired:
        worker.kill()
    _log(f"worker exit code: {worker.returncode}")

    time.sleep(4)
    after_kill = next(r for r in _runs(db_path) if r["id"] == killed_run["id"])
    _log(
        f"after kill -> run {killed_run['id'][:8]} status={after_kill['status']!r} "
        f"finished_at={after_kill['finished_at']}"
    )

    # --- 3. restart the worker while Beat keeps ticking ----------------------
    worker = start_worker()
    _log(f"worker restarted pid={worker.pid}")

    # --- 4. the next scheduled run must complete ----------------------------
    scheduled = None
    deadline = time.time() + WAIT_FOR_SCHEDULED_RUN
    while time.time() < deadline:
        time.sleep(5)
        rows = _runs(db_path)
        done = [
            r for r in rows
            if r["triggered_by"] == "scheduler" and r["status"] == "completed" and (r["sources_checked"] or 0) > 0
        ]
        if done:
            scheduled = done[0]
            break
    _log(
        "scheduled run completed" if scheduled
        else "no scheduled run completed within the window"
    )

    for proc in (beat, worker):
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
    time.sleep(3)

    # --- 5. audit -----------------------------------------------------------
    rows = _runs(db_path)
    dup_runs = _query(
        db_path,
        "select triggered_by, started_at, count(*) as n from discovery_runs "
        "group by triggered_by, started_at having n > 1",
    )
    dup_companies = _query(
        db_path,
        "select slug, count(*) as n from startup_companies group by slug having n > 1",
    )
    dup_domains = _query(
        db_path,
        "select domain, count(*) as n from startup_companies where domain != '' "
        "group by domain having n > 1",
    )
    dup_jobs = _query(
        db_path,
        "select source, external_id, count(*) as n from jobs "
        "group by source, external_id having n > 1",
    )
    job_total = _query(db_path, "select count(*) as n from jobs")[0]["n"]
    company_total = _query(db_path, "select count(*) as n from startup_companies")[0]["n"]

    # --- 6. recovery of the run killed mid-flight ---------------------------
    repair = subprocess.run(
        [sys.executable, "-m", "scripts.repair_stuck_runs", "--older-than-minutes", "0"],
        cwd=str(BACKEND), env=env, capture_output=True, text=True,
    )
    after_repair = next(r for r in _runs(db_path) if r["id"] == killed_run["id"])

    summary = {
        "work_dir": str(work),
        "database": str(db_path),
        "runs": [
            {k: r[k] for k in ("triggered_by", "status", "sources_checked", "companies_created",
                               "jobs_created", "started_at", "finished_at")}
            for r in rows
        ],
        "killed_run": {
            "id": killed_run["id"],
            "status_after_kill": after_kill["status"],
            "status_after_repair": after_repair["status"],
            "repair_output": repair.stdout.strip(),
            "repair_errors": after_repair["errors"],
        },
        "scheduled_run_completed": bool(scheduled),
        "duplicates": {
            "runs_started_same_second": dup_runs,
            "companies_same_slug": dup_companies,
            "companies_same_domain": dup_domains,
            "jobs_same_source_external_id": dup_jobs,
        },
        "totals": {"companies": company_total, "jobs": job_total},
        "worker_log_tail": _tail(worker_log, 14),
        "beat_log_tail": _tail(beat_log, 10),
    }
    print(json.dumps(summary, indent=2, default=str))

    no_dupes = not (dup_runs or dup_companies or dup_domains or dup_jobs)
    ok = bool(scheduled) and no_dupes and after_repair["status"] == "failed"
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
