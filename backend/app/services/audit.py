"""Audit logging for security-relevant actions."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from app.models import AuditLog

logger = logging.getLogger("audit")


def log_event(
    db: Session,
    user_id: str | None,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    meta: dict[str, Any] | None = None,
    commit: bool = False,
) -> None:
    try:
        db.add(
            AuditLog(
                user_id=user_id,
                action=action[:80],
                entity_type=(entity_type or "")[:60] or None,
                entity_id=(str(entity_id) if entity_id else None),
                ip_address=(ip_address or "")[:64] or None,
                user_agent=(user_agent or "")[:300] or None,
                meta=meta,
                created_at=datetime.now(timezone.utc),
            )
        )
        if commit:
            db.commit()
    except Exception:  # pragma: no cover - never break a request for an audit write
        logger.exception("audit log write failed for action=%s", action)
