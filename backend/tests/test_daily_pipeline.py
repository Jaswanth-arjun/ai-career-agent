"""Daily pipeline: one draft per published address, optional auto-send."""
from __future__ import annotations

from app.core.security import hash_password
from app.models import CandidateStartupMatch, EmailDraft, User
from app.services import pipeline
from app.services.profile import get_or_create_settings
from tests import factories


def _setup(db, email: str, *, daily_limit: int = 5, auto_send: bool = False):
    user = User(email=email, password_hash=hash_password("Str0ngPassw0rd!"), full_name="Daily Candidate")
    db.add(user)
    db.flush()
    factories.make_profile(db, user.id, skills=["Python", "React"])
    company = factories.make_company(db, f"Daily Co {email}", technologies=["Python", "React"])
    factories.make_founder(db, company, name="Asha Rao", email="asha@daily.test", rank=1)
    factories.make_founder(db, company, name="Ravi Kumar", email="ravi@daily.test", rank=2)
    company.public_email = "hello@daily.test"
    factories.add_project(db, user.id, "Daily Project", ["Python", "React"], description="Recovery dashboard")
    db.add(
        CandidateStartupMatch(
            user_id=user.id,
            startup_id=company.id,
            score=92.0,
            status="new",
            quality_tier="excellent",
        )
    )
    prefs = get_or_create_settings(db, user)
    prefs.auto_generate_emails = True
    prefs.auto_generate_min_score = 60
    prefs.daily_email_limit = daily_limit
    prefs.auto_send_outreach = auto_send
    db.commit()
    return user.id, company.id


def _no_recalculate(monkeypatch):
    monkeypatch.setattr(
        pipeline,
        "recalculate_for_user",
        lambda db_, user_: {"startup_matches": 1, "job_matches": 0, "notified": 0},
    )


def _drafts(db, user_id):
    return db.query(EmailDraft).filter(EmailDraft.user_id == user_id).all()


def test_daily_run_drafts_to_founders_and_the_company_mailbox(db, monkeypatch):
    _no_recalculate(monkeypatch)
    user_id, _ = _setup(db, "daily-all@example.com")

    stats = pipeline.match_and_draft_for_users(db, None)
    db.commit()

    drafts = _drafts(db, user_id)
    assert {d.recipient_email for d in drafts} == {"asha@daily.test", "ravi@daily.test", "hello@daily.test"}
    channels = {d.recipient_email: d.delivery_channel for d in drafts}
    assert channels["asha@daily.test"] == "email"
    assert channels["hello@daily.test"] == "company_email"
    assert all(d.status == "pending_approval" for d in drafts)
    assert stats["drafts"] >= 3
    assert stats["auto_sent"] == 0


def test_daily_run_respects_the_daily_email_limit(db, monkeypatch):
    _no_recalculate(monkeypatch)
    user_id, _ = _setup(db, "daily-limit@example.com", daily_limit=1)

    pipeline.match_and_draft_for_users(db, None)
    db.commit()

    assert len(_drafts(db, user_id)) == 1


def test_opted_in_auto_send_sends_the_pipeline_drafts(db, monkeypatch):
    _no_recalculate(monkeypatch)
    user_id, _ = _setup(db, "daily-send@example.com", auto_send=True)

    stats = pipeline.match_and_draft_for_users(db, None)
    db.commit()

    drafts = _drafts(db, user_id)
    assert len(drafts) == 3
    assert all(d.status == "sent" for d in drafts)
    assert all((d.gmail_message_id or "").startswith("simulated:") for d in drafts)
    assert stats["auto_sent"] >= 3


def test_contactable_recipients_ignore_unverified_addresses(db):
    company = factories.make_company(db, "Recipient Check Co", technologies=["Python"])
    factories.make_founder(db, company, name="Asha Rao", email="asha@check.test", rank=1)
    unverified = factories.make_founder(db, company, name="Guess Person", email="guess@check.test", rank=2)
    unverified.email_verification_status = "unavailable"
    company.public_email = "hi@check.test"
    db.commit()

    emails = {email for _, email in pipeline.contactable_recipients(company)}
    assert emails == {"asha@check.test", "hi@check.test"}
