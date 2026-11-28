from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_admin_user
from app.core.timeutils import iso_or_none
from app.db.session import get_db
from app.models import AuditLog, DiscoveryRun, IntegrationStatus, Job, StartupCompany, User
from app.schemas.requests import DiscoveryTriggerRequest
from app.services import audit
from app.services.pipeline import queue_discovery, run_discovery, source_registry
from app.services.serializers import run_out

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/runs")
def list_runs(
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    rows = list(
        db.execute(select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(limit)).scalars()
    )
    return {"items": [run_out(r) for r in rows]}


@router.get("/runs/{run_id}")
def get_run(run_id: str, user: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    run = db.get(DiscoveryRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return run_out(run)


@router.post("/runs")
def trigger_run(
    payload: DiscoveryTriggerRequest,
    user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    if payload.global_run:
        run = run_discovery(db, triggered_by=f"admin:{user.email}", research_limit=payload.research_limit)
        return run_out(run)
    run = queue_discovery(
        db, triggered_by=f"admin:{user.email}", user_id=user.id, research_limit=payload.research_limit
    )
    return run_out(run)


@router.get("/integrations")
def integration_health(user: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    rows = {row.name: row for row in db.execute(select(IntegrationStatus)).scalars()}
    return {
        "sources": [
            {
                **src,
                "state": rows[src["name"]].state if src["name"] in rows else "unknown",
                "last_success_at": iso_or_none(rows[src["name"]].last_success_at)
                if src["name"] in rows
                else None,
                "last_error": rows[src["name"]].last_error if src["name"] in rows else "",
                "items_last_run": rows[src["name"]].items_last_run if src["name"] in rows else 0,
            }
            for src in source_registry()
        ],
        "ai": {
            "configured": settings.llm_configured,
            "provider": settings.ai_provider,
            "model": settings.ai_model,
            "embeddings": settings.ai_embeddings_mode,
        },
        "github_oauth": settings.github_oauth_configured,
        "gmail_oauth": settings.gmail_oauth_configured,
        "gmail_simulation": settings.gmail_simulation,
        "live_discovery": settings.enable_live_discovery,
    }


@router.get("/stats")
def platform_stats(user: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    return {
        "users": int(db.execute(select(func.count(User.id))).scalar_one()),
        "startups": int(db.execute(select(func.count(StartupCompany.id))).scalar_one()),
        "jobs": int(db.execute(select(func.count(Job.id))).scalar_one()),
        "active_jobs": int(
            db.execute(select(func.count(Job.id)).where(Job.is_active.is_(True))).scalar_one()
        ),
        "runs": int(db.execute(select(func.count(DiscoveryRun.id))).scalar_one()),
    }


@router.get("/audit")
def audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    action: str | None = None,
    user: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc())
    if action:
        stmt = stmt.where(AuditLog.action == action)
    rows = list(db.execute(stmt.limit(limit)).scalars())
    return {
        "items": [
            {
                "id": r.id,
                "user_id": r.user_id,
                "action": r.action,
                "entity_type": r.entity_type,
                "entity_id": r.entity_id,
                "ip_address": r.ip_address,
                "meta": r.meta,
                "created_at": iso_or_none(r.created_at),
            }
            for r in rows
        ]
    }
