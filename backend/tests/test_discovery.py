"""Discovery: normalisation, idempotent upserts, adapters, and pipeline safety."""
from __future__ import annotations

from datetime import datetime, timezone

import app.services.discovery.sources as sources
from app.models import DiscoveryRun, Job, StartupCompany
from app.services.discovery.base import DiscoveredCompany, DiscoveredJob, upsert_job, upsert_startup
from app.services.pipeline import collect_from_sources, run_discovery, source_registry
from app.services.text import slugify


def test_upsert_startup_is_idempotent_by_domain(db):
    data = DiscoveredCompany(
        name="Acme AI Labs",
        website="https://acme-ai.test",
        description="AI workflow automation",
        source="test",
        source_url="https://acme-ai.test/careers",
        verified=True,
    )
    company, created = upsert_startup(db, data)
    db.commit()
    assert created is True
    assert company.slug == slugify("Acme AI Labs")
    assert company.verification_status == "verified_live"
    assert company.domain == "acme-ai.test"

    again, created_again = upsert_startup(
        db, DiscoveredCompany(name="Acme AI Labs Inc", website="https://acme-ai.test", source="test")
    )
    db.commit()
    assert created_again is False
    assert again.id == company.id


def test_upsert_job_is_idempotent_and_extracts_skills(db):
    company, _ = upsert_startup(
        db, DiscoveredCompany(name="Beta Robotics", website="https://beta-robotics.test", source="test")
    )
    job_data = DiscoveredJob(
        external_id="beta-1",
        title="Software Engineer Intern",
        company_name="Beta Robotics",
        description="Build Python and FastAPI services plus React dashboards. Remote friendly.",
        location="Remote",
        source="test",
        source_url="https://beta-robotics.test/jobs/1",
        status="verified_active",
    )
    job, created = upsert_job(db, job_data, company)
    db.commit()
    assert created is True
    assert job.is_active is True
    assert job.is_remote is True
    assert {"Python", "FastAPI", "React"} <= set(job.required_skills)

    again, created_again = upsert_job(db, job_data, company)
    db.commit()
    assert created_again is False
    assert again.id == job.id
    assert db.query(Job).filter(Job.external_id == "beta-1").count() == 1


def test_greenhouse_adapter_parses_public_payload(monkeypatch):
    def fake_get(url, params=None, timeout=None, retries=2):
        if url.endswith("/jobs"):
            return {
                "jobs": [
                    {
                        "id": 9001,
                        "title": "Backend Engineering Intern",
                        "location": {"name": "Bengaluru, India"},
                        "departments": [{"name": "Engineering"}],
                        "content": "<p>Python, FastAPI and PostgreSQL.</p>",
                        "absolute_url": "https://boards.greenhouse.io/acme/jobs/9001",
                        "updated_at": "2026-01-10T09:00:00Z",
                    }
                ]
            }
        return {"name": "Acme", "content": "<p>We build AI tools. https://acme.test</p>"}

    monkeypatch.setattr(sources, "http_get_json", fake_get)
    result = sources.fetch_greenhouse("acme")

    assert result.ok is True
    assert result.error == ""
    assert len(result.companies) == 1
    assert result.companies[0].name == "Acme"
    assert result.companies[0].ats_type == "greenhouse"
    assert result.companies[0].verified is True
    assert len(result.jobs) == 1
    job = result.jobs[0]
    assert job.status == "verified_active"
    assert job.verification_method == "ats_api"
    assert job.external_id == "gh-acme-9001"
    assert job.location == "Bengaluru, India"
    assert "Python" in job.description


def test_lever_adapter_parses_public_payload(monkeypatch):
    def fake_get(url, params=None, timeout=None, retries=2):
        return [
            {
                "id": "lev-77",
                "text": "Full Stack Intern",
                "categories": {"location": "Remote", "team": "Engineering", "commitment": "Internship"},
                "descriptionPlain": "Work with React and Node.js on product features.",
                "hostedUrl": "https://jobs.lever.co/acme/lev-77",
                "createdAt": 1767225600000,
                "workplaceType": "remote",
            }
        ]

    monkeypatch.setattr(sources, "http_get_json", fake_get)
    result = sources.fetch_lever("acme")

    assert result.ok is True
    assert len(result.companies) == 1
    assert result.companies[0].ats_type == "lever"
    assert len(result.jobs) == 1
    assert result.jobs[0].remote is True
    assert result.jobs[0].employment_type == "Internship"
    assert result.jobs[0].application_url == "https://jobs.lever.co/acme/lev-77"


def test_adapter_reports_failure_without_fabricating(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(sources, "http_get_json", boom)
    result = sources.fetch_ashby("acme")
    assert result.ok is False
    assert "network down" in result.error
    assert result.companies == []
    assert result.jobs == []


def test_collect_from_sources_respects_live_discovery_switch(db):
    run = DiscoveryRun(
        run_type="manual", status="queued", triggered_by="test", started_at=datetime.now(timezone.utc)
    )
    db.add(run)
    db.commit()

    totals = collect_from_sources(db, run)
    db.commit()
    assert totals["sources_checked"] == 0
    assert totals["companies_discovered"] == 0
    assert totals["jobs_discovered"] == 0
    assert totals["sources_failed"] == 0
    assert run.source_summary and run.source_summary[0]["skipped"] is True
    assert "disabled" in run.log_excerpt.lower()


def test_run_discovery_marks_completed(db, monkeypatch):
    import app.services.pipeline as pipeline

    monkeypatch.setattr(pipeline, "research_pending_companies", lambda db_, run_, limit=14: {"researched": 0})
    monkeypatch.setattr(
        pipeline, "match_and_draft_for_users", lambda db_, run_: {"users": 0, "startup_matches": 0, "job_matches": 0}
    )

    run = run_discovery(db, triggered_by="manual")
    db.refresh(run)
    assert run.status == "completed"
    assert run.finished_at is not None
    assert run.duration_seconds is not None
    assert run.sources_checked == 0
    assert run.companies_created == 0
    assert run.jobs_created == 0
    assert "trigger=manual" in run.log_excerpt


def test_source_registry_declares_credential_requirements():
    registry = {entry["name"]: entry for entry in source_registry()}
    assert {
        "greenhouse",
        "lever",
        "ashby",
        "hn_who_is_hiring",
        "remotive",
        "arbeitnow",
        "yc_directory",
        "product_hunt",
        "techcrunch",
        "github",
        "search_api",
    } <= set(registry)
    for name in ("greenhouse", "lever", "ashby", "hn_who_is_hiring", "remotive", "arbeitnow", "product_hunt", "techcrunch", "github"):
        assert registry[name]["requires_credentials"] is False
    # Brave Search is opt-in and must say so rather than pretending to work.
    assert registry["search_api"]["requires_credentials"] is True
    assert registry["search_api"]["configured"] is False


def test_hn_company_name_filter_rejects_prose():
    from app.services.discovery.sources import _plausible_company_name

    assert _plausible_company_name("Stripe")
    assert _plausible_company_name("The Exploration Company")
    assert _plausible_company_name("Go For Climate e.V.")
    assert not _plausible_company_name("Knowing python is necessary?")
    assert not _plausible_company_name("I have 5+ yoe in Java/Full stack")
    assert not _plausible_company_name("We are looking for engineers")


def test_startup_slug_and_domain_normalisation(db):
    company, _ = upsert_startup(
        db, DiscoveredCompany(name="  Delta   Systems ", website="https://www.delta-systems.test/about")
    )
    db.commit()
    assert company.slug == "delta-systems"
    assert company.domain == "delta-systems.test"
    assert company.name == "Delta   Systems"
    assert db.query(StartupCompany).filter(StartupCompany.id == company.id).count() == 1


PRODUCT_HUNT_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title>Acme Copilot</title>
    <link rel="alternate" href="https://www.producthunt.com/products/acme-copilot"/>
    <published>2026-11-27T10:00:00-08:00</published>
    <content type="html">&lt;p&gt;AI copilot for sales teams&lt;/p&gt;&lt;p&gt;&lt;a href="https://www.producthunt.com/r/p/1"&gt;Link&lt;/a&gt;&lt;/p&gt;</content>
    <author><name>Jane Maker</name></author>
  </entry>
</feed>"""

TECHCRUNCH_RSS = """<?xml version="1.0"?>
<rss version="2.0"><channel>
  <item>
    <title>Acme AI raises $12M to automate sales</title>
    <link>https://techcrunch.com/2026/11/26/acme-ai-raises-12m/</link>
    <description><![CDATA[Acme AI builds AI agents for sales teams.]]></description>
    <pubDate>Thu, 26 Nov 2026 20:03:54 +0000</pubDate>
    <category>AI</category>
  </item>
  <item>
    <title>Nvidia hits pause on chip shipments</title>
    <link>https://techcrunch.com/2026/11/26/nvidia/</link>
    <description><![CDATA[Not a company launch.]]></description>
  </item>
</channel></rss>"""


def test_product_hunt_feed_connector(monkeypatch):
    monkeypatch.setattr(sources, "http_get_text", lambda url, timeout=None, headers=None: (PRODUCT_HUNT_ATOM, url))
    result = sources.fetch_product_hunt(limit=10)
    assert result.ok is True
    assert len(result.companies) == 1
    company = result.companies[0]
    assert company.name == "Acme Copilot"
    assert "AI copilot" in company.description
    assert company.source == "product_hunt"
    assert company.verification_status == "unverified"
    assert company.source_url.endswith("/products/acme-copilot")


def test_techcrunch_rss_connector(monkeypatch):
    monkeypatch.setattr(sources, "http_get_text", lambda url, timeout=None, headers=None: (TECHCRUNCH_RSS, url))
    result = sources.fetch_techcrunch(limit=10)
    assert result.ok is True
    assert len(result.companies) == 1
    company = result.companies[0]
    assert company.name == "Acme AI"
    assert company.source == "techcrunch"
    assert "raises" in company.raw["article_title"].lower()
    assert company.verification_status == "unverified"


def test_github_connector_keeps_organizations(monkeypatch):
    payload = {
        "items": [
            {
                "owner": {"login": "acme-ai", "type": "Organization"},
                "full_name": "acme-ai/platform",
                "homepage": "https://acme-ai.test",
                "description": "AI agents platform for sales teams",
                "topics": ["ai", "startup"],
                "language": "Python",
                "html_url": "https://github.com/acme-ai/platform",
                "stargazers_count": 120,
            },
            {
                "owner": {"login": "random-dev", "type": "User"},
                "full_name": "random-dev/scripts",
                "homepage": "",
                "description": "personal scripts",
                "topics": [],
                "language": "Shell",
                "html_url": "https://github.com/random-dev/scripts",
                "stargazers_count": 2,
            },
        ]
    }
    monkeypatch.setattr(sources, "http_get_json", lambda *a, **k: payload)
    result = sources.fetch_github_discovery(limit=10)
    assert result.ok is True
    assert len(result.companies) == 1
    company = result.companies[0]
    assert company.name == "acme-ai"
    assert company.website == "https://acme-ai.test"
    assert "Python" in company.technologies
    assert company.verification_status == "unverified"


def test_search_api_waits_for_configuration(monkeypatch):
    monkeypatch.setattr(sources.settings, "brave_search_api_key", "")
    result = sources.fetch_search_api()
    assert result.skipped is True
    assert result.ok is False
    assert "BRAVE_SEARCH_API_KEY" in result.note


def test_search_api_parsing_filters_directories(monkeypatch):
    monkeypatch.setattr(sources.settings, "brave_search_api_key", "test-key")
    payload = {
        "web": {
            "results": [
                {"title": "Acme AI - AI agents for sales", "url": "https://acme-ai.test", "description": "AI agents"},
                {"title": "Acme on LinkedIn", "url": "https://www.linkedin.com/company/acme", "description": ""},
            ]
        }
    }
    monkeypatch.setattr(sources, "http_get_json", lambda *a, **k: payload)
    result = sources.fetch_search_api(limit=5)
    assert result.ok is True
    assert len(result.companies) == 1
    assert result.companies[0].name == "Acme AI"
    assert result.companies[0].website == "https://acme-ai.test"
