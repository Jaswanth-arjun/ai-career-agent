"""Founder discovery: evidence grading, NOT_FOUND, duplicates, email statuses.

All HTTP is mocked; no network is used and no predefined founder list exists —
every expected name below is produced by the extractor from the fixture pages.
Each test owns a unique domain so the shared test database cannot mix companies.
"""
from __future__ import annotations

import uuid

from app.models import Founder, StartupCompany
from app.services import founders as founders_mod
from app.services.ai.provider import HeuristicProvider

HOME_HTML = (
    "<html><body><h1>Acme</h1>"
    "<p>Acme builds widgets and supply software for industrial manufacturers across Europe.</p>"
    "</body></html>"
)

TEAM_HTML = (
    "<html><body><h2>Our team</h2>"
    "<p>Jane Doe</p><p>Co-founder and CEO</p>"
    "<p>Jane built supply software for industrial manufacturers across Europe for a decade "
    "before starting Acme with the rest of the founding team in 2021.</p>"
    "</body></html>"
)

YC_HTML = (
    "<html><body><h3>Active Founders</h3>"
    "<p>Jane Doe</p><p>Founder/CEO</p>"
    "<p>Jane Doe is the founder and CEO of Acme Test, a company building supply software "
    "for industrial manufacturers across Europe.</p>"
    "</body></html>"
)

REGISTRY_URL = "https://www.ycombinator.com/companies/acme"


def _company(db, *, source_urls=None):
    slug = f"fd-{uuid.uuid4().hex[:8]}"
    website = f"https://{slug}.test"
    company = StartupCompany(
        slug=slug,
        name=f"Acme {slug}",
        website=website,
        domain=f"{slug}.test",
        source_urls=source_urls or [],
        discovery_source="test",
    )
    db.add(company)
    db.commit()
    return company


def _mock_http(monkeypatch, pages: dict[str, str]):
    normalized = {k.rstrip("/"): v for k, v in pages.items()}

    def fake(url: str, timeout=None, headers=None, with_status=False):  # noqa: ANN001
        key = url.rstrip("/")
        if key in normalized:
            if with_status:
                return normalized[key], key, 200
            return normalized[key], key
        raise RuntimeError(f"404 {url}")

    monkeypatch.setattr(founders_mod, "http_get_text", fake)
    monkeypatch.setattr(founders_mod, "get_provider", lambda: HeuristicProvider())


def test_no_founder_information_returns_not_found(db, monkeypatch):
    """TEST C: no public founder information -> NOT_FOUND, never a placeholder."""
    company = _company(db)
    _mock_http(monkeypatch, {company.website: HOME_HTML})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["status"] == "NOT_FOUND"
    assert company.founder_discovery_status == "NOT_FOUND"
    assert db.query(Founder).filter(Founder.startup_id == company.id).count() == 0


def test_founder_on_company_team_page_is_verified_with_evidence(db, monkeypatch):
    """TEST B (offline): a real team page yields a VERIFIED founder + evidence."""
    company = _company(db)
    _mock_http(
        monkeypatch,
        {
            company.website: HOME_HTML,
            f"{company.website}/team": TEAM_HTML,
            f"{company.website}/about": "<html><body><p>About Acme and its widgets.</p></body></html>",
        },
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert result["status"] in {"VERIFIED", "PARTIALLY_VERIFIED"}
    assert len(rows) == 1
    founder = rows[0]
    assert founder.name == "Jane Doe"
    assert founder.verification_status == "VERIFIED"
    assert founder.evidence_url == f"{company.website}/team"
    assert "Jane Doe" in founder.evidence_excerpt
    assert founder.official_website == company.website
    assert founder.discovered_at is not None and founder.last_verified_at is not None


def test_registry_only_evidence_is_partially_verified(db, monkeypatch):
    company = _company(db, source_urls=[REGISTRY_URL])
    _mock_http(monkeypatch, {company.website: HOME_HTML, REGISTRY_URL: YC_HTML})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.verification_status == "PARTIALLY_VERIFIED"
    assert "ycombinator.com" in founder.evidence_url


def test_same_founder_from_two_sources_is_not_duplicated(db, monkeypatch):
    """TEST D: team page + registry listing produce one row, and reruns update."""
    company = _company(db, source_urls=[REGISTRY_URL])
    _mock_http(
        monkeypatch,
        {
            company.website: HOME_HTML,
            f"{company.website}/team": TEAM_HTML,
            REGISTRY_URL: YC_HTML,
        },
    )

    first = founders_mod.discover_founders(db, company, force=True)
    db.commit()
    second = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert len(rows) == 1
    assert first["created"] + second["created"] == 1
    assert second["updated"] == 1
    assert rows[0].verification_status == "VERIFIED"  # company page wins


def test_public_email_beside_founder_is_verified(db, monkeypatch):
    """TEST E: only an address published next to the person is VERIFIED."""
    company = _company(db)
    team_with_email = TEAM_HTML.replace(
        "</body>", '<p><a href="mailto:jane@acme.test">jane@acme.test</a></p></body>'
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/team": team_with_email},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.contact_status == "VERIFIED_PUBLIC_EMAIL"
    assert founder.public_email == "jane@acme.test"
    assert founder.email_verification_status == "public_listed"


def test_no_email_and_no_contact_means_contact_not_found(db, monkeypatch):
    company = _company(db)
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.contact_status == "CONTACT_NOT_FOUND"
    assert founder.public_email == ""
    assert founder.unverified_email == ""


def test_section_heading_is_never_stored_as_a_person(db, monkeypatch):
    company = _company(db)
    _mock_http(
        monkeypatch,
        {
            company.website: HOME_HTML,
            f"{company.website}/about": (
                "<html><body><h2>Active Founders</h2>"
                "<p>Our team is small and we all work across the product and customers.</p></body></html>"
            ),
        },
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0
    assert company.founder_discovery_status == "NOT_FOUND"


def test_customer_testimonial_byline_is_not_a_founder(db, monkeypatch):
    """'Jane Doe / Cofounder · OtherCo' is a customer quote, not this startup's founder."""
    company = _company(db)
    testimonial = HOME_HTML.replace(
        "</body>",
        "<blockquote>Acme changed how we work.</blockquote>"
        "<p>Jane Doe</p><p>Cofounder · OtherCo</p>"
        "<p>Jane runs operations at OtherCo, a customer of Acme since 2022.</p></body>",
    )
    _mock_http(monkeypatch, {company.website: testimonial})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0
    assert company.founder_discovery_status == "NOT_FOUND"


def test_engineer_is_not_stored_as_a_founder(db, monkeypatch):
    company = _company(db)
    _mock_http(
        monkeypatch,
        {
            company.website: HOME_HTML,
            f"{company.website}/team": (
                "<html><body><p>Jane Doe</p><p>Senior Software Engineer</p>"
                "<p>Jane works on the rendering pipeline and joined Acme in 2023.</p></body></html>"
            ),
        },
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0


def test_quote_on_homepage_is_not_a_founder(db, monkeypatch):
    """A customer testimonial with a title must not become a founder."""
    company = _company(db)
    _mock_http(
        monkeypatch,
        {
            company.website: HOME_HTML.replace(
                "</body>",
                "<blockquote>Vanessa Henao</blockquote>"
                "<p>Digital Strategy in Collections</p></body>",
            )
        },
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0
