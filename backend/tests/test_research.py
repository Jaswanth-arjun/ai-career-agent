"""Research, hiring-status transitions, stale-job closure and founder evidence."""
from __future__ import annotations

from datetime import datetime, timezone

from app.services import founders as founder_service
from app.services import research as research_service
from app.services.ai.provider import AIResult
from app.services.discovery.base import DiscoveredCompany, DiscoveredJob, SourceResult, upsert_startup
from app.services.founders import discover_founders
from app.services.research import fetch_company_jobs, research_startup
from app.services.status import (
    ACTIVE_JOB_FOUND,
    HIRING_SIGNAL_FOUND,
    NO_PUBLIC_OPENING_FOUND,
    VERIFICATION_REQUIRED,
    refresh_hiring_status,
)
from tests import factories


def test_refresh_hiring_status_transitions(db):
    company, _ = upsert_startup(db, DiscoveredCompany(name="Status Co", website="https://status.test"))
    db.commit()
    assert refresh_hiring_status(db, company) == VERIFICATION_REQUIRED

    assert refresh_hiring_status(db, company, checked=True) == NO_PUBLIC_OPENING_FOUND

    job = factories.make_job(db, company, title="Intern", status="hiring_announcement")
    db.commit()
    assert refresh_hiring_status(db, company) == HIRING_SIGNAL_FOUND

    job.status = "verified_active"
    job.is_active = True
    db.commit()
    assert refresh_hiring_status(db, company) == ACTIVE_JOB_FOUND


def test_research_resolves_ats_website_and_marks_it_verified(db, monkeypatch):
    company, _ = upsert_startup(
        db,
        DiscoveredCompany(
            name="Ashby Co",
            website="",
            source="ashby",
            source_url="https://jobs.ashbyhq.com/ashbyco",
            ats_type="ashby",
            ats_token="ashbyco",
            verified=True,
        ),
    )
    db.commit()

    def fake_research(url, timeout=None, headers=None):
        if "jobs.ashbyhq.com" in url:
            return {
                "ok": True,
                "url": url,
                "domain": "jobs.ashbyhq.com",
                "title": "Ashby Co jobs",
                "text": "Ashby Co is hiring. Visit https://ashbyco.test for the company.",
                "links": ["https://ashbyco.test", "https://www.linkedin.com/company/ashbyco"],
                "meta_description": "",
                "text_hash": "x",
            }
        return {
            "ok": True,
            "url": "https://ashbyco.test",
            "domain": "ashbyco.test",
            "title": "Ashby Co — AI agents",
            "text": "We build AI agents for operations teams. Our platform uses Python.",
            "links": ["https://ashbyco.test/about"],
            "meta_description": "AI agents",
            "text_hash": "y",
        }

    monkeypatch.setattr(research_service, "research_website", fake_research)
    outcome = research_startup(db, company, force=True)
    db.commit()

    assert outcome["ok"] is True
    assert company.website == "https://ashbyco.test"
    assert company.website_verified is True
    assert company.verification_status == "verified_live"
    assert company.ats_type == "ashby"


def test_research_without_website_requires_verification(db):
    company, _ = upsert_startup(db, DiscoveredCompany(name="No Site Co", source="hn_who_is_hiring"))
    db.commit()
    outcome = research_startup(db, company, force=True)
    db.commit()
    assert outcome["ok"] is False
    assert company.hiring_status == VERIFICATION_REQUIRED


def test_fetch_company_jobs_closes_stale_openings(db, monkeypatch):
    company, _ = upsert_startup(
        db,
        DiscoveredCompany(
            name="Stale Co",
            website="https://stale.test",
            source="greenhouse",
            ats_type="greenhouse",
            ats_token="staleco",
            verified=True,
        ),
    )
    old = factories.make_job(db, company, title="Old Role", status="verified_active")
    old.source = "greenhouse"
    old.external_id = "gh-old"
    db.commit()

    monkeypatch.setattr(
        research_service,
        "fetch_greenhouse",
        lambda token, limit=30: SourceResult(source="greenhouse", ok=True, jobs=[]),
    )
    outcome = fetch_company_jobs(db, company)
    db.commit()

    assert outcome["ok"] is True
    assert old.is_active is False
    assert old.status == "historical"
    assert company.hiring_status == NO_PUBLIC_OPENING_FOUND
    assert company.last_job_check_at is not None


def test_fetch_company_jobs_active_sets_active_status(db, monkeypatch):
    company, _ = upsert_startup(
        db,
        DiscoveredCompany(
            name="Active Co",
            website="https://active.test",
            source="greenhouse",
            ats_type="greenhouse",
            ats_token="activeco",
            verified=True,
        ),
    )
    db.commit()
    job = DiscoveredJob(
        external_id="gh-1",
        title="Software Engineer Intern",
        company_name="Active Co",
        description="Python, React and SQL.",
        location="Remote",
        source="greenhouse",
        source_url="https://boards.greenhouse.io/activeco/jobs/1",
        status="verified_active",
    )
    monkeypatch.setattr(
        research_service,
        "fetch_greenhouse",
        lambda token, limit=30: SourceResult(source="greenhouse", ok=True, jobs=[job]),
    )
    outcome = fetch_company_jobs(db, company)
    db.commit()
    assert outcome["created"] == 1
    assert company.hiring_status == ACTIVE_JOB_FOUND


ABOUT_HTML = """
<html><body>
<h1>About Acme</h1>
<p>Jane Doe, Co-Founder &amp; CEO</p>
<p>Contact: <a href="mailto:jane.doe@acme.test">jane.doe@acme.test</a></p>
<p>John Smith — CTO</p>
</body></html>
"""

HOME_HTML = """
<html><body>
<h1>Acme builds AI agents</h1>
<a href="/about">About our team</a>
</body></html>
"""


class FakeFounderProvider:
    def structured(self, system, user, fallback, temperature=0.2):
        return AIResult(
            data={
                "people": [
                    {
                        "name": "Jane Doe",
                        "designation": "Co-Founder & CEO",
                        "public_email": "jane.doe@acme.test",
                        "profile_url": "",
                    },
                    {
                        "name": "Ghost Person",
                        "designation": "Co-Founder",
                        "public_email": "ghost@acme.test",
                        "profile_url": "",
                    },
                    {
                        "name": "John Smith",
                        "designation": "CTO",
                        "public_email": "",
                        "profile_url": "",
                    },
                ],
                "general_contact_email": "",
                "careers_url": "",
            },
            mode="llm",
            model="test",
        )


def test_founder_discovery_rejects_hallucinations_and_guesses(db, monkeypatch):
    company, _ = upsert_startup(db, DiscoveredCompany(name="Acme AI", website="https://acme.test"))
    db.commit()

    def fake_get_text(url, timeout=None, headers=None, with_status=False):
        if url.rstrip("/").endswith("/about"):
            value, final = ABOUT_HTML, "https://acme.test/about"
        else:
            value, final = HOME_HTML, "https://acme.test"
        return (value, final, 200) if with_status else (value, final)

    monkeypatch.setattr(founder_service, "http_get_text", fake_get_text)
    monkeypatch.setattr(founder_service, "get_provider", lambda: FakeFounderProvider())

    outcome = discover_founders(db, company, force=True)
    db.commit()
    names = {f.name for f in company.founders}
    assert "Jane Doe" in names
    assert "John Smith" in names
    assert "Ghost Person" not in names  # not present in fetched text

    jane = next(f for f in company.founders if f.name == "Jane Doe")
    assert jane.public_email == "jane.doe@acme.test"
    assert jane.email_verification_status == "public_listed"
    assert any("/about" in url for url in jane.source_urls)

    john = next(f for f in company.founders if f.name == "John Smith")
    assert john.public_email == ""
    assert john.email_verification_status == "unavailable"
    assert john.verification_status in {"VERIFIED", "PARTIALLY_VERIFIED"}
    assert john.evidence_url
