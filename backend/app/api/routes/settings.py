from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings as app_settings
from app.core.deps import get_current_user
from app.core.timeutils import iso_or_none
from app.db.session import get_db
from app.models import IntegrationStatus, SuppressionEntry, User
from app.schemas.requests import SettingsUpdate, SuppressionRequest
from app.services import audit
from app.services.pipeline import source_registry
from app.services.profile import get_or_create_profile, get_or_create_settings
from app.services.serializers import profile_out, settings_out

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def read_settings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prefs = get_or_create_settings(db, user)
    profile = get_or_create_profile(db, user)
    db.commit()
    return {
        "settings": settings_out(prefs),
        "profile": {
            "preferred_roles": profile.preferred_roles or [],
            "preferred_locations": profile.preferred_locations or [],
            "employment_types": profile.employment_types or [],
        },
        "capabilities": {
            "llm": app_settings.llm_configured,
            "github_oauth": app_settings.github_oauth_configured,
            "gmail_oauth": app_settings.gmail_oauth_configured,
            "gmail_simulation": app_settings.gmail_simulation,
            "live_discovery": app_settings.enable_live_discovery,
            "max_daily_emails": app_settings.max_daily_emails,
        },
    }


@router.put("")
def update_settings(
    payload: SettingsUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = get_or_create_settings(db, user)
    profile = get_or_create_profile(db, user)
    data = payload.model_dump(exclude_unset=True)

    for field in (
        "discovery_frequency",
        "min_match_score",
        "remote_only",
        "notify_high_match",
        "notify_new_jobs",
        "notify_email_ready",
        "notify_replies",
        "notify_email_channel",
        "auto_generate_emails",
        "auto_send_outreach",
        "auto_generate_min_score",
        "email_signature",
        "timezone",
        "daily_scan_hour",
        "daily_email_limit",
        "llm_temperature",
        "weights_job",
        "weights_fit",
    ):
        if field in data and data[field] is not None:
            setattr(prefs, field, data[field])

    for field in ("preferred_locations", "preferred_roles", "employment_types"):
        if field in data and data[field] is not None:
            setattr(prefs, field, data[field])
            setattr(profile, field, data[field])

    audit.log_event(db, user.id, "settings.update", "user_settings", prefs.id, meta={"fields": list(data.keys())})
    db.commit()
    return {"settings": settings_out(prefs), "message": "Settings saved"}


@router.get("/integrations")
def integrations(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = {row.name: row for row in db.execute(select(IntegrationStatus)).scalars()}
    sources = []
    for src in source_registry():
        row = rows.get(src["name"])
        sources.append(
            {
                **src,
                "state": row.state if row else ("ready" if src["configured"] else "not_configured"),
                "last_success_at": iso_or_none(row.last_success_at) if row else None,
                "last_error": row.last_error if row else "",
                "items_last_run": row.items_last_run if row else 0,
            }
        )
    return {
        "sources": sources,
        "accounts": {
            "github": {
                "configured": app_settings.github_oauth_configured,
                "connected": user.github_account is not None,
                "login": user.github_account.login if user.github_account else "",
                "mode": (
                    "oauth" if user.github_account and user.github_account.access_token_encrypted else
                    "public" if user.github_account else "disconnected"
                ),
            },
            "gmail": {
                "configured": app_settings.gmail_oauth_configured,
                "connected": bool(user.gmail_account and user.gmail_account.send_enabled),
                "email_address": user.gmail_account.email_address if user.gmail_account else "",
                "simulation_available": app_settings.gmail_simulation,
            },
            "ai": {
                "configured": app_settings.llm_configured,
                "mode": "llm" if app_settings.llm_configured else "heuristic",
                "model": app_settings.ai_model if app_settings.llm_configured else "deterministic rules",
                "provider": app_settings.ai_provider,
                "embeddings": app_settings.ai_embeddings_mode,
            },
        },
        "scheduler": {
            "celery": bool(app_settings.redis_url),
            "timezone": app_settings.scheduler_timezone,
            "hour": app_settings.daily_scan_hour,
            "minute": app_settings.daily_scan_minute,
        },
    }


@router.get("/suppression")
def list_suppression(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = list(
        db.execute(
            select(SuppressionEntry)
            .where(SuppressionEntry.user_id == user.id)
            .order_by(SuppressionEntry.created_at.desc())
        ).scalars()
    )
    return {
        "items": [
            {"id": r.id, "email": r.email, "reason": r.reason, "created_at": iso_or_none(r.created_at)}
            for r in rows
        ]
    }


@router.post("/suppression")
def add_suppression(
    payload: SuppressionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    existing = db.execute(
        select(SuppressionEntry).where(SuppressionEntry.user_id == user.id, SuppressionEntry.email == email)
    ).scalar_one_or_none()
    if existing:
        return {"ok": True, "message": "Already suppressed", "id": existing.id}
    entry = SuppressionEntry(user_id=user.id, email=email, reason=payload.reason[:200])
    db.add(entry)
    audit.log_event(db, user.id, "settings.suppression_add", "suppression", email)
    db.commit()
    return {"ok": True, "message": f"{email} will never be contacted", "id": entry.id}


@router.delete("/suppression/{entry_id}")
def remove_suppression(entry_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    entry = db.get(SuppressionEntry, entry_id)
    if entry is None or entry.user_id != user.id:
        raise HTTPException(status_code=404, detail="Entry not found")
    db.delete(entry)
    db.commit()
    return {"ok": True}


@router.delete("/account")
def delete_account(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Full account erasure. Cascades to all owned data."""
    audit.log_event(db, user.id, "account.delete", "user", user.id)
    db.delete(user)
    db.commit()
    return {"ok": True, "message": "Account and all associated data deleted"}
