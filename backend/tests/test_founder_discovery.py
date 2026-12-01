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


def test_page_that_never_mentions_the_company_yields_no_founders(db, monkeypatch):
    """A mis-resolved website must not donate its own team to this company."""
    company = _company(db)
    other_company_page = (
        "<html><body><h2>Our team</h2><p>Jane Doe</p><p>Co-founder and CEO</p>"
        "<p>We build recruiting software used by thousands of hiring teams "
        "across the world.</p></body></html>"
    )
    _mock_http(monkeypatch, {company.website: other_company_page})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0
    assert company.founder_discovery_status == "NOT_FOUND"
    assert db.query(Founder).filter(Founder.startup_id == company.id).count() == 0


def test_two_people_on_one_line_are_not_merged(db, monkeypatch):
    """'Founder and Jane Doe, CTO' must not become one person's job title."""
    company = _company(db)
    page = (
        "<html><body><p>Jane Doe</p><p>Founder and John Smith, CTO</p>"
        "<p>Jane and John build supply software for industrial manufacturers across "
        "Europe and North America.</p></body></html>"
    )
    _mock_http(monkeypatch, {company.website: page})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    for row in db.query(Founder).filter(Founder.startup_id == company.id).all():
        assert "John Smith" not in (row.designation or "")
    assert result["status"] in {"NOT_FOUND", "UNVERIFIED"}


def test_trailing_handle_is_stripped_from_designation(db, monkeypatch):
    company = _company(db)
    page = (
        "<html><body><p>Jane Doe</p><p>Co-founder jane406</p>"
        f"<p>Jane started {company.name} and leads engineering across Europe and North "
        "America for industrial manufacturers.</p></body></html>"
    )
    _mock_http(monkeypatch, {company.website: page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.designation.lower() == "co-founder"


def test_api_payload_contains_every_required_evidence_field(db, monkeypatch):
    """The API contract must expose identity, source and grade for each founder."""
    from app.services.serializers import founder_out

    company = _company(db)
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    payload = founder_out(founder)

    for key in (
        "name",
        "designation",
        "company_id",
        "company_name",
        "official_website",
        "public_profile_url",
        "source_url",
        "evidence_excerpt",
        "verification_status",
        "discovered_at",
        "last_verified_at",
        "startup_name",
        "discovery_source",
    ):
        assert key in payload, key
    assert payload["company_id"] == company.id
    assert payload["source_url"].endswith("/team")
    assert payload["verification_status"] == "VERIFIED"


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


def test_registry_navigation_does_not_hide_founders(db, monkeypatch):
    """YC's 'For Investors' nav link must not make the founder list look like a backer section."""
    company = _company(db, source_urls=[REGISTRY_URL])
    yc_with_nav = (
        "<html><body>"
        "<nav>Companies Startup Directory Founder Directory For Investors Verify Founders "
        "Hacker News</nav>"
        "<h3>Active Founders</h3>"
        "<p>Jane Doe</p><p>Founder/CEO</p>"
        "<p>Jane Doe is the founder and CEO of Acme Test, a company building supply software "
        "for industrial manufacturers across Europe.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, REGISTRY_URL: yc_with_nav})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.name for f in rows] == ["Jane Doe"]
    assert result["status"] == "PARTIALLY_VERIFIED"


def test_advisory_board_members_are_not_founders(db, monkeypatch):
    """People under an 'Advisory Board' heading must not be stored as founders."""
    company = _company(db)
    page = (
        "<html><body><h2>Leadership</h2>"
        "<p>Jane Doe</p><p>CEO, Co-founder</p>"
        "<p>Jane co-founded Acme to build supply software for industrial manufacturers.</p>"
        "<h2>Advisory Board</h2>"
        "<p>John Smith</p><p>CEO, Other Industries</p>"
        "<p>John advises Acme on manufacturing partnerships.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/about": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    names = {f.name for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert names == {"Jane Doe"}


def test_role_phrase_is_never_stored_as_a_person(db, monkeypatch):
    """'Thermal Energy Storage Expert' is an advisor bio line, not a human name."""
    company = _company(db)
    page = (
        "<html><body><h2>Advisory Board</h2>"
        "<p>John O'Donnell</p><p>Founder, Rondo</p>"
        "<p>Thermal Energy Storage Expert, startup founder</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/about": page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    names = {f.name for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert "Thermal Energy Storage Expert" not in names
    assert names == set()


def test_single_token_product_title_is_not_a_person(db, monkeypatch):
    """'GTM Co-Founder' is a product title; stripping ' Co' must not create 'GTM'."""
    company = _company(db)
    page = (
        "<html><body><h1>GTM Co-Founder: open-source GTM skills for dev tools</h1>"
        "<p>The GTM Co-Founder helps developer-tool startups find their first customers.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert rows == [], [(f.name, f.designation) for f in rows]


class _OmittingProvider(HeuristicProvider):
    """An extractor that returns nobody, simulating a recall miss."""

    def structured(self, system, user, fallback, temperature=0.2):  # noqa: ANN001, ARG002
        from app.services.ai.provider import AIResult

        return AIResult(
            data={"people": [], "general_contact_email": "", "careers_url": ""},
            mode="llm",
            model="test-omitting",
        )


def test_existing_founder_is_kept_when_page_still_names_them(db, monkeypatch):
    """A recall miss must not delete a person the page still evidences."""
    company = _company(db)
    pages = {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML}
    _mock_http(monkeypatch, pages)
    founders_mod.discover_founders(db, company, force=True)
    db.commit()
    founder_id = db.query(Founder).filter(Founder.startup_id == company.id).one().id

    monkeypatch.setattr(founders_mod, "get_provider", lambda: _OmittingProvider())
    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.id for f in rows] == [founder_id]
    assert result["created"] == 0


def test_existing_founder_is_kept_when_evidence_disappears(db, monkeypatch):
    """A later pass that cannot re-fetch the team page must not delete a verified founder.

    One missing fetch/extraction is a recall miss, not evidence that the person
    stopped being a founder. Only contradicting evidence may remove the row.
    """
    company = _company(db)
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()
    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    first_verified_at = founder.last_verified_at

    # The team page is gone and the homepage no longer mentions Jane Doe.
    _mock_http(monkeypatch, {company.website: HOME_HTML})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.name for f in rows] == ["Jane Doe"]
    assert rows[0].last_verified_at == first_verified_at
    assert "Retained across a discovery miss" in rows[0].research_notes
    assert company.founder_discovery_status == "VERIFIED"


def test_verified_founder_is_kept_when_no_page_can_be_fetched(db, monkeypatch):
    """A total fetch failure must not erase prior verified founders."""
    company = _company(db)
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()
    founder_id = db.query(Founder).filter(Founder.startup_id == company.id).one().id

    def all_fail(url, timeout=None, headers=None, with_status=False):  # noqa: ANN001, ARG001
        raise RuntimeError("503 upstream unavailable")

    monkeypatch.setattr(founders_mod, "http_get_text", all_fail)
    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    rows = db.query(Founder).filter(Founder.startup_id == company.id).all()
    assert [f.id for f in rows] == [founder_id]
    assert result["status"] == "VERIFIED"
    assert "retained" in (company.verification_notes or "").lower()


def test_contradicted_testimonial_row_is_still_pruned(db, monkeypatch):
    """Retention is not a licence to keep a person the page positively contradicts."""
    company = _company(db)
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": TEAM_HTML})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()
    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()

    # Same person now appears only as a customer of another company.
    page = HOME_HTML.replace(
        "</body>",
        "<blockquote>Acme changed how we work.</blockquote>"
        "<p>Jane Doe</p><p>Cofounder · OtherCo</p></body>",
    )
    _mock_http(monkeypatch, {company.website: page})
    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert db.query(Founder).filter(Founder.startup_id == company.id).count() == 0


def test_testimonial_byline_with_at_is_not_a_founder(db, monkeypatch):
    """'CTO at Agridigital' names another company, so it is a customer testimonial."""
    company = _company(db)
    press = (
        "<html><body><h1>Customer stories</h1>"
        "<p>Acme made it possible to release and fund our microservices independently.</p>"
        "<p>Jins Kadwood</p><p>CTO at Agridigital</p>"
        "<p>Jins leads engineering at Agridigital and has used Acme since 2024.</p>"
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/press": press})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0


def test_attribution_company_parse():
    from app.services.founders import _attribution_company

    assert _attribution_company("CTO at Agridigital") == "Agridigital"
    assert _attribution_company("Co-founder, PF Invest") == "PF Invest"
    assert _attribution_company("Cofounder · Upflex") == "Upflex"
    assert _attribution_company("CEO, Co-founder") == ""
    assert _attribution_company("Founder & Product; CTO") == ""


def test_role_mailbox_is_not_a_personal_email():
    from app.services.text import is_likely_personal_email

    assert is_likely_personal_email("founders@munito.ai") is False
    assert is_likely_personal_email("press@acme.com") is False
    assert is_likely_personal_email("jane.doe@acme.com") is True


def test_role_mailbox_beside_name_is_not_a_verified_personal_email(db, monkeypatch):
    company = _company(db)
    team = TEAM_HTML.replace(
        "</body>", '<p><a href="mailto:founders@acme.test">founders@acme.test</a></p></body>'
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, f"{company.website}/team": team})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.public_email == ""
    assert founder.email_verification_status != "public_listed"
    assert founder.contact_status == "UNVERIFIED_EMAIL"
    assert founder.unverified_email == "founders@acme.test"


def test_testimonial_role_of_other_company_is_not_a_founder(db, monkeypatch):
    """'CEO of PCH Mutual RRG' is a customer quote, not this startup's founder."""
    company = _company(db)
    page = HOME_HTML.replace(
        "</body>",
        "<blockquote>My first impression was that it is beautiful.</blockquote>"
        "<p>Julie Bordo</p><p>CEO of PCH Mutual RRG</p>"
        "<p>I have only glowing things to say about Acme and its team.</p></body>",
    )
    _mock_http(monkeypatch, {company.website: page})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0


class _BylineClaimingProvider(HeuristicProvider):
    """A model that wrongly claims the testimonial byline belongs to this company."""

    def structured(self, system, user, fallback, temperature=0.2):  # noqa: ANN001, ARG002
        from app.services.ai.provider import AIResult

        return AIResult(
            data={
                "people": [
                    {
                        "name": "Julie Bordo",
                        "designation": "CEO of PCH Mutual RRG",
                        "byline_company": "Acme Test",
                        "public_email": "",
                        "profile_url": "",
                    }
                ],
                "general_contact_email": "",
                "careers_url": "",
            },
            mode="llm",
            model="test-byline",
        )


def test_model_supplied_byline_cannot_override_the_designation(db, monkeypatch):
    company = _company(db)
    page = HOME_HTML.replace(
        "</body>",
        "<blockquote>My first impression was that it is beautiful.</blockquote>"
        "<p>Julie Bordo</p><p>CEO of PCH Mutual RRG</p>"
        "<p>I have only glowing things to say about Acme and its team.</p></body>",
    )
    _mock_http(monkeypatch, {company.website: page})
    monkeypatch.setattr(founders_mod, "get_provider", lambda: _BylineClaimingProvider())

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert result["founders"] == 0


def test_stored_testimonial_row_is_pruned_on_reverification(db, monkeypatch):
    """A previously stored customer quote must not survive re-verification."""
    company = _company(db)
    db.add(
        Founder(
            startup_id=company.id,
            name="Julie Bordo",
            name_normalized="julie bordo",
            company=company.name,
            designation="CEO of PCH Mutual RRG",
            verification_status="VERIFIED",
            evidence_url=company.website,
            research_notes=f"Evidence: {company.website} (company site).",
        )
    )
    db.commit()

    page = HOME_HTML.replace(
        "</body>", "<p>Julie Bordo</p><p>CEO of PCH Mutual RRG</p></body>"
    )
    _mock_http(monkeypatch, {company.website: page})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert db.query(Founder).filter(Founder.startup_id == company.id).count() == 0


def test_founder_email_published_on_the_registry_page_is_attributed(db, monkeypatch):
    """YC publishes some founders' addresses in the company description.

    The team card itself has no mailbox, so the address must be picked up from
    the registry page — and only because that page also names the founder.
    """
    company = _company(db, source_urls=[REGISTRY_URL])
    yc_with_email = (
        "<html><body><h3>Active Founders</h3>"
        '<a href="/founders/123-jane-doe"><span>Jane Doe</span></a>'
        "<p>Founder/CEO</p>"
        "<p>Jane Doe is the founder and CEO of Acme Test, a company building supply "
        "software for industrial manufacturers across Europe.</p>"
        "<h3>Our Team</h3>"
        f'<p>Reach Jane at <a href="mailto:jane@{company.domain}">jane@{company.domain}</a></p>'
        "</body></html>"
    )
    _mock_http(monkeypatch, {company.website: HOME_HTML, REGISTRY_URL: yc_with_email})

    result = founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.name == "Jane Doe"
    assert founder.public_email == f"jane@{company.domain}"
    assert founder.email_verification_status == "public_listed"
    assert founder.contact_status == "VERIFIED_PUBLIC_EMAIL"
    assert founder.email_source.endswith(REGISTRY_URL)
    assert result["status"] == "PARTIALLY_VERIFIED"


def test_company_published_email_is_found_on_the_contact_page(db, monkeypatch):
    """A shared company mailbox is stored on the company, not on a founder."""
    company = _company(db)
    contact = (
        "<html><body><h1>Contact Acme</h1>"
        "<p>Reach the team any time; we answer within two business days.</p>"
        f'<a href="mailto:hello@{company.domain}">hello@{company.domain}</a>'
        f'<a href="mailto:noreply@{company.domain}">noreply@{company.domain}</a>'
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/contact": contact},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert company.public_email == f"hello@{company.domain}"
    assert company.email_source == f"{company.website}/contact"
    assert db.query(Founder).filter(Founder.startup_id == company.id).count() == 0


def test_placeholder_addresses_are_not_stored_as_the_company_email(db, monkeypatch):
    company = _company(db)
    contact = (
        "<html><body><h1>Contact Acme</h1>"
        "<p>Acme support page.</p>"
        '<a href="mailto:your@email.com">your@email.com</a>'
        '<a href="mailto:u003eabc@sentry.io">u003eabc@sentry.io</a>'
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/contact": contact},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert company.public_email == ""


def test_imprint_page_publishes_the_managing_directors_email(db, monkeypatch):
    """EU legal pages (Impressum) are crawled and their contact block is parsed."""
    company = _company(db)
    imprint = (
        "<html><body><h1>Impressum</h1><p>Acme builds widgets for industrial manufacturers.</p>"
        "<h2>Vertreten durch</h2>"
        "<p>Max Mustermann</p><p>Geschäftsführer</p>"
        f'<a href="mailto:max.mustermann@{company.domain}">max.mustermann@{company.domain}</a>'
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/impressum": imprint},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    founder = db.query(Founder).filter(Founder.startup_id == company.id).one()
    assert founder.name == "Max Mustermann"
    assert founder.evidence_url == f"{company.website}/impressum"
    assert founder.public_email == f"max.mustermann@{company.domain}"
    assert founder.email_verification_status == "public_listed"
    assert founder.contact_status == "VERIFIED_PUBLIC_EMAIL"


def test_directors_listed_on_one_imprint_line_are_all_extracted(db, monkeypatch):
    """"Vertreten durch die Geschäftsführer: A, B, C" yields three founders."""
    company = _company(db)
    imprint = (
        "<html><body><h1>Impressum</h1><p>Acme builds widgets for industrial manufacturers.</p>"
        "<p>Vertreten durch die Geschäftsführer: Jakob Bodenmüller, Yukio Iwamoto, Bastian Pieper</p>"
        "<p>Firmensitz: München</p>"
        f'<a href="mailto:help@{company.domain}">help@{company.domain}</a>'
        "</body></html>"
    )
    _mock_http(
        monkeypatch,
        {company.website: HOME_HTML, f"{company.website}/impressum": imprint},
    )

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    names = {f.name for f in db.query(Founder).filter(Founder.startup_id == company.id).all()}
    assert names == {"Jakob Bodenmüller", "Yukio Iwamoto", "Bastian Pieper"}
    assert company.public_email == f"help@{company.domain}"


def test_company_email_is_read_from_json_ld_structured_data(db):
    """Some sites publish their only address inside a schema.org JSON-LD block."""
    html = (
        "<html><body><h1>Acme</h1><p>Acme builds developer tools for data teams.</p>"
        '<script type="application/ld+json">{"@type":"Organization","name":"Acme",'
        '"email":"support@acme.test"}</script></body></html>'
    )
    assert "support@acme.test" in founders_mod._emails_from_html(html)


def test_general_mailbox_must_belong_to_the_company_domain(db, monkeypatch):
    """A hello@ address for a different brand must not win over the company's own."""
    company = _company(db)
    homepage = HOME_HTML.replace(
        "</body>",
        "<p>hello@some-other-brand.test</p>"
        f"<p>support@{company.domain}</p></body>",
    )
    _mock_http(monkeypatch, {company.website: homepage})

    founders_mod.discover_founders(db, company, force=True)
    db.commit()

    assert company.public_email == f"support@{company.domain}"
