"""Dashboard aggregates must be real: keys present, counts derived from data."""
from __future__ import annotations

from tests import factories

from app.models import CandidateStartupMatch


def test_overview_shape_and_zero_saved(client, auth):
    resp = client.get("/api/dashboard/overview", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    stats = body["stats"]
    assert {
        "total_startups",
        "new_startups_this_week",
        "strong_matches",
        "active_jobs",
        "matched_jobs",
        "potential_opportunities",
        "verified_contacts",
        "emails_awaiting_approval",
        "emails_sent",
        "recent_replies",
        "saved_startups",
        "unread_notifications",
    } <= set(stats)
    assert all(isinstance(v, int) for v in stats.values())
    assert stats["saved_startups"] == 0
    assert stats["emails_sent"] == 0

    assert body["profile"]["completeness"] >= 0
    assert body["ai"]["mode"] == "heuristic"
    assert "hashing" in body["ai"]["embeddings"]
    assert body["scheduler"]["timezone"] == "Asia/Kolkata"
    assert isinstance(body["integrations"], list)
    assert body["latest_discovery"] is None or "status" in body["latest_discovery"]


def test_saved_startup_counts_on_dashboard(client, auth):
    created = client.post(
        "/api/startups/manual",
        json={"name": "Dashboard Save Co", "research_now": False},
        headers=auth,
    )
    assert created.status_code == 200, created.text
    startup_id = created.json()["startup"]["id"]

    assert client.post(f"/api/startups/{startup_id}/save", headers=auth).json()["saved"] is True
    overview = client.get("/api/dashboard/overview", headers=auth).json()
    assert overview["stats"]["saved_startups"] == 1

    assert client.delete(f"/api/startups/{startup_id}/save", headers=auth).json()["saved"] is False
    assert client.get("/api/dashboard/overview", headers=auth).json()["stats"]["saved_startups"] == 0


def test_overview_reflects_matches(client, auth, db, user_session):
    client.post(
        "/api/profile/manual",
        json={
            "full_name": "Dashboard Candidate",
            "skills": ["Python", "React", "FastAPI", "SQL"],
            "preferred_roles": ["Full Stack Developer"],
            "preferred_locations": ["Remote"],
            "employment_types": ["Internship"],
        },
        headers=auth,
    )
    user = factories.get_user(db, user_session["email"])
    company = factories.make_company(db, "Dash Match Co", technologies=["Python", "React", "FastAPI"])
    factories.make_job(db, company, title="Software Engineer Intern")
    factories.add_project(db, user.id, "Dash Project", ["React", "Python"])
    db.commit()

    recalc = client.post("/api/matches/recalculate", headers=auth)
    assert recalc.status_code == 200, recalc.text
    stats = recalc.json()
    overview = client.get("/api/dashboard/overview", headers=auth).json()["stats"]

    assert stats["startup_matches"] >= 1
    assert stats["job_matches"] >= 1
    assert overview["matched_jobs"] == client.get(
        "/api/matches?type=job&min_score=50", headers=auth
    ).json()["job_total"]
    assert overview["strong_matches"] == client.get(
        "/api/matches?type=startup&min_score=65", headers=auth
    ).json()["startup_total"]

    daily = client.get("/api/dashboard/daily-opportunities?min_score=0", headers=auth).json()
    assert isinstance(daily["items"], list)
    assert daily["min_score"] == 0
    assert all(item["score"] >= 0 for item in daily["items"])


def test_overview_surfaces_matched_founders_with_email(client, auth, db, user_session):
    user = factories.get_user(db, user_session["email"])
    company = factories.make_company(
        db, "Contactable Dashboard Co", technologies=["Python"], website="https://contactable-dash.test"
    )
    founder = factories.make_founder(
        db, company, name="Meera Nair", email="meera@contactable-dash.test", rank=1
    )
    db.add(
        CandidateStartupMatch(
            user_id=user.id,
            startup_id=company.id,
            score=31.0,
            status="new",
        )
    )
    db.commit()

    body = client.get("/api/dashboard/overview", headers=auth).json()
    contactable = {item["startup_id"]: item for item in body["contactable_startups"]}
    assert company.id in contactable
    item = contactable[company.id]
    assert item["contacts"]["verified_emails"] == ["meera@contactable-dash.test"]
    assert any(f["id"] == founder.id and f["email"] for f in item["contacts"]["founders"])


def test_notifications_and_activity(client, auth):
    notifications = client.get("/api/notifications", headers=auth).json()
    assert "items" in notifications and "unread" in notifications
    assert client.post("/api/notifications/read-all", headers=auth).json()["ok"] is True

    dashboard_notifications = client.get("/api/dashboard/notifications", headers=auth).json()
    assert "items" in dashboard_notifications

    activity = client.get("/api/dashboard/activity", headers=auth).json()
    assert isinstance(activity["items"], list)


def test_unknown_notification_is_404(client, auth):
    assert client.post("/api/notifications/nope/read", headers=auth).status_code == 404


def test_overview_requires_auth(client):
    assert client.get("/api/dashboard/overview").status_code == 401
