"""Phase 2: fresher relevance, evidence tiers, contact channels and production guards."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.models import CandidateJobMatch, EmailDraft
from app.services.discovery.base import DiscoveredCompany, upsert_startup
from app.services.emails import approve_email, generate_email
from app.services.founders import discover_founders
from app.services.gmail import save_gmail_draft, send_draft
from app.services.job_relevance import analyze_job
from app.services.matching import build_snapshot, recalculate_for_user, score_job, score_startup
from app.services.status import (
    NO_PUBLIC_OPENING_FOUND,
    PUBLIC_HIRING_SIGNAL_FOUND,
    VERIFICATION_INCOMPLETE,
    record_opening_check,
    refresh_hiring_status,
)
from app.services.ai.provider import AIResult
from app.services import founders as founder_service
from tests import factories


def _snapshot(db, email):
    from app.core.security import hash_password
    from app.models import User

    user = User(email=email, password_hash=hash_password("Str0ngPassw0rd!"), full_name="Phase Two Candidate")
    db.add(user)
    db.flush()
    factories.make_profile(db, user.id, skills=["Java", "Python", "JavaScript", "React", "Spring Boot", "REST API", "SQL"])
    db.commit()
    db.expire_all()
    user = db.query(User).filter(User.email == email).one()
    return user, build_snapshot(user.profile)


def test_job_relevance_accepts_fresher_roles_and_rejects_senior_sales_and_3y(db):
    user = _snapshot(db, "relevance@example.com")[0]
    snapshot = build_snapshot(user.profile)
    company = factories.make_company(db, "Relevance Co", technologies=["Java", "Python", "React", "Spring Boot"])

    intern = factories.make_job(db, company, title="Software Developer Intern", required=["Java", "React"])
    senior = factories.make_job(db, company, title="Senior Software Engineer", required=["Java", "React"])
    sales = factories.make_job(db, company, title="Account Executive, AI Sales", required=["Sales"])
    three_years = factories.make_job(db, company, title="Backend Developer", required=["Java", "Spring Boot"])
    three_years.experience_required = "3+ years"
    associate = factories.make_job(db, company, title="Associate Software Engineer", required=["Java", "REST API"])
    db.commit()

    assert score_job(snapshot, intern)["recommendation_status"] == "recommended"
    assert score_job(snapshot, intern)["is_fresher_friendly"] is True
    assert score_job(snapshot, senior)["recommendation_status"] == "rejected"
    assert "senior" in " ".join(score_job(snapshot, senior)["rejection_reasons"]).lower()
    assert score_job(snapshot, sales)["recommendation_status"] == "rejected"
    assert score_job(snapshot, sales)["is_technical"] is False
    rejected_3y = score_job(snapshot, three_years)
    assert rejected_3y["recommendation_status"] == "rejected"
    assert rejected_3y["required_experience_years"] == 3.0
    assert score_job(snapshot, associate)["recommendation_status"] in {"recommended", "caution"}


def test_job_reasons_are_persisted_and_visible(db):
    user, snapshot = _snapshot(db, "reasons@example.com")
    company = factories.make_company(db, "Persist Co", technologies=["Java", "React", "Spring Boot"])
    good = factories.make_job(db, company, title="Java Developer Intern", required=["Java", "Spring Boot"])
    bad = factories.make_job(db, company, title="Principal Engineer", required=["Java"])
    factories.add_project(db, user.id, "Java Project", ["Java", "Spring Boot", "React"])
    db.commit()
    db.expire_all()
    user = factories.get_user(db, "reasons@example.com")

    recalculate_for_user(db, user)
    db.commit()
    good_match = db.query(CandidateJobMatch).filter_by(user_id=user.id, job_id=good.id).one()
    bad_match = db.query(CandidateJobMatch).filter_by(user_id=user.id, job_id=bad.id).one()
    assert good_match.recommendation_status == "recommended"
    assert good_match.recommendation_reasons
    assert bad_match.recommendation_status == "rejected"
    assert bad_match.rejection_reasons
    assert bad_match.score <= 20


def test_hidden_opportunity_quality_requires_real_evidence(db):
    user, snapshot = _snapshot(db, "quality@example.com")
    relevant = factories.make_company(
        db,
        "Evidence AI",
        technologies=["Python", "FastAPI", "React", "PostgreSQL"],
        description="AI agents that automate support workflows for SaaS teams using Python and React.",
    )
    bakery = factories.make_company(
        db,
        "Quality Bakery",
        technologies=["Baking", "Pastry"],
        description="A bakery selling sourdough and pastries to local customers.",
    )
    ai_only = factories.make_company(
        db,
        "AI Keyword Co",
        technologies=["AI"],
        description="AI.",
    )
    factories.add_project(db, user.id, "ATLAS", ["Python", "FastAPI", "PostgreSQL"])
    db.commit()
    db.expire_all()
    from app.models import User
    user = db.query(User).filter(User.email == "quality@example.com").one()
    snapshot = build_snapshot(user.profile)

    fit_relevant = score_startup(snapshot, relevant, [])
    fit_bakery = score_startup(snapshot, bakery, [])
    fit_ai_only = score_startup(snapshot, ai_only, [])
    assert fit_relevant["quality_tier"] in {"moderate", "strong", "excellent"}
    assert fit_relevant["quality_reasons"]
    assert fit_bakery["quality_tier"] in {"weak", "not_relevant"}
    assert fit_ai_only["quality_tier"] == "not_relevant"


def test_opening_status_requires_successful_checks(db):
    company, _ = upsert_startup(db, DiscoveredCompany(name="Check Co", website="https://check.test"))
    db.commit()
    assert refresh_hiring_status(db, company, checked=True, unparsed_careers=True) == VERIFICATION_INCOMPLETE
    record_opening_check(company, "careers_page", "https://check.test/careers", "unparsed", "No ATS")
    assert refresh_hiring_status(db, company, checked=True) == VERIFICATION_INCOMPLETE
    record_opening_check(company, "careers_page", "https://check.test/careers", "no_openings", "Checked, no roles")
    assert refresh_hiring_status(db, company, checked=True) == NO_PUBLIC_OPENING_FOUND


ABOUT_HTML = """
<html><body>
<h1>About Contact Co</h1>
<p>Jane Doe, Co-Founder &amp; CEO</p>
<p>John Smith, CTO</p>
<a href="mailto:jane.doe@contact.test">jane.doe@contact.test</a>
</body></html>
"""
CONTACT_HTML = """
<html><body><h1>Contact us</h1>
<p>Talk to the Contact Co team about workflow automation, security reviews, partnerships and support. We usually reply within two business days.</p>
<form action="/contact" method="post"><input type="email" name="email"/><textarea name="message"></textarea></form>
</body></html>
"""


class ContactProvider:
    def structured(self, system, user, fallback, temperature=0.2):
        return AIResult(
            data={
                "people": [
                    {"name": "Jane Doe", "designation": "Co-Founder & CEO", "public_email": "jane.doe@contact.test", "profile_url": ""},
                    {"name": "John Smith", "designation": "CTO", "public_email": "", "profile_url": ""},
                ],
                "general_contact_email": "",
                "careers_url": "",
            },
            mode="llm",
            model="test",
        )


def test_founder_contact_statuses_and_fallback_draft(db, monkeypatch):
    company, _ = upsert_startup(db, DiscoveredCompany(name="Contact Co", website="https://contact.test"))
    db.commit()

    def fake_text(url, timeout=None, headers=None, with_status=False):
        if url.rstrip("/").endswith("/contact"):
            value, final = CONTACT_HTML, "https://contact.test/contact"
        elif url.rstrip("/").endswith("/about"):
            value, final = ABOUT_HTML, "https://contact.test/about"
        else:
            value, final = (
                "<html><body>Contact Co builds workflow tools. <a href='/about'>About</a> <a href='/contact'>Contact</a></body></html>",
                "https://contact.test",
            )
        return (value, final, 200) if with_status else (value, final)

    monkeypatch.setattr(founder_service, "http_get_text", fake_text)
    monkeypatch.setattr(founder_service, "get_provider", lambda: ContactProvider())
    discover_founders(db, company, force=True)
    db.commit()

    jane = next(f for f in company.founders if f.name == "Jane Doe")
    john = next(f for f in company.founders if f.name == "John Smith")
    assert jane.contact_status == "VERIFIED_PUBLIC_EMAIL"
    assert jane.public_email == "jane.doe@contact.test"
    assert john.contact_status == "CONTACT_FORM_AVAILABLE"
    assert john.contact_form_url or john.contact_page_url

    # Create a dedicated candidate for the draft.
    from app.core.security import hash_password
    from app.models import User
    user = User(email="contact@example.com", password_hash=hash_password("Str0ngPassw0rd!"), full_name="Contact Candidate")
    db.add(user)
    db.flush()
    factories.make_profile(db, user.id, skills=["Python", "React"])
    db.commit()
    draft = generate_email(db, user, company.id, founder_id=john.id, mode="founder_outreach")
    db.commit()
    assert draft.recipient_email == ""
    assert draft.delivery_channel == "contact_form"
    assert draft.contact_form_url or draft.contact_page_url
    with pytest.raises(ValueError):
        approve_email(db, user, draft)


def test_gmail_draft_simulation_and_approval_gate(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python", "React"])
    company = factories.make_company(db, "Draft Co", technologies=["Python", "React"])
    founder = factories.make_founder(db, company, email="founder@draft.test")
    factories.add_project(db, user.id, "Draft Project", ["Python", "React"])
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, founder_id=founder.id, mode="founder_outreach")
    db.commit()
    result = save_gmail_draft(db, user, draft)
    db.commit()
    assert result["simulated"] is True
    assert draft.gmail_draft_id.startswith("simulated-draft:")
    assert draft.status != "sent"

    from app.services.gmail import GmailError

    with pytest.raises(GmailError):
        send_draft(db, user, draft)
    approve_email(db, user, draft)
    db.commit()
    sent = send_draft(db, user, draft)
    db.commit()
    assert sent["simulated"] is True


def test_production_guard_rejects_sqlite_and_non_redis():
    bad = Settings(
        _env_file=None,
        environment="production",
        database_url="sqlite:///./data/x.db",
        redis_url="",
        celery_broker_url="",
        secret_key="short",
        cookie_secure=False,
        debug=True,
    )
    issues = bad.production_issues()
    assert any("PostgreSQL" in issue for issue in issues)
    assert any("Redis" in issue for issue in issues)
    assert any("SECRET_KEY" in issue for issue in issues)
    assert any("COOKIE_SECURE" in issue for issue in issues)
    with pytest.raises(RuntimeError):
        bad.enforce_production_requirements()

    good = Settings(
        _env_file=None,
        environment="production",
        database_url="postgresql+psycopg://career:career@db:5432/career_agent",
        redis_url="redis://redis:6379/0",
        secret_key="x" * 48,
        cookie_secure=True,
        debug=False,
    )
    assert good.production_issues() == []
