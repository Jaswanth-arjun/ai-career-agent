"""Daily pipeline: one draft per published address, optional auto-send."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.security import hash_password
from app.models import CandidateStartupMatch, EmailDraft, User
from app.services import pipeline
from app.services.profile import get_or_create_settings
from app.services.serializers import startup_match_out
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


def _user(db, email: str) -> User:
    user = User(email=email, password_hash=hash_password("Str0ngPassw0rd!"), full_name="Refresh Candidate")
    db.add(user)
    db.flush()
    return user


def test_founder_refresh_rechecks_matched_companies_without_email(db, monkeypatch):
    """A matched startup with founders but no address must be re-checked.

    Order follows the best match score, a company that already has a verified
    founder email is skipped, and a verdict younger than the re-check window is
    respected.
    """
    user = _user(db, "refresh-queue@example.com")
    low = factories.make_company(db, "Refresh Low Co")
    high = factories.make_company(db, "Refresh High Co")
    covered = factories.make_company(db, "Refresh Covered Co")
    fresh = factories.make_company(db, "Refresh Fresh Co")
    now = datetime.now(timezone.utc)
    for company in (low, high, covered):
        company.last_researched_at = now
        company.founder_checked_at = now - timedelta(hours=48)
    fresh.last_researched_at = now
    fresh.founder_checked_at = now - timedelta(hours=1)
    factories.make_founder(db, low, name="Asha Rao", email="", rank=1)
    factories.make_founder(db, high, name="Ravi Kumar", email="", rank=1)
    factories.make_founder(db, covered, name="Meera Shah", email="meera@covered.test", rank=1)
    factories.make_founder(db, fresh, name="Dev Patel", email="", rank=1)
    db.add_all(
        [
            CandidateStartupMatch(user_id=user.id, startup_id=low.id, score=71.0, status="new"),
            CandidateStartupMatch(user_id=user.id, startup_id=high.id, score=93.0, status="new"),
            CandidateStartupMatch(user_id=user.id, startup_id=covered.id, score=99.0, status="new"),
            CandidateStartupMatch(user_id=user.id, startup_id=fresh.id, score=97.0, status="new"),
        ]
    )
    # Other tests share this database; keep unrelated companies out of the
    # research queue so the assertions below describe only this fixture.
    db.query(pipeline.StartupCompany).filter(
        pipeline.StartupCompany.id.notin_([low.id, high.id, covered.id, fresh.id])
    ).update(
        {pipeline.StartupCompany.last_researched_at: now},
        synchronize_session=False,
    )
    db.commit()

    calls: list[tuple[str, bool]] = []

    def fake_discover(db_, company, force=False):  # noqa: ANN001
        calls.append((company.name, force))
        company.founder_checked_at = datetime.now(timezone.utc)
        return {"ok": True, "founders": len(company.founders)}

    monkeypatch.setattr(pipeline, "discover_founders", fake_discover)
    monkeypatch.setattr(pipeline, "research_startup", lambda db_, company: {"ok": True})
    monkeypatch.setattr(pipeline, "fetch_company_jobs", lambda db_, company: {"created": 0})

    # Refresh priority is global (best score across active users), so pause the
    # other users' matches for the duration of this test.
    other_users = [
        row.id
        for row in db.query(pipeline.User)
        .filter(pipeline.User.id != user.id, pipeline.User.is_active.is_(True))
        .all()
    ]
    if other_users:
        db.query(pipeline.User).filter(pipeline.User.id.in_(other_users)).update(
            {pipeline.User.is_active: False}, synchronize_session=False
        )
        db.commit()
    try:
        stats = pipeline.research_pending_companies(db, None)
    finally:
        if other_users:
            db.query(pipeline.User).filter(pipeline.User.id.in_(other_users)).update(
                {pipeline.User.is_active: True}, synchronize_session=False
            )
            db.commit()
    db.commit()

    names = [name for name, _ in calls]
    assert names[:2] == [high.name, low.name]
    assert covered.name not in names  # already has a published founder address
    assert fresh.name not in names  # verdict is still fresh
    assert all(force for name, force in calls if name in {high.name, low.name})
    assert stats["founders"] >= 2


def test_startup_match_payload_exposes_published_contacts(db):
    user = _user(db, "contact-payload@example.com")
    company = factories.make_company(db, "Contact Payload Co")
    factories.make_founder(db, company, name="Asha Rao", email="asha@payload.test", rank=1)
    unverified = factories.make_founder(db, company, name="Ravi Kumar", email="", rank=2)
    unverified.public_email = "guess@payload.test"
    unverified.email_verification_status = "unavailable"
    company.public_email = "hello@payload.test"
    match = CandidateStartupMatch(
        user_id=user.id, startup_id=company.id, score=88.0, status="new"
    )
    db.add(match)
    db.commit()

    contacts = startup_match_out(match)["contacts"]
    assert contacts["verified_emails"] == ["asha@payload.test"]
    assert contacts["company_email"] == "hello@payload.test"
    assert contacts["contactable_founder_count"] == 1
    assert contacts["has_contact"] is True
    by_name = {c["name"]: c for c in contacts["founders"]}
    assert by_name["Asha Rao"]["email"] == "asha@payload.test"
    assert by_name["Ravi Kumar"]["email"] == ""
    assert by_name["Ravi Kumar"]["email_available"] is False


def test_contactable_recipients_ignore_unverified_addresses(db):
    company = factories.make_company(db, "Recipient Check Co", technologies=["Python"])
    factories.make_founder(db, company, name="Asha Rao", email="asha@check.test", rank=1)
    unverified = factories.make_founder(db, company, name="Guess Person", email="guess@check.test", rank=2)
    unverified.email_verification_status = "unavailable"
    company.public_email = "hi@check.test"
    db.commit()

    emails = {email for _, email in pipeline.contactable_recipients(company)}
    assert emails == {"asha@check.test", "hi@check.test"}


def test_brave_company_website_resolves_and_confirms(db, monkeypatch):
    from app.services import research

    company = factories.make_company(db, "Acme AI", technologies=["Python"])
    db.commit()

    monkeypatch.setattr(research.settings, "brave_search_api_key", "test-brave-key")

    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "web": {
                    "results": [
                        {"url": "https://www.linkedin.com/company/acme-ai"},
                        {"url": "https://acmeai.io/about"},
                    ]
                }
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, *args, **kwargs):
            return _FakeResp()

    import httpx
    monkeypatch.setattr(httpx, "Client", _FakeClient)
    monkeypatch.setattr(
        research,
        "research_website",
        lambda url: {
            "ok": True,
            "text": "Acme AI builds developer tools and AI infrastructure for engineering teams worldwide. " * 3,
        },
    )

    resolved = research._brave_company_website(company)
    assert resolved == "https://acmeai.io"
    assert "Brave Search" in (company.verification_notes or "")


def test_enrich_top_matches_for_user_researches_unresearched_match(db, monkeypatch):
    user = User(email="enrich@example.com", password_hash=hash_password("Str0ngPassw0rd!"), full_name="Enrich User")
    db.add(user)
    db.flush()
    factories.make_profile(db, user.id, skills=["Python"])
    company = factories.make_company(db, "Needs Research Co", technologies=["Python"])
    company.last_researched_at = None
    db.add(
        CandidateStartupMatch(
            user_id=user.id,
            startup_id=company.id,
            score=85.0,
            status="new",
            quality_tier="strong",
        )
    )
    get_or_create_settings(db, user)
    db.commit()

    monkeypatch.setattr(pipeline, "research_startup", lambda db_, comp: None)

    def _fake_discover(db_, comp, force=False):
        factories.make_founder(db_, comp, name="Founder One", email="founder@needsresearch.test", rank=1)
        return []

    monkeypatch.setattr(pipeline, "discover_founders", _fake_discover)

    enriched = pipeline.enrich_top_matches_for_user(db, user, limit=5)
    db.refresh(company)
    assert enriched == 1
    assert len(pipeline.contactable_recipients(company)) == 1


def test_founders_matched_only_filter(client, db):
    from app.core.security import create_access_token

    user = User(email="matched-filter@example.com", password_hash=hash_password("Str0ngPassw0rd!"), full_name="Filter User")
    db.add(user)
    db.flush()
    matched_co = factories.make_company(db, "Matched Filter Co", technologies=["Python"])
    unmatched_co = factories.make_company(db, "Unmatched Filter Co", technologies=["Python"])
    matched_founder = factories.make_founder(db, matched_co, name="Matched Filter Founder", email="m@matched.test", rank=1)
    unmatched_founder = factories.make_founder(db, unmatched_co, name="Unmatched Filter Founder", email="u@unmatched.test", rank=1)
    db.add(
        CandidateStartupMatch(
            user_id=user.id,
            startup_id=matched_co.id,
            score=80.0,
            status="new",
            quality_tier="strong",
        )
    )
    db.commit()

    headers = {"Authorization": f"Bearer {create_access_token(user.id)}"}
    res_all = client.get("/api/founders?q=Filter", headers=headers)
    assert res_all.status_code == 200
    all_ids = {item["id"] for item in res_all.json()["items"]}
    assert matched_founder.id in all_ids
    assert unmatched_founder.id in all_ids

    res_matched = client.get("/api/founders?q=Filter&matched_only=true", headers=headers)
    assert res_matched.status_code == 200
    matched_ids = {item["id"] for item in res_matched.json()["items"]}
    assert matched_ids == {matched_founder.id}


def test_cosine_returns_builtin_python_float():
    import json
    from app.services.text import cosine

    class _FakeFloat32(float):
        pass

    result = cosine([_FakeFloat32(0.6), _FakeFloat32(0.8)], [_FakeFloat32(0.6), _FakeFloat32(0.8)])
    assert type(result) is float
    assert json.dumps({"semantic": result})
