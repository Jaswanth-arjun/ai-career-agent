"""Every "no public opening found" verdict must be backed by recorded evidence."""
from __future__ import annotations

from app.services import research as research_service
from app.services.discovery.base import DiscoveredCompany, SourceResult, upsert_startup
from app.services.research import fetch_company_jobs
from app.services.status import (
    NO_PUBLIC_OPENING_FOUND,
    VERIFICATION_REQUIRED,
    record_opening_check,
)


def _company(db, name: str, token: str):
    company, _ = upsert_startup(
        db,
        DiscoveredCompany(
            name=name,
            website=f"https://{token}.test",
            source="greenhouse",
            ats_type="greenhouse",
            ats_token=token,
            verified=True,
        ),
    )
    db.commit()
    return company


def test_empty_board_records_no_openings_evidence(db, monkeypatch):
    company = _company(db, "Evidence Co", "evidenceco")
    monkeypatch.setattr(
        research_service,
        "fetch_greenhouse",
        lambda token, limit=30: SourceResult(source="greenhouse", ok=True, jobs=[]),
    )

    outcome = fetch_company_jobs(db, company)
    db.commit()

    assert outcome["ok"] is True
    assert company.hiring_status == NO_PUBLIC_OPENING_FOUND
    checks = company.opening_checks or []
    assert checks, "a successful empty check must be recorded"
    latest = checks[-1]
    assert latest["source"] == "greenhouse_board"
    assert latest["outcome"] == "no_openings"
    assert latest["checked_at"], "the check timestamp is required evidence"


def test_failed_board_fetch_requires_verification(db, monkeypatch):
    company = _company(db, "Broken Board Co", "brokenboard")
    monkeypatch.setattr(
        research_service,
        "fetch_greenhouse",
        lambda token, limit=30: SourceResult(source="greenhouse", ok=False, error="HTTP 503"),
    )

    outcome = fetch_company_jobs(db, company)
    db.commit()

    assert outcome["ok"] is False
    # A failure must never be reported as "no openings".
    assert company.hiring_status == VERIFICATION_REQUIRED
    assert (company.opening_checks or [])[-1]["outcome"] == "error"


def test_record_opening_check_keeps_only_latest_forty(db):
    company = _company(db, "Many Checks Co", "manychecks")
    for index in range(45):
        record_opening_check(company, "company_website", f"https://manychecks.test/{index}")
    db.commit()
    assert len(company.opening_checks) == 40
    assert company.opening_checks[-1]["url"].endswith("/44")
