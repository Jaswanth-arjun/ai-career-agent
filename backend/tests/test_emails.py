"""Email generation, validation, approval, suppression and simulated sending."""
from __future__ import annotations

import pytest

from app.models import CandidateStartupMatch, EmailDraft, SuppressionEntry
from app.services.emails import (
    BANNED_PHRASES,
    approve_email,
    count_sent_today,
    generate_email,
    is_suppressed,
    validate_email,
)
from app.services.gmail import send_draft
from tests import factories


def _company_with_founder(db, name, email="founder@example.test", with_job=True):
    company = factories.make_company(db, name, technologies=["Python", "FastAPI", "React"])
    founder = factories.make_founder(db, company, email=email)
    job = factories.make_job(db, company, title="Software Engineer Intern") if with_job else None
    db.flush()
    return company, founder, job


def test_validate_email_strips_generic_phrases_and_placeholders(db):
    company = factories.make_company(db, "ClearPath", technologies=["Python"])
    db.commit()
    subject, body, issues = validate_email(
        "Hello [Company]",
        "I hope this email finds you well. [Company] builds things. Please find attached my resume.",
        company,
        None,
        [],
    )
    assert "[Company]" not in subject and "[Company]" not in body
    for phrase in BANNED_PHRASES:
        assert phrase not in body.lower()
    assert "ClearPath" in body
    assert issues


def test_email_cites_the_project_that_matches_the_company(db, user_session):
    """A high-quality unrelated project must not beat the stack-matching one."""
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Java", "Spring Boot", "React", "Python"])
    company = factories.make_company(
        db,
        "Java Payments Co",
        technologies=["Java", "Spring Boot", "PostgreSQL"],
        description="Payments backend built in Java and Spring Boot for merchants.",
    )
    founder = factories.make_founder(db, company, email="founder@javapayments.test")
    factories.add_project(
        db, user.id, "ATLAS", ["Python", "FastAPI", "OpenAI API"], description="AI assistant", quality=100
    )
    factories.add_project(
        db, user.id, "RecruitFlow", ["Java", "Spring Boot", "PostgreSQL"], description="Recruiting backend", quality=52
    )
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, founder_id=founder.id, mode="founder_outreach")
    db.commit()
    assert "RecruitFlow" in draft.body
    assert "ATLAS" not in draft.body
    assert draft.repository_links[0]["name"] == "RecruitFlow"


def test_job_draft_picks_the_project_for_the_posting_requirements(db, user_session):
    """For a job opening the posting's stack decides, not the company's general stack."""
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Java", "Spring Boot", "Python"])
    company = factories.make_company(db, "Mixed Stack Co", technologies=["Python"])
    job = factories.make_job(db, company, title="Java Backend Intern", required=["Java", "Spring Boot"])
    founder = factories.make_founder(db, company, email="founder@mixedstack.test")
    factories.add_project(
        db, user.id, "ATLAS", ["Python", "FastAPI", "OpenAI API"], description="AI assistant", quality=100
    )
    factories.add_project(
        db, user.id, "SpringLedger", ["Java", "Spring Boot", "PostgreSQL"], description="Ledger service", quality=48
    )
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, founder_id=founder.id, job_id=job.id, mode="job_opening")
    db.commit()
    assert job.job_title.lower() in draft.body.lower()
    assert "SpringLedger" in draft.body
    assert "ATLAS" not in draft.body


def test_generate_email_requires_verified_recipient(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python", "React"])
    company, founder, _ = _company_with_founder(db, "NoEmail Labs", email="")
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id)
    db.commit()
    assert draft.status == "draft"
    assert draft.recipient_email == ""
    with pytest.raises(ValueError):
        approve_email(db, user, draft)


def test_draft_falls_back_to_the_company_published_email(db, user_session):
    """No founder email, but the company publishes one -> sendable, labelled."""
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python", "React"])
    company, founder, job = _company_with_founder(db, "Company Mail Co", email="")
    company.public_email = "hello@companymail.test"
    company.email_source = "https://example-startup.test/contact"
    factories.add_project(db, user.id, "RecoverIQ Pro", ["React"], description="Recovery dashboard")
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, mode="job_opening")
    db.commit()
    assert draft.recipient_email == "hello@companymail.test"
    assert draft.delivery_channel == "company_email"
    assert draft.recipient_name == "Company Mail Co"
    assert draft.recipient_designation == "Company contact"
    assert draft.status == "pending_approval"

    # The approval gate still applies, and the address is accepted for sending.
    approve_email(db, user, draft)
    db.commit()
    assert draft.status == "approved"


def test_founder_email_wins_over_the_company_address(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python", "React"])
    company, founder, _ = _company_with_founder(db, "Direct Mail Co", email="asha@directmail.test")
    company.public_email = "hello@directmail.test"
    factories.add_project(db, user.id, "RecoverIQ Pro", ["React"], description="Recovery dashboard")
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, mode="founder_outreach")
    db.commit()
    assert draft.recipient_email == "asha@directmail.test"
    assert draft.delivery_channel == "email"


def test_generate_approve_and_simulate_send(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python", "React", "FastAPI"])
    company, founder, job = _company_with_founder(db, "Harbor AI", email="founder@harbor.test")
    factories.add_project(db, user.id, "RecoverIQ Pro", ["React", "FastAPI"], description="Recovery dashboard")
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    draft = generate_email(db, user, company.id, mode="job_opening")
    db.commit()
    assert draft.mode == "job_opening"
    assert draft.recipient_email == "founder@harbor.test"
    assert draft.status == "pending_approval"
    assert "Harbor AI" in draft.subject or "Harbor AI" in draft.body
    assert draft.job_title == job.job_title
    assert draft.ai_mode in {"heuristic", "llm"}
    for phrase in BANNED_PHRASES:
        assert phrase not in draft.body.lower()
    assert any(word in draft.body.lower() for word in ("call", "conversation", "chat", "reply", "talk"))

    # Generation is idempotent until regeneration is requested.
    again = generate_email(db, user, company.id, mode="job_opening")
    db.commit()
    assert again.id == draft.id

    approve_email(db, user, draft)
    db.commit()
    assert draft.status == "approved"

    result = send_draft(db, user, draft)
    db.commit()
    assert result["simulated"] is True
    assert draft.status == "sent"
    assert draft.gmail_message_id.startswith("simulated:")
    assert draft.follow_up_due_at is not None
    assert count_sent_today(db, user.id) >= 1

    # Sending twice is rejected.
    from app.services.gmail import GmailError

    with pytest.raises(GmailError):
        send_draft(db, user, draft)


def test_suppression_blocks_generation(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=["Python"])
    company, founder, _ = _company_with_founder(db, "Blocked Co", email="optout@blocked.test")
    db.add(SuppressionEntry(user_id=user.id, email="optout@blocked.test", reason="asked us not to contact"))
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])

    assert is_suppressed(db, user.id, "OPTOUT@blocked.test") is True
    draft = generate_email(db, user, company.id)
    db.commit()
    assert draft.status == "suppressed"
    with pytest.raises(ValueError):
        approve_email(db, user, draft)


def test_email_api_flow(client, auth, db, user_session):
    assert client.post(
        "/api/profile/manual",
        json={"full_name": "Nelluru Jaswanth", "skills": ["Python", "React", "FastAPI"]},
        headers=auth,
    ).status_code == 200

    user = factories.get_user(db, user_session["email"])
    company, founder, job = _company_with_founder(db, "Email Flow Co", email="hi@emailflow.test")
    factories.add_project(db, user.id, "Email Project", ["React", "FastAPI"])
    db.commit()

    generated = client.post(
        "/api/emails/generate",
        json={"startup_id": company.id, "mode": "job_opening"},
        headers=auth,
    )
    assert generated.status_code == 200, generated.text
    draft = generated.json()["draft"]
    assert draft["status"] == "pending_approval"
    assert draft["recipient_email"] == "hi@emailflow.test"
    assert draft["can_send"] is False
    assert draft["subject"]
    assert draft["body"]
    assert draft["personalization_rationale"]

    # Mandatory approval is enforced server-side.
    assert client.post(f"/api/emails/{draft['id']}/send", headers=auth).status_code == 400

    listing = client.get("/api/emails", headers=auth).json()
    assert listing["total"] >= 1
    assert any(item["id"] == draft["id"] for item in listing["items"])

    approved = client.post(f"/api/emails/{draft['id']}/approve", headers=auth)
    assert approved.status_code == 200, approved.text
    assert approved.json()["draft"]["status"] == "approved"
    assert approved.json()["draft"]["can_send"] is True

    sent = client.post(f"/api/emails/{draft['id']}/send", headers=auth)
    assert sent.status_code == 200, sent.text
    assert sent.json()["simulated"] is True
    assert sent.json()["draft"]["status"] == "sent"

    logs = client.get(f"/api/emails/{draft['id']}/logs", headers=auth).json()
    actions = {entry["action"] for entry in logs["items"]}
    assert {"generate", "approve", "send"} <= actions

    detail = client.get(f"/api/emails/{draft['id']}", headers=auth).json()
    assert detail["startup"]["name"] == "Email Flow Co"
    assert detail["is_simulated"] is True


def test_email_edit_and_reject(client, auth, db, user_session):
    assert client.post(
        "/api/profile/manual", json={"full_name": "Editor", "skills": ["Python"]}, headers=auth
    ).status_code == 200
    user = factories.get_user(db, user_session["email"])
    company, founder, _ = _company_with_founder(db, "Edit Co", email="edit@editco.test")
    db.commit()

    draft = client.post("/api/emails/generate", json={"startup_id": company.id}, headers=auth).json()["draft"]
    updated = client.put(
        f"/api/emails/{draft['id']}",
        json={"subject": "A specific subject", "body": "Hi there,\n\nShort body about Edit Co. Worth a chat?"},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["draft"]["subject"] == "A specific subject"

    rejected = client.post(f"/api/emails/{draft['id']}/reject", headers=auth)
    assert rejected.status_code == 200
    assert client.post(f"/api/emails/{draft['id']}/approve", headers=auth).status_code == 400


def test_send_blocks_unverified_recipient(client, auth, db, user_session):
    assert client.post(
        "/api/profile/manual", json={"full_name": "No Recipient", "skills": ["Python"]}, headers=auth
    ).status_code == 200
    user = factories.get_user(db, user_session["email"])
    company, founder, _ = _company_with_founder(db, "No Mail Co", email="")
    db.commit()

    draft = client.post("/api/emails/generate", json={"startup_id": company.id}, headers=auth).json()["draft"]
    assert draft["status"] == "draft"
    assert draft["can_send"] is False
    resp = client.post(f"/api/emails/{draft['id']}/send", headers=auth)
    assert resp.status_code == 400
    assert "cannot be sent" in resp.json()["detail"].lower() or "recipient" in resp.json()["detail"].lower()


def test_settings_persists_auto_send_outreach(client, auth):
    initial = client.get("/api/settings", headers=auth)
    assert initial.status_code == 200
    assert initial.json()["settings"]["auto_send_outreach"] is False

    updated = client.put(
        "/api/settings",
        json={"auto_generate_emails": True, "auto_send_outreach": True},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["settings"]["auto_generate_emails"] is True
    assert updated.json()["settings"]["auto_send_outreach"] is True

    fetched = client.get("/api/settings", headers=auth)
    assert fetched.status_code == 200
    assert fetched.json()["settings"]["auto_send_outreach"] is True
