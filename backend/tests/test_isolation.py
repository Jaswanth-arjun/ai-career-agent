"""Cross-user isolation: no reads, writes or deletions leak between accounts."""
from __future__ import annotations

from tests import factories


def _setup_candidate(db, email):
    user = factories.get_user(db, email)
    factories.make_profile(db, user.id, skills=["Python", "React", "FastAPI"])
    company = factories.make_company(db, "Isolation Labs", technologies=["Python", "React", "FastAPI"])
    factories.make_job(db, company, title="Software Engineer Intern")
    factories.make_founder(db, company, email="founder@isolation.test")
    factories.add_project(db, user.id, "Isolation Project", ["React", "Python"])
    db.commit()
    return user, company


def test_matches_and_emails_are_scoped_to_owner(client, auth, auth2, db, user_session, second_user):
    assert client.post(
        "/api/profile/manual",
        json={"full_name": "Owner", "skills": ["Python", "React", "FastAPI"]},
        headers=auth,
    ).status_code == 200
    _, company = _setup_candidate(db, user_session["email"])

    recalc = client.post("/api/matches/recalculate", headers=auth)
    assert recalc.status_code == 200, recalc.text
    matches = client.get("/api/matches", headers=auth).json()
    assert matches["startup_total"] >= 1
    match_id = matches["startup_matches"][0]["id"]

    draft = client.post("/api/emails/generate", json={"startup_id": company.id}, headers=auth).json()["draft"]

    # The second user sees none of it.
    other_matches = client.get("/api/matches", headers=auth2).json()
    assert other_matches["total"] == 0
    assert client.get(f"/api/matches/{match_id}", headers=auth2).status_code == 404
    assert client.post(f"/api/matches/{match_id}/status", json={"status": "saved"}, headers=auth2).status_code == 404
    assert client.post(f"/api/matches/{match_id}/save", headers=auth2).status_code == 404

    assert client.get(f"/api/emails/{draft['id']}", headers=auth2).status_code == 404
    assert client.post(f"/api/emails/{draft['id']}/approve", headers=auth2).status_code == 404
    assert client.post(f"/api/emails/{draft['id']}/send", headers=auth2).status_code == 404
    assert client.delete(f"/api/emails/{draft['id']}", headers=auth2).status_code == 404
    assert client.get(f"/api/emails/{draft['id']}/logs", headers=auth2).status_code == 404

    # Owner still has full access.
    assert client.get(f"/api/matches/{match_id}", headers=auth).status_code == 200
    assert client.get(f"/api/emails/{draft['id']}", headers=auth).status_code == 200


def test_suppression_entries_are_private(client, auth, auth2):
    added = client.post(
        "/api/settings/suppression",
        json={"email": "private@example.test", "reason": "owner opt-out"},
        headers=auth,
    )
    assert added.status_code == 200
    entry_id = added.json()["id"]

    owner_list = client.get("/api/settings/suppression", headers=auth).json()["items"]
    assert any(item["email"] == "private@example.test" for item in owner_list)

    other_list = client.get("/api/settings/suppression", headers=auth2).json()["items"]
    assert all(item["email"] != "private@example.test" for item in other_list)
    assert client.delete(f"/api/settings/suppression/{entry_id}", headers=auth2).status_code == 404
    assert client.delete(f"/api/settings/suppression/{entry_id}", headers=auth).status_code == 200


def test_settings_are_per_account(client, auth, auth2):
    updated = client.put(
        "/api/settings",
        json={"min_match_score": 77, "preferred_roles": ["AI Engineer"]},
        headers=auth,
    )
    assert updated.status_code == 200
    assert updated.json()["settings"]["min_match_score"] == 77

    other = client.get("/api/settings", headers=auth2).json()
    assert other["settings"]["min_match_score"] != 77
    assert other["profile"]["preferred_roles"] != ["AI Engineer"]


def test_account_deletion_is_scoped(client, auth, auth2):
    assert client.delete("/api/settings/account", headers=auth).status_code == 200
    assert client.get("/api/auth/me", headers=auth).status_code == 401
    assert client.get("/api/auth/me", headers=auth2).status_code == 200
