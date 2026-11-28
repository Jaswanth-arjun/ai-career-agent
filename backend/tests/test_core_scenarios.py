"""End-to-end acceptance scenarios A–G from the core-feature brief."""
from __future__ import annotations

import pytest

from app.models import CandidateStartupMatch, EmailDraft, StartupSource
from app.services.discovery.base import DiscoveredCompany, upsert_startup
from app.services.emails import approve_email, generate_email
from app.services.gmail import send_draft
from app.services.matching import build_snapshot, recalculate_for_user, score_startup
from app.services.status import (
    ACTIVE_JOB_FOUND,
    NO_PUBLIC_OPENING_FOUND,
    refresh_hiring_status,
)
from tests import factories


def _user(db, email):
    return factories.get_user(db, email)


def _setup_candidate(db, email, skills):
    user = _user(db, email)
    factories.make_profile(db, user.id, skills=skills)
    db.commit()
    db.expire_all()
    return _user(db, email)


def test_scenario_a_active_job_and_job_application_email(db, user_session):
    user = _setup_candidate(db, user_session["email"], ["Java", "Python", "React"])
    company = factories.make_company(
        db, "Active Job Startup", technologies=["Java", "Spring Boot", "React", "PostgreSQL"]
    )
    job = factories.make_job(db, company, title="Software Developer Intern")
    founder = factories.make_founder(db, company, email="founder@activejob.test")
    factories.add_project(db, user.id, "RecruitFlow", ["Java", "Spring Boot", "React"])
    db.commit()
    db.expire_all()
    user = _user(db, user_session["email"])

    stats = recalculate_for_user(db, user)
    db.commit()
    assert stats["job_matches"] >= 1

    job_match = next(
        m
        for m in db.query(CandidateStartupMatch).filter(CandidateStartupMatch.user_id == user.id)
        if m.startup_id == company.id
    )
    assert job_match.score > 0

    draft = generate_email(db, user, company.id, founder_id=founder.id, job_id=job.id, mode="job_opening")
    db.commit()
    assert draft.mode == "job_opening"
    assert draft.recipient_email == "founder@activejob.test"
    assert job.job_title.lower() in draft.body.lower()
    assert "RecruitFlow" in draft.body
    assert draft.status == "pending_approval"

    approve_email(db, user, draft)
    db.commit()
    sent = send_draft(db, user, draft)
    db.commit()
    assert sent["simulated"] is True
    assert draft.status == "sent"


def test_scenario_b_no_vacancy_potential_fit_and_founder_email(db, user_session):
    user = _setup_candidate(db, user_session["email"], ["Python", "AI", "FastAPI", "React"])
    company = factories.make_company(
        db,
        "Quiet AI Startup",
        technologies=["Python", "FastAPI", "LLM", "RAG"],
        description="AI agents that automate support workflows for SaaS teams.",
    )
    founder = factories.make_founder(db, company, email="founder@quietai.test")
    factories.add_project(db, user.id, "ATLAS", ["Python", "FastAPI", "OpenAI API"], description="AI assistant")
    db.commit()
    refresh_hiring_status(db, company, checked=True)
    db.commit()
    db.expire_all()
    user = _user(db, user_session["email"])

    stats = recalculate_for_user(db, user)
    db.commit()
    match = next(
        m
        for m in db.query(CandidateStartupMatch).filter(CandidateStartupMatch.user_id == user.id)
        if m.startup_id == company.id
    )
    assert match.opportunity_type == "potential_fit"
    assert match.has_active_job is False
    assert match.score > 0
    assert match.explanation

    draft = generate_email(db, user, company.id, founder_id=founder.id, mode="founder_outreach")
    db.commit()
    body = draft.body.lower()
    assert "quiet ai startup" in body
    assert "atlas" in body
    assert "is hiring" not in body and "open role" not in body
    assert draft.status == "pending_approval"


def test_scenario_c_irrelevant_startup_low_score_no_auto_email(db, user_session):
    user = _setup_candidate(db, user_session["email"], ["Python", "React", "FastAPI", "SQL"])
    bakery = factories.make_company(
        db,
        "Artisan Bakery",
        technologies=["Baking", "Pastry", "Retail"],
        description="A neighbourhood bakery selling sourdough and pastries.",
    )
    bakery.industry = "food"
    db.commit()
    db.expire_all()
    user = _user(db, user_session["email"])
    snapshot = build_snapshot(user.profile)
    fit = score_startup(snapshot, bakery, [])
    assert fit["score"] < 40
    db.commit()

    auto_drafts = (
        db.query(EmailDraft)
        .filter(EmailDraft.user_id == user.id, EmailDraft.startup_id == bakery.id)
        .count()
    )
    assert auto_drafts == 0


def test_scenario_d_duplicate_startup_and_duplicate_outreach(db, user_session):
    first, created_first = upsert_startup(
        db,
        DiscoveredCompany(
            name="Duplicate Startup",
            website="https://duplicate.test",
            source="greenhouse",
            source_url="https://boards.greenhouse.io/duplicate",
            verified=True,
        ),
    )
    second, created_second = upsert_startup(
        db,
        DiscoveredCompany(
            name="Duplicate Startup Inc",
            website="https://www.duplicate.test/about",
            source="product_hunt",
            source_url="https://www.producthunt.com/products/duplicate",
        ),
    )
    db.commit()
    assert created_first is True
    assert created_second is False
    assert first.id == second.id
    source_urls = {s.url for s in db.query(StartupSource).filter(StartupSource.startup_id == first.id)}
    assert "https://boards.greenhouse.io/duplicate" in source_urls
    assert "https://www.producthunt.com/products/duplicate" in source_urls

    user = _setup_candidate(db, user_session["email"], ["Python", "React"])
    founder = factories.make_founder(db, first, email="founder@duplicate.test")
    factories.add_project(db, user.id, "Duplicate Project", ["Python", "React"])
    db.commit()
    db.expire_all()
    user = _user(db, user_session["email"])

    draft1 = generate_email(db, user, first.id, founder_id=founder.id, mode="founder_outreach")
    draft2 = generate_email(db, user, first.id, founder_id=founder.id, mode="founder_outreach")
    db.commit()
    assert draft1.id == draft2.id
    assert (
        db.query(EmailDraft)
        .filter(EmailDraft.user_id == user.id, EmailDraft.startup_id == first.id)
        .count()
        == 1
    )

    approve_email(db, user, draft1)
    db.commit()
    send_draft(db, user, draft1)
    db.commit()
    with pytest.raises(ValueError):
        generate_email(db, user, first.id, founder_id=founder.id, mode="founder_outreach")


def test_scenario_e_unavailable_founder_email_db(db, user_session):
    user = _setup_candidate(db, user_session["email"], ["Python"])
    company = factories.make_company(db, "No Email Startup", technologies=["Python"])
    founder = factories.make_founder(db, company, email="")
    factories.add_project(db, user.id, "No Email Project", ["Python"])
    db.commit()
    db.expire_all()
    user = _user(db, user_session["email"])

    draft = generate_email(db, user, company.id, founder_id=founder.id, mode="founder_outreach")
    db.commit()
    assert draft.recipient_email == ""
    assert draft.status == "draft"
    with pytest.raises(ValueError):
        approve_email(db, user, draft)


def test_scenario_f_scheduler_and_task_wiring(monkeypatch):
    from app.workers import tasks
    from app.workers.celery_app import celery_app

    schedule = celery_app.conf.beat_schedule
    assert "daily-startup-discovery" in schedule
    entry = schedule["daily-startup-discovery"]
    assert entry["task"] == "app.workers.tasks.daily_discovery_task"
    assert "0 8 * * *" in str(entry["schedule"])
    assert celery_app.conf.timezone == "Asia/Kolkata"

    class FakeRun:
        id = "run-test-1"
        status = "completed"
        stats = {"collection": {"companies_created": 0}}

    monkeypatch.setattr(tasks, "run_discovery", lambda db, triggered_by="scheduler", research_limit=20: FakeRun())
    result = tasks.daily_discovery_task.apply().get()
    assert result["run_id"] == "run-test-1"
    assert result["status"] == "completed"


def test_scenario_g_candidate_specific_matching_and_isolation(db, user_session, second_user):
    user_a = _setup_candidate(db, user_session["email"], ["Python", "React", "FastAPI", "PostgreSQL"])
    user_b = _setup_candidate(db, second_user["email"], ["Java", "Spring Boot", "Hibernate", "MySQL"])

    python_co = factories.make_company(db, "Python Product Co", technologies=["Python", "React", "FastAPI", "PostgreSQL"])
    java_co = factories.make_company(db, "Java Product Co", technologies=["Java", "Spring Boot", "Hibernate", "MySQL"])
    factories.add_project(db, user_a.id, "PyProject", ["Python", "React", "FastAPI"])
    factories.add_project(db, user_b.id, "JavaProject", ["Java", "Spring Boot", "MySQL"])
    db.commit()
    db.expire_all()
    user_a = _user(db, user_session["email"])
    user_b = _user(db, second_user["email"])

    recalculate_for_user(db, user_a)
    recalculate_for_user(db, user_b)
    db.commit()

    a_python = db.query(CandidateStartupMatch).filter_by(user_id=user_a.id, startup_id=python_co.id).one()
    a_java = db.query(CandidateStartupMatch).filter_by(user_id=user_a.id, startup_id=java_co.id).first()
    b_python = db.query(CandidateStartupMatch).filter_by(user_id=user_b.id, startup_id=python_co.id).first()
    b_java = db.query(CandidateStartupMatch).filter_by(user_id=user_b.id, startup_id=java_co.id).one()

    assert a_python.score > (b_python.score if b_python else 0)
    assert b_java.score > (a_java.score if a_java else 0)

    # Direct scoring proves the preference is candidate-specific even when a
    # low-scoring company is filtered out of the persisted recommendations.
    fit_a_python = score_startup(build_snapshot(user_a.profile), python_co, [])
    fit_a_java = score_startup(build_snapshot(user_a.profile), java_co, [])
    fit_b_python = score_startup(build_snapshot(user_b.profile), python_co, [])
    fit_b_java = score_startup(build_snapshot(user_b.profile), java_co, [])
    assert fit_a_python["score"] > fit_a_java["score"]
    assert fit_b_java["score"] > fit_b_python["score"]

    # Each match row belongs to exactly one user.
    assert a_python.user_id == user_a.id
    assert b_java.user_id == user_b.id
