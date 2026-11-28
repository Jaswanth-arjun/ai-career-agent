"""In-app notifications with per-user preferences and de-duplication."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Notification, User

PREF_MAP = {
    "high_match": "notify_high_match",
    "new_job": "notify_new_jobs",
    "email_ready": "notify_email_ready",
    "reply": "notify_replies",
    "contact_verified": "notify_high_match",
    "discovery_complete": "notify_new_jobs",
}


def push_notifications(db: Session, user: User, items: list[dict[str, Any]]) -> int:
    if not items:
        return 0
    prefs = user.settings
    created = 0
    cutoff = datetime.now(timezone.utc) - timedelta(hours=12)
    for item in items:
        ntype = str(item.get("type") or "info")
        pref_attr = PREF_MAP.get(ntype)
        if prefs and pref_attr and not getattr(prefs, pref_attr, True):
            continue
        title = str(item.get("title") or "")[:300]
        link = str(item.get("link") or "")[:400]
        duplicate = db.execute(
            select(Notification.id).where(
                Notification.user_id == user.id,
                Notification.title == title,
                Notification.link == link,
                Notification.created_at >= cutoff,
            )
        ).first()
        if duplicate:
            continue
        db.add(
            Notification(
                user_id=user.id,
                type=ntype[:60],
                title=title,
                body=str(item.get("body") or "")[:2000],
                link=link,
                severity=str(item.get("severity") or "info")[:20],
                meta=item.get("meta"),
                created_at=datetime.now(timezone.utc),
            )
        )
        created += 1
    db.flush()
    return created


def unread_count(db: Session, user_id: str) -> int:
    return int(
        db.execute(
            select(func.count(Notification.id)).where(
                Notification.user_id == user_id, Notification.is_read.is_(False)
            )
        ).scalar_one()
    )


def list_notifications(db: Session, user_id: str, unread_only: bool = False, limit: int = 50) -> list[Notification]:
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(limit)
    return list(db.execute(stmt).scalars())


def mark_read(db: Session, user_id: str, notification_id: str | None = None) -> int:
    stmt = select(Notification).where(Notification.user_id == user_id, Notification.is_read.is_(False))
    if notification_id:
        stmt = stmt.where(Notification.id == notification_id)
    rows = list(db.execute(stmt).scalars())
    for row in rows:
        row.is_read = True
    db.flush()
    return len(rows)
