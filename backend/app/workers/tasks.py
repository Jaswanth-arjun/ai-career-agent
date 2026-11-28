"""Celery tasks: discovery, reply polling, housekeeping."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal, session_scope
from app.models import DiscoveryRun, EmailDraft, Job, StartupCompany, User
from app.services.pipeline import execute_run_in_thread, run_discovery
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.workers.tasks.run_discovery_task", bind=True, max_retries=2)
def run_discovery_task(self, run_id: str, research_limit: int = 14):
    """Execute a queued discovery run by id."""
    try:
        execute_run_in_thread(run_id, research_limit)
        return {"run_id": run_id, "status": "finished"}
    except Exception as exc:  # pragma: no cover
        logger.exception("discovery task failed")
        raise self.retry(exc=exc, countdown=120)


@celery_app.task(name="app.workers.tasks.daily_discovery_task", bind=True, max_retries=1)
def daily_discovery_task(self):
    """Beat entrypoint: one global run, then per-user matching is part of it."""
    with session_scope() as db:
        run = run_discovery(db, triggered_by="scheduler", research_limit=20)
        return {
            "run_id": run.id,
            "status": run.status,
            "stats": run.stats,
        }


@celery_app.task(name="app.workers.tasks.check_replies_task")
def check_replies_task():
    from app.services.gmail import check_replies
    from app.services.notifications import push_notifications

    checked = 0
    with session_scope() as db:
        users = list(db.execute(select(User).where(User.is_active.is_(True))).scalars())
        for user in users:
            if user.gmail_account is None:
                continue
            try:
                result = check_replies(db, user)
                checked += 1
                if result.get("replies"):
                    push_notifications(
                        db,
                        user,
                        [
                            {
                                "type": "reply",
                                "title": f"{result['replies']} new reply detected",
                                "body": "A founder replied to your outreach.",
                                "link": "/sent-emails",
                            }
                        ],
                    )
            except Exception:
                logger.exception("reply check failed for %s", user.id)
    return {"users_checked": checked}


@celery_app.task(name="app.workers.tasks.housekeeping_task")
def housekeeping_task():
    """Mark stale postings inactive and clear old queued runs."""
    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(days=45)
    with session_scope() as db:
        jobs = list(
            db.execute(
                select(Job).where(
                    Job.is_active.is_(True),
                    Job.status == "verified_active",
                    Job.last_verified_at.isnot(None),
                    Job.last_verified_at < stale_cutoff,
                )
            ).scalars()
        )
        for job in jobs:
            job.is_active = False
            job.status = "historical"
        stuck = list(
            db.execute(
                select(DiscoveryRun).where(
                    DiscoveryRun.status == "running",
                    DiscoveryRun.started_at < now - timedelta(hours=2),
                )
            ).scalars()
        )
        for run in stuck:
            run.status = "failed"
            run.errors = (run.errors or []) + ["marked failed by housekeeping (stuck > 2h)"]
        return {"jobs_closed": len(jobs), "runs_closed": len(stuck)}


@celery_app.task(name="app.workers.tasks.recalculate_user_task")
def recalculate_user_task(user_id: str):
    from app.services.matching import recalculate_for_user

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if user:
            stats = recalculate_for_user(db, user)
            db.commit()
            return stats
        return {"ok": False}
    finally:
        db.close()
