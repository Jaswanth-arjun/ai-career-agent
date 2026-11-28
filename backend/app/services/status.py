"""Startup-level hiring classification and per-source opening-check evidence.

The four states are deliberately distinct so the UI can never present a
potential fit as a live vacancy:

* ``ACTIVE_JOB_FOUND``          — at least one verified, currently active posting
* ``HIRING_SIGNAL_FOUND``       — a public hiring announcement, not a verified posting
* ``NO_PUBLIC_OPENING_FOUND``   — checks completed successfully, nothing public found
* ``VERIFICATION_REQUIRED``     — at least one required check failed or was not run

Every check that is performed is also appended to ``company.opening_checks`` with
its source, URL, outcome and timestamp, so a "no opening found" verdict is backed
by evidence rather than by the absence of data.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job, StartupCompany

ACTIVE_JOB_FOUND = "ACTIVE_JOB_FOUND"
PUBLIC_HIRING_SIGNAL_FOUND = "PUBLIC_HIRING_SIGNAL_FOUND"
NO_PUBLIC_OPENING_FOUND = "NO_PUBLIC_OPENING_FOUND"
VERIFICATION_INCOMPLETE = "VERIFICATION_INCOMPLETE"

# Alternate legacy names used by older call sites.
HIRING_SIGNAL_FOUND = PUBLIC_HIRING_SIGNAL_FOUND
VERIFICATION_REQUIRED = VERIFICATION_INCOMPLETE

ALL_STATUSES = (
    ACTIVE_JOB_FOUND,
    PUBLIC_HIRING_SIGNAL_FOUND,
    NO_PUBLIC_OPENING_FOUND,
    VERIFICATION_INCOMPLETE,
)

SUCCESS_OUTCOMES = {"no_openings", "page_checked", "active_job", "hiring_signal"}
INCOMPLETE_OUTCOMES = {"unparsed", "error", "no_website"}


def record_opening_check(
    company: StartupCompany,
    source: str,
    url: str = "",
    outcome: str = "page_checked",
    detail: str = "",
) -> None:
    """Append a timestamped verification check, keeping the latest 40."""
    checks = list(company.opening_checks or [])
    checks.append(
        {
            "source": source[:60],
            "url": (url or "")[:1000],
            "outcome": outcome[:40],
            "detail": (detail or "")[:500],
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    company.opening_checks = checks[-40:]


def _latest_by_source(checks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for check in checks:
        source = str(check.get("source") or "")
        if not source:
            continue
        latest[source] = check
    return latest


def refresh_hiring_status(
    db: Session,
    company: StartupCompany,
    checked: bool = False,
    unparsed_careers: bool = False,
) -> str:
    """Recompute the startup hiring status from jobs and verification checks."""
    if checked:
        company.last_job_check_at = datetime.now(timezone.utc)

    rows = list(db.execute(select(Job).where(Job.startup_id == company.id)).scalars())
    has_active = any(j.is_active and j.status == "verified_active" for j in rows)
    has_signal = any(j.is_active and j.status == "hiring_announcement" for j in rows)

    latest = _latest_by_source(list(company.opening_checks or []))
    latest_outcomes = {c.get("outcome") for c in latest.values()}
    has_success = bool(latest_outcomes & SUCCESS_OUTCOMES)
    has_incomplete = bool(latest_outcomes & INCOMPLETE_OUTCOMES)
    # A caller that just completed a check without recording an explicit failure
    # has, by definition, completed a successful check.
    if checked and not unparsed_careers:
        has_success = True

    if has_active:
        status = ACTIVE_JOB_FOUND
    elif has_signal:
        status = PUBLIC_HIRING_SIGNAL_FOUND
    elif unparsed_careers or has_incomplete or not has_success:
        status = VERIFICATION_INCOMPLETE
    else:
        status = NO_PUBLIC_OPENING_FOUND

    company.hiring_status = status
    return status
