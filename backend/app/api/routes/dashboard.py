from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.timeutils import iso_or_none
from app.db.session import get_db
from app.models import (
    CandidateJobMatch,
    CandidateStartupMatch,
    DiscoveryRun,
    EmailDraft,
    Founder,
    IntegrationStatus,
    Job,
    Notification,
    SavedStartup,
    StartupCompany,
    User,
)
from app.services.notifications import list_notifications, unread_count
from app.services.profile import compute_completeness, get_or_create_profile
from app.services.serializers import (
    email_out,
    job_match_out,
    notification_out,
    run_out,
    startup_match_out,
)
from app.services.pipeline import latest_run

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    prefs = user.settings
    min_score = prefs.min_match_score if prefs else 50

    total_startups = int(
        db.execute(select(func.count(StartupCompany.id)).where(StartupCompany.is_active.is_(True))).scalar_one()
    )
    strong_matches = int(
        db.execute(
            select(func.count(CandidateStartupMatch.id)).where(
                CandidateStartupMatch.user_id == user.id, CandidateStartupMatch.score >= max(65, min_score)
            )
        ).scalar_one()
    )
    active_jobs = int(
        db.execute(select(func.count(Job.id)).where(Job.is_active.is_(True), Job.status == "verified_active")).scalar_one()
    )
    matched_jobs = int(
        db.execute(
            select(func.count(CandidateJobMatch.id)).where(
                CandidateJobMatch.user_id == user.id, CandidateJobMatch.score >= min_score
            )
        ).scalar_one()
    )
    potential = int(
        db.execute(
            select(func.count(CandidateStartupMatch.id)).where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.has_active_job.is_(False),
                CandidateStartupMatch.score >= min_score,
            )
        ).scalar_one()
    )
    matched_startup_ids = select(CandidateStartupMatch.startup_id).where(CandidateStartupMatch.user_id == user.id)
    verified_contacts = int(
        db.execute(
            select(func.count(Founder.id)).where(
                Founder.public_email != "", Founder.startup_id.in_(matched_startup_ids)
            )
        ).scalar_one()
    )
    awaiting = int(
        db.execute(
            select(func.count(EmailDraft.id)).where(
                EmailDraft.user_id == user.id, EmailDraft.status.in_(("pending_approval", "approved"))
            )
        ).scalar_one()
    )
    sent = int(
        db.execute(
            select(func.count(EmailDraft.id)).where(EmailDraft.user_id == user.id, EmailDraft.status == "sent")
        ).scalar_one()
    )
    replies = int(
        db.execute(
            select(func.count(EmailDraft.id)).where(
                EmailDraft.user_id == user.id, EmailDraft.replied_at.is_not(None)
            )
        ).scalar_one()
    )
    saved = int(
        db.execute(select(func.count(SavedStartup.id)).where(SavedStartup.user_id == user.id)).scalar_one()
    )

    run = latest_run(db)
    integrations = list(db.execute(select(IntegrationStatus).order_by(IntegrationStatus.name)).scalars())
    last_week = datetime.now(timezone.utc) - timedelta(days=7)
    new_this_week = int(
        db.execute(
            select(func.count(StartupCompany.id)).where(StartupCompany.created_at >= last_week)
        ).scalar_one()
    )

    top_matches = list(
        db.execute(
            select(CandidateStartupMatch)
            .where(CandidateStartupMatch.user_id == user.id, CandidateStartupMatch.score >= min_score)
            .order_by(CandidateStartupMatch.score.desc())
            .limit(5)
        ).scalars()
    )
    # Matched startups whose founders publish a personal address. These are
    # surfaced regardless of score so the daily dashboard always answers
    # "who can I email?" instead of only ranking fit.
    verified_founder_startups = select(Founder.startup_id).where(
        Founder.public_email != "",
        Founder.email_verification_status.in_(("public_listed", "user_verified")),
    )
    contactable_matches = list(
        db.execute(
            select(CandidateStartupMatch)
            .where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.status != "dismissed",
                CandidateStartupMatch.startup_id.in_(verified_founder_startups),
            )
            .order_by(CandidateStartupMatch.score.desc())
            .limit(4)
        ).scalars()
    )

    top_jobs = list(
        db.execute(
            select(CandidateJobMatch)
            .where(CandidateJobMatch.user_id == user.id, CandidateJobMatch.score >= min_score)
            .order_by(CandidateJobMatch.score.desc())
            .limit(5)
        ).scalars()
    )
    recent_emails = list(
        db.execute(
            select(EmailDraft)
            .where(EmailDraft.user_id == user.id, EmailDraft.status.in_(("sent", "pending_approval", "approved")))
            .order_by(EmailDraft.updated_at.desc())
            .limit(5)
        ).scalars()
    )

    return {
        "stats": {
            "total_startups": total_startups,
            "new_startups_this_week": new_this_week,
            "strong_matches": strong_matches,
            "active_jobs": active_jobs,
            "matched_jobs": matched_jobs,
            "potential_opportunities": potential,
            "verified_contacts": verified_contacts,
            "emails_awaiting_approval": awaiting,
            "emails_sent": sent,
            "recent_replies": replies,
            "saved_startups": saved,
            "unread_notifications": unread_count(db, user.id),
        },
        "profile": {
            "completeness": compute_completeness(profile),
            "skills": len(profile.skills),
            "has_resume": bool(profile.resume_text),
            "github_connected": user.github_account is not None,
            "gmail_connected": bool(user.gmail_account and user.gmail_account.send_enabled),
            "preferred_roles": profile.preferred_roles or [],
            "preferred_locations": profile.preferred_locations or [],
        },
        "latest_discovery": run_out(run) if run else None,
        "integrations": [
            {
                "name": i.name,
                "state": i.state,
                "configured": i.configured,
                "last_success_at": iso_or_none(i.last_success_at),
                "last_error": i.last_error,
                "items_last_run": i.items_last_run,
            }
            for i in integrations
        ],
        "ai": {
            "mode": "llm" if settings.llm_configured else "heuristic",
            "model": settings.ai_model if settings.llm_configured else "deterministic rules",
                "provider": settings.ai_provider,
                "embeddings": settings.ai_embeddings_mode,
            "embeddings": "openai" if settings.llm_configured else "local hashing (offline)",
            "note": (
                "LLM extraction, reasoning and email writing are active."
                if settings.llm_configured
                else "No BYNARA_API_KEY or OPENAI_API_KEY configured: extraction and emails use the deterministic rules engine. "
                "Nothing is presented as model output."
            ),
        },
        "top_startup_matches": [startup_match_out(m) for m in top_matches],
        "contactable_startups": [startup_match_out(m) for m in contactable_matches],
        "top_job_matches": [job_match_out(m) for m in top_jobs],
        "recent_emails": [email_out(e, include_bodies=False) for e in recent_emails],
        "scheduler": {
            "timezone": settings.scheduler_timezone,
            "hour": settings.daily_scan_hour,
            "celery_enabled": bool(settings.redis_url and not settings.celery_task_always_eager),
        },
    }


@router.get("/daily-opportunities")
def daily_opportunities(
    limit: int = Query(default=12, ge=1, le=50),
    offset: int = Query(default=0, ge=0),
    opportunity_type: str | None = Query(default=None, pattern="^(job_match|potential_fit)$"),
    min_score: int | None = Query(default=None, ge=0, le=100),
    include_dismissed: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = user.settings
    threshold = min_score if min_score is not None else (prefs.min_match_score if prefs else 50)
    stmt = select(CandidateStartupMatch).where(
        CandidateStartupMatch.user_id == user.id, CandidateStartupMatch.score >= threshold
    )
    if opportunity_type:
        stmt = stmt.where(CandidateStartupMatch.opportunity_type == opportunity_type)
    if not include_dismissed:
        stmt = stmt.where(CandidateStartupMatch.status != "dismissed")

    total = int(db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one())
    rows = list(
        db.execute(
            stmt.order_by(CandidateStartupMatch.is_new.desc(), CandidateStartupMatch.score.desc())
            .offset(offset)
            .limit(limit)
        ).scalars()
    )

    saved_ids = {
        s.startup_id for s in db.execute(select(SavedStartup).where(SavedStartup.user_id == user.id)).scalars()
    }
    items = []
    for match in rows:
        item = startup_match_out(match)
        item["saved"] = match.startup_id in saved_ids
        contacts = item.get("contacts") or {"founders": [], "company_email": ""}
        founders = contacts.get("founders") or []
        # Prefer a founder whose address is actually published, so the daily list
        # answers "who can I email?" rather than just naming the most senior person.
        best = next((f for f in founders if f["email_available"]), founders[0] if founders else None)
        item["verified_contact"] = (
            {
                "id": best["id"],
                "name": best["name"],
                "designation": best["designation"],
                "email": best["email"],
                "has_email": best["email_available"],
                "email_verification_status": best["email_verification_status"],
            }
            if best
            else None
        )
        existing_email = db.execute(
            select(EmailDraft.id, EmailDraft.status)
            .where(EmailDraft.user_id == user.id, EmailDraft.startup_id == match.startup_id)
            .order_by(EmailDraft.created_at.desc())
            .limit(1)
        ).first()
        item["email_draft"] = {"id": existing_email[0], "status": existing_email[1]} if existing_email else None
        items.append(item)

    return {"items": items, "total": total, "limit": limit, "offset": offset, "min_score": threshold}


@router.get("/notifications")
def dashboard_notifications(
    unread_only: bool = False,
    limit: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list_notifications(db, user.id, unread_only=unread_only, limit=limit)
    return {
        "items": [notification_out(n) for n in rows],
        "unread": unread_count(db, user.id),
    }


@router.get("/activity")
def activity(limit: int = Query(default=20, ge=1, le=100), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    runs = list(db.execute(select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(limit)).scalars())
    emails = list(
        db.execute(
            select(EmailDraft).where(EmailDraft.user_id == user.id).order_by(EmailDraft.updated_at.desc()).limit(limit)
        ).scalars()
    )
    events = []
    for run in runs:
        events.append(
            {
                "kind": "discovery",
                "at": iso_or_none(run.started_at),
                "title": f"Discovery run {run.status}",
                "detail": run.log_excerpt,
                "id": run.id,
            }
        )
    for e in emails:
        events.append(
            {
                "kind": "email",
                "at": iso_or_none(e.sent_at or e.updated_at),
                "title": f"Email {e.status}: {e.company_name}",
                "detail": e.subject,
                "id": e.id,
            }
        )
    events.sort(key=lambda x: x["at"] or "", reverse=True)
    return {"items": events[:limit]}
