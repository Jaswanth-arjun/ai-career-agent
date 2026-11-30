"""Founder recall, HTML decoding, classification and retention regressions.

All HTTP is mocked. The tests describe page *structures* (registry cards, a
team grid with encoded punctuation, an advisory section), not production
founder mappings: every stored name is produced by the extractor from the
fixture HTML.
"""
from __future__ import annotations

import uuid

from app.models import Founder, StartupCompany
from app.services import founders as founders_mod
from app.services.ai.provider import AIResult, HeuristicProvider

HOME_HTML = (
    "<html><body><h1>Acme</h1>"
    "<p>Acme builds supply software for industrial manufacturers across Europe and North America.</p>"
    "</body></html>"
)

REGISTRY_URL = "https://www.ycombinator.com/companies/acme-recall"


def _company(db, *, source_urls=None, name="Acme Recall"):
    slug = f"fr-{uuid.uuid4().hex[:8]}"
    website = f"https://{slug}.test"
    company = StartupCompany(
        slug=slug,
        name=f"{name} {slug}",
        website=website,
        domain=f"{slug}.test",
        source_urls=source_urls or [],
        discovery_source="test",
    )
    db.add(company)
    db.commit()
    return company


def _mock_http(monkeypatch, pages: dict[str, str], provider=None):
    normalized = {k.rstrip("/"): v for k, v in pages.items()}

    def fake(url: str, timeout=None, headers=None, with_status=False):  # noqa: ANN001
        key = url.rstrip("/")
        if key in normalized:
            if with_status:
                return normalized[key], key, 200
            return normalized[key], key
        raise RuntimeError(f"404 {url}")

    monkeypatch.setattr(founders_mod, "http_get_text", fake)
    monkeypatch.setattr(
        founders_mod, "get_provider", lambda: provider or HeuristicProvider()
    )


class _OmittingProvider(HeuristicProvider):
    """A model pass that returns nobody, simulating a recall miss."""

    def structured(self, system, user, fallback, temperature=0.2):  # noqa: ANN001, ARG002
        return AIResult(
            data={"people": [], "general_contact_email": "", "careers_url": ""},
            mode="llm",
            model="test-omitting",
        )


YC_HTML = """
<html><body>
<nav>Companies Startup Directory Founder Directory For Investors</nav>
<div>Active Founders</div>
<div class="card"><a href="/founders/101-alex-doe"><img alt="Alex Doe"/><span>Alex Doe</span></a>
  <div>Founder/CEO</div><p>Alex builds offshore platforms for Acme.</p></div>
<div class="card"><a href="/founders/102-blaire-ng"><img alt="Blaire Ng"/><span>Blaire Ng</span></a>
  <div>Founder</div><p>Blaire leads engineering at Acme.</p></div>
<div class="card"><a href="/founders/103-chen-wu"><img alt="Chen Wu"/><span>Chen Wu</span></a>
  <div>Founder</div><p>Chen leads operations at Acme.</p></div>
<div>Founded: 2022</div>
</body></html>
"""


def test_yc_registry_cards_are_parsed_deterministically():
    people = founders_mod._extract_yc_founders(YC_HTML)

    assert [p["name"] for p in people] == ["Alex Doe", "Blaire Ng", "Chen Wu"]
    assert all("founder" in p["designation"].lower() for p in people)
    assert all(p["_registry_profile_url"].startswith("https://www.ycombinator.com/founders/") for p in people)


def test_all_registry_founders_are_stored_when_the_model_returns_nobody(db, monkeypatch):
    company = _company(db, source_urls=[REGISTRY_URL])
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, REGISTRY_URL: YC_HTML},
        provider=_OmittingProvider(),
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert {f.name for f in rows} == {"Alex Doe", "Blaire Ng", "Chen Wu"}
    assert result["status"] == "PARTIALLY_VERIFIED"
    for row in rows:
        assert "ycombinator.com/companies/" in row.evidence_url
        assert row.public_profile_url.startswith("https://www.ycombinator.com/founders/")
        assert "registry" in row.extraction_method


def test_html_entities_and_quoted_nickname_are_decoded(db, monkeypatch):
    company = _company(db)
    page = (
        "<html><body><h2>Leadership</h2>"
        "<h3>Siping &#8220;Spin&#8221; Wang</h3><p>Founder &#38; Field CTO</p>"
        "<p>Siping co-founded Acme and leads field engineering for industrial manufacturers.</p>"
        "<h3>R. Craig Bealmear</h3><p>Chief Financial Officer</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/about": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = {f.name: f for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert "Siping Wang" in rows
    assert rows["Siping Wang"].designation == "Founder & Field CTO"
    assert rows["Siping Wang"].seniority_rank <= 2
    assert "R. Craig Bealmear" in rows
    assert rows["R. Craig Bealmear"].designation == "Chief Financial Officer"
    assert rows["R. Craig Bealmear"].seniority_rank == 3


def test_accented_and_all_caps_names_are_people():
    assert founders_mod.is_person_name("Andreï KLOCHKO") is True
    assert founders_mod.is_person_name("Rémi Bouteiller") is True
    assert founders_mod.is_person_name("John O'Donnell") is True
    assert founders_mod.is_person_name("R. Craig Bealmear") is True
    assert founders_mod.is_person_name("Thermal Energy Storage Expert") is False
    assert founders_mod.is_person_name("Chief Financial Officer") is False
    assert founders_mod.is_person_name("Active Founders") is False


def test_founder_executive_and_advisor_are_classified_separately(db, monkeypatch):
    company = _company(db)
    page = (
        "<html><body><h2>Leadership</h2>"
        "<p>Jane Doe</p><p>Founder and CEO</p>"
        "<p>John Smith</p><p>Chief Operating Officer</p>"
        "<p>Priya Raman</p><p>Chief Financial Officer</p>"
        "<h2>Advisory Board</h2>"
        "<p>Marco Vega</p><p>Advisor, Other Capital</p>"
        "<p>Acme builds supply software for industrial manufacturers across Europe.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/about": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = {f.name: f for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert set(rows) == {"Jane Doe", "John Smith", "Priya Raman"}
    assert rows["Jane Doe"].seniority_rank <= 2
    assert rows["John Smith"].seniority_rank == 3
    assert rows["Priya Raman"].seniority_rank == 3
    assert "Marco Vega" not in rows


def test_each_person_gets_only_their_own_public_email(db, monkeypatch):
    company = _company(db)
    page = (
        "<html><body><h2>Our team</h2>"
        "<div><h3>Jane Doe</h3><p>Co-founder and CEO</p>"
        '<a href="mailto:jane.doe@acme.test">jane.doe@acme.test</a></div>'
        "<div><h3>John Smith</h3><p>Co-founder and CTO</p>"
        '<a href="mailto:john.smith@acme.test">john.smith@acme.test</a></div>'
        "<p>Acme builds supply software for industrial manufacturers across Europe.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = {f.name: f for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert rows["Jane Doe"].public_email == "jane.doe@acme.test"
    assert rows["John Smith"].public_email == "john.smith@acme.test"
    assert rows["Jane Doe"].email_verification_status == "public_listed"


def test_newsroom_is_searched_when_the_homepage_has_no_leadership(db, monkeypatch):
    company = _company(db)
    home = (
        "<html><body><h1>Acme</h1>"
        "<p>Acme builds supply software for industrial manufacturers across Europe.</p>"
        '<a href="/news">News</a></body></html>'
    )
    news = (
        "<html><body><h1>Acme announces its team</h1>"
        "<p>Jane Doe</p><p>Co-founder and CEO</p>"
        "<p>Jane started Acme to build supply software for industrial manufacturers.</p>"
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {
            company.website: home,
            f"{company.website}/news": news,
        },
    )

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.name for f in rows] == ["Jane Doe"]
    assert rows[0].evidence_url.endswith("/news")
    assert result["diagnostics"]["supplementary_sources"] == [f"{company.website}/news"]


def test_previously_verified_founder_survives_a_model_recall_miss(db, monkeypatch):
    company = _company(db)
    team = (
        "<html><body><h2>Our team</h2>"
        "<p>Jane Doe</p><p>Co-founder and CEO</p>"
        "<p>Jane started Acme to build supply software for industrial manufacturers.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": team})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()
    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    verified_at = founder.last_verified_at

    monkeypatch.setattr(founders_mod, "get_provider", lambda: _OmittingProvider())
    # The person is still named on the page, but only in prose, so neither the
    # model nor the deterministic card parser re-extracts the role this pass.
    prose_only = (
        "<html><body><p>Acme was started in 2021 by Jane Doe, who previously led "
        "supply software teams for industrial manufacturers across Europe.</p></body></html>"
    )
    _mock_http(monkeypatch, {company.website: prose_only})
    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.id for f in rows] == [founder.id]
    assert rows[0].last_verified_at == verified_at
    assert result["created"] == 0


def test_accent_variants_are_one_person(db, monkeypatch):
    """Site 'Andreï KLOCHKO' + registry 'Andrei Klochko' must not be two rows."""
    company = _company(db, source_urls=[REGISTRY_URL])
    about = (
        "<html><body><h2>Leadership</h2>"
        "<p>Andreï KLOCHKO</p><p>CEO / CSO, Co-founder</p>"
        "<p>Andreï co-founded Acme and leads its industrial heat research.</p>"
        "</body></html>"
    )
    registry = (
        "<html><body><div>Founders</div>"
        '<div class="card"><a href="/founders/201-andrei-klochko">'
        "<span>Andrei Klochko</span></a><div>Founder/CEO</div></div>"
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/about": about, REGISTRY_URL: registry},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert len(rows) == 1
    assert rows[0].name == "Andreï KLOCHKO"
    assert rows[0].name_normalized == "andrei klochko"


def test_cofounder_after_an_advisor_bio_is_not_treated_as_an_advisor(db, monkeypatch):
    """A stray 'Advisor' bio line must not hide the next co-founder."""
    company = _company(db)
    page = (
        "<html><body><h2>Leadership</h2>"
        "<p>Nikita Ermoshkin</p><p>Co-founder & CEO</p>"
        "<h3>Ben Diachun</h3><p>Advisor</p>"
        "<h3>Brendan Quinn</h3><p>Co-founder</p>"
        "<p>Acme builds supply software for industrial manufacturers across Europe.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/about": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    names = {f.name for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert names == {"Nikita Ermoshkin", "Brendan Quinn"}


def test_generic_industry_words_do_not_match_another_company():
    """'Caitlin Morgan Insurance Services' is a customer of AI Insurance."""
    assert (
        founders_mod._mentions_startup(
            "Caitlin Morgan Insurance Services", "AI Insurance", "aiinsurance.io"
        )
        is False
    )
    assert (
        founders_mod._mentions_startup("AI Insurance", "AI Insurance", "aiinsurance.io")
        is True
    )
    assert founders_mod._mentions_startup("Cart.com", "Airbyte", "airbyte.com") is False


class _TruncatedTitleProvider(HeuristicProvider):
    """A model that returns an incomplete role title."""

    def structured(self, system, user, fallback, temperature=0.2):  # noqa: ANN001, ARG002
        return AIResult(
            data={
                "people": [
                    {
                        "name": "Philippe Rétornaz",
                        "designation": "Head of",
                        "public_email": "",
                        "profile_url": "",
                    }
                ],
                "general_contact_email": "",
                "careers_url": "",
            },
            mode="llm",
            model="test-truncated",
        )


def test_incomplete_title_is_repaired_from_the_page(db, monkeypatch):
    company = _company(db)
    page = (
        "<html><body><h2>Our team</h2>"
        "<h3>Philippe Rétornaz</h3><p>Head of software</p>"
        "<p>Acme builds supply software for industrial manufacturers across Europe.</p>"
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/team": page},
        provider=_TruncatedTitleProvider(),
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.designation == "Head of software"
    assert founder.seniority_rank == 4


def test_extraction_method_provenance_is_deduped():
    merged = founders_mod._merge_candidate(
        {"name": "Jane Doe", "designation": "Founder", "_method": "heuristic+registry"},
        {"name": "Jane Doe", "designation": "Founder", "_method": "heuristic"},
    )
    assert merged["_method"] == "heuristic+registry"
