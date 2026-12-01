"""Website resolution for companies discovered on job boards."""
from __future__ import annotations

import pytest

from app.services import research
from tests import factories


def _page(ok: bool, text: str = "", links: list[str] | None = None, url: str = "") -> dict:
    return {"ok": ok, "text": text, "links": links or [], "url": url, "domain": ""}


def test_job_board_listing_links_resolve_the_company_website(db, monkeypatch):
    company = factories.make_company(db, "Lemon.io", technologies=["Python"])
    company.website = ""
    company.source_urls = ["https://remotive.com/remote-jobs/data/senior-data-engineer-2091137"]
    db.commit()

    def fake_fetch(url: str):
        if "remotive.com" in url:
            return _page(
                True,
                "Hiring Senior Data Engineer at Lemon.io",
                [
                    "https://remotive.com/remote-companies/lemon-io-139125",
                    "https://lemon.io/vacancy/senior-data-engineer/",
                    "https://lemon.io/",
                ],
                url,
            )
        return _page(False)

    monkeypatch.setattr(research, "research_website", fake_fetch)

    resolved = research.resolve_company_website(company)
    assert resolved == "https://lemon.io"
    assert company.website == "https://lemon.io"
    assert company.domain == "lemon.io"


def test_domain_style_name_guesses_its_own_domain(db, monkeypatch):
    company = factories.make_company(db, "Raycast.com", technologies=["Python"])
    company.website = ""
    company.source_urls = []
    db.commit()

    calls: list[str] = []

    def fake_fetch(url: str):
        calls.append(url)
        if url == "https://raycast.com":
            return _page(
                True,
                "Raycast is a launcher for your Mac that keeps everything you need one shortcut away. "
                "Search, manage windows and automate your day without leaving the keyboard.",
                [],
                url,
            )
        return _page(False)

    monkeypatch.setattr(research, "research_website", fake_fetch)

    assert research.resolve_company_website(company) == "https://raycast.com"
    assert calls[0] == "https://raycast.com"


def test_category_suffix_name_resolves_to_its_own_tld(db, monkeypatch):
    """"Cortea AI" lives at cortea.ai, not at corteaai.com."""
    company = factories.make_company(db, "Cortea AI", technologies=["Python"])
    company.website = ""
    company.source_urls = [
        "https://www.arbeitnow.com/jobs/companies/cortea-ai/senior-staff-platform-engineer-berlin-329053"
    ]
    db.commit()

    assert research._guess_candidate_urls(company)[0] == "https://cortea.ai"

    def fake_fetch(url: str):
        if url in {"https://cortea.ai", "https://www.cortea.ai"}:
            return _page(
                True,
                "AI audit agents for professional audit firms. Cortea AI runs the full audit "
                "workflow, from evidence collection to reporting, so audit teams can spend "
                "their time on judgement instead of chasing documents.",
                [],
                "https://cortea.ai/",
            )
        return _page(False)

    monkeypatch.setattr(research, "research_website", fake_fetch)
    assert research._guess_company_website(company) == "https://cortea.ai"


def test_parked_page_never_confirms_a_guess(db, monkeypatch):
    company = factories.make_company(db, "Cortea AI", technologies=["Python"])
    company.website = ""
    company.source_urls = []
    db.commit()

    monkeypatch.setattr(research, "research_website", lambda url: _page(True, "Cortea", [], url))
    assert research._guess_company_website(company) == ""


def test_guess_is_rejected_when_the_page_never_names_the_company(db, monkeypatch):
    company = factories.make_company(db, "Zephyr Analytics", technologies=["Python"])
    company.website = ""
    company.source_urls = []
    db.commit()

    monkeypatch.setattr(
        research, "research_website", lambda url: _page(True, "some unrelated parked domain", [], url)
    )

    assert research.resolve_company_website(company) == ""
    assert company.website == ""


def test_existing_real_website_is_left_alone(db, monkeypatch):
    company = factories.make_company(db, "Acme Robotics", technologies=["Python"])
    company.website = "https://acme-robotics.example"
    db.commit()

    def fail_fetch(url: str):  # pragma: no cover - must not be called
        pytest.fail(f"unexpected fetch of {url}")

    monkeypatch.setattr(research, "research_website", fail_fetch)
    assert research.resolve_company_website(company) == "https://acme-robotics.example"


def test_short_company_name_is_never_guessed(db, monkeypatch):
    """Two-character names match too much text to justify a guessed domain."""
    company = factories.make_company(db, "25H", technologies=["Python"])
    company.website = ""
    company.source_urls = []
    db.commit()

    def fake_fetch(url: str):
        return _page(True, "support available 25h a day", [], url)

    monkeypatch.setattr(research, "research_website", fake_fetch)
    assert research.resolve_company_website(company) == ""
