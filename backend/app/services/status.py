"""Startup-level hiring classification.

The four states are deliberately distinct so the UI can never present a
potential fit as a live vacancy:

* ``ACTIVE_JOB_FOUND``          — at least one verified, currently active posting
* ``HIRING_SIGNAL_FOUND``       — a public hiring announcement, not a verified posting
* ``NO_PUBLIC_OPENING_FOUND``   — we checked and found no public opening
* ``VERIFICATION_REQUIRED``     — we have not checked yet
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, StartupCompany

ACTIVE_JOB_FOUND = "ACTIVE_JOB_FOUND"
HIRING_SIGNAL_FOUND = "HIRING_SIGNAL_FOUND"
NO_PUBLIC_OPENING_FOUND = "NO_PUBLIC_OPENING_FOUND"
VERIFICATION_REQUIRED = "VERIFICATION_REQUIRED"

ALL_STATUSES = (
    ACTIVE_JOB_FOUND,
    HIRING_SIGNAL_FOUND,
    NO_PUBLIC_OPENING_FOUND,
    VERIFICATION_REQUIRED,
)


def refresh_hiring_status(
    db: Session, company: StartupCompany, checked: bool = False, unparsed_careers: bool = False
) -> str:
    """Recompute the startup hiring status from its persisted jobs."""
    if checked:
        company.last_job_check_at = datetime.now(timezone.utc)

    rows = list(db.execute(select(Job).where(Job.startup_id == company.id)).scalars())
    has_active = any(j.is_active and j.status == "verified_active" for j in rows)
    has_signal = any(j.is_active and j.status == "hiring_announcement" for j in rows)

    if has_active:
        status = ACTIVE_JOB_FOUND
    elif has_signal:
        status = HIRING_SIGNAL_FOUND
    elif unparsed_careers:
        status = VERIFICATION_REQUIRED
    elif company.last_job_check_at is not None:
        status = NO_PUBLIC_OPENING_FOUND
    else:
        status = VERIFICATION_REQUIRED

    company.hiring_status = status
    return status
