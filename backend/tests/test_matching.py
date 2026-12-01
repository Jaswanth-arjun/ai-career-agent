"""Matching engine: deterministic scoring, persistence and API behaviour."""
from __future__ import annotations

import pytest

from app.models import CandidateJobMatch, CandidateStartupMatch
from app.services.matching import (
    DEFAULT_FIT_WEIGHTS,
    DEFAULT_JOB_WEIGHTS,
    build_snapshot,
    recalculate_for_user,
    score_job,
    score_startup,
)
from tests import factories


def _candidate(db, user_id, skills=None):
    return factories.make_profile(
        db,
        user_id,
        skills=skills or ["Python", "React", "FastAPI", "SQL", "Spring Boot"],
    )


def test_score_job_is_bounded_and_explainable(db, user_session):
    user = factories.get_user(db, user_session["email"])
    profile = _candidate(db, user.id)
    company = factories.make_company(db, "Northwind AI", technologies=["Python", "FastAPI", "React", "PostgreSQL"])
    job = factories.make_job(db, company, title="Software Engineer Intern")
    factories.add_project(db, user.id, "RecoverIQ Pro", ["React", "FastAPI", "PostgreSQL"], description="Dashboard")
    db.commit()

    snapshot = build_snapshot(profile)
    result = score_job(snapshot, job)

    assert 0 <= result["score"] <= 100
    assert set(result["subscores"]) == set(DEFAULT_JOB_WEIGHTS)
    assert result["has_vacancy"] is True
    assert result["explanation"]
    assert "Northwind AI" in result["explanation"]
    assert result["relevant_projects"], "project relevance should reference the GitHub project"
    assert result["matched_skills"]


def test_score_startup_flags_hidden_opportunity(db, user_session):
    user = factories.get_user(db, user_session["email"])
    profile = _candidate(db, user.id)
    company = factories.make_company(db, "Quiet Startup", technologies=["Python", "FastAPI", "React"])
    db.commit()

    snapshot = build_snapshot(profile)
    fit = score_startup(snapshot, company, [])
    assert fit["opportunity_type"] == "potential_fit"
    assert fit["has_active_job"] is False
    assert 0 <= fit["score"] <= 100
    assert "potential-fit" in fit["explanation"] or "No advertised vacancy" in fit["explanation"]
    assert set(fit["subscores"]) == set(DEFAULT_FIT_WEIGHTS)


def test_recalculate_for_user_persists_both_match_types(db, user_session):
    user = factories.get_user(db, user_session["email"])
    _candidate(db, user.id)
    company = factories.make_company(db, "Orbit Labs", technologies=["Python", "React", "FastAPI", "PostgreSQL"])
    job = factories.make_job(db, company, title="Full Stack Intern")
    factories.add_project(db, user.id, "Orbit Clone", ["React", "Python", "PostgreSQL"])
    db.commit()
    db.expire_all()

    user = factories.get_user(db, user_session["email"])
    stats = recalculate_for_user(db, user)
    db.commit()

    assert stats["ok"] is True
    assert stats["startup_matches"] >= 1
    assert stats["job_matches"] >= 1

    startup_matches = (
        db.query(CandidateStartupMatch).filter(CandidateStartupMatch.user_id == user.id).all()
    )
    assert startup_matches, "expected at least one persisted startup match"
    startup_match = next(m for m in startup_matches if m.startup_id == company.id)
    assert 0 <= startup_match.score <= 100
    assert startup_match.explanation
    assert startup_match.calculated_at is not None
    assert startup_match.status == "new"

    job_matches = db.query(CandidateJobMatch).filter(CandidateJobMatch.user_id == user.id).all()
    assert job_matches, "expected at least one persisted job match"
    job_match = next(m for m in job_matches if m.job_id == job.id)
    assert 0 <= job_match.score <= 100
    assert job_match.has_vacancy is True
    assert job_match.eligibility_notes


def test_recalculate_requires_skills(db, user_session):
    user = factories.get_user(db, user_session["email"])
    factories.make_profile(db, user.id, skills=[])
    db.commit()
    db.expire_all()
    user = factories.get_user(db, user_session["email"])
    # make_profile does not delete existing skills; force an empty profile for this check.
    for skill in list(user.profile.skills):
        user.profile.skills.remove(skill)
    db.commit()

    stats = recalculate_for_user(db, user)
    assert stats["ok"] is False
    assert stats["startup_matches"] == 0


def test_matches_api_end_to_end(client, auth, db, user_session):
    payload = {
        "full_name": "Nelluru Jaswanth",
        "skills": ["Python", "React", "FastAPI", "SQL", "Spring Boot"],
        "preferred_roles": ["Full Stack Developer"],
        "preferred_locations": ["Bangalore", "Remote"],
        "employment_types": ["Internship"],
    }
    assert client.post("/api/profile/manual", json=payload, headers=auth).status_code == 200

    user = factories.get_user(db, user_session["email"])
    company = factories.make_company(db, "Signal Ridge", technologies=["Python", "React", "FastAPI", "PostgreSQL"])
    factories.make_job(db, company, title="Software Engineer Intern")
    factories.add_project(db, user.id, "Signal Project", ["React", "Python", "PostgreSQL"])
    db.commit()

    recalc = client.post("/api/matches/recalculate", headers=auth)
    assert recalc.status_code == 200, recalc.text
    stats = recalc.json()
    assert stats["startup_matches"] >= 1
    assert stats["job_matches"] >= 1

    listing = client.get("/api/matches", headers=auth).json()
    assert listing["startup_total"] >= 1
    assert listing["job_total"] >= 1
    match_by_company = {m["startup"]["name"]: m for m in listing["startup_matches"]}
    assert "Signal Ridge" in match_by_company
    startup_match = match_by_company["Signal Ridge"]
    assert startup_match["score"] > 0

    hidden = client.get("/api/matches/hidden-opportunities?min_score=0", headers=auth).json()
    assert "potential fit" in hidden["disclaimer"]
    assert isinstance(hidden["items"], list)

    detail = client.get(f"/api/matches/{startup_match['id']}", headers=auth)
    assert detail.status_code == 200
    assert detail.json()["startup_id"] == startup_match["startup_id"]

    saved = client.post(f"/api/matches/{startup_match['id']}/save", headers=auth)
    assert saved.status_code == 200
    assert saved.json()["status"] == "saved"

    dismissed = client.post(
        f"/api/matches/{startup_match['id']}/status", json={"status": "dismissed"}, headers=auth
    )
    assert dismissed.status_code == 200
    assert dismissed.json()["status"] == "dismissed"


def test_match_endpoint_rejects_unknown_id(client, auth):
    resp = client.get("/api/matches/does-not-exist", headers=auth)
    assert resp.status_code == 404


def test_match_type_filter_validation(client, auth):
    assert client.get("/api/matches?type=bogus", headers=auth).status_code == 422


def test_cosine_accepts_json_encoded_embeddings():
    """Some rows stored the vector as a JSON string; that must not crash matching."""
    from app.services.text import cosine

    assert cosine("[1, 0, 0]", [1.0, 0.0, 0.0]) == 1.0
    assert cosine("[1, 0]", [0.0, 1.0]) == 0.0
    assert cosine("not-a-vector", [1.0, 0.0]) == 0.0
    assert cosine(["x", "y"], [1.0, 0.0]) == 0.0
    assert cosine(None, [1.0]) == 0.0


def test_startup_detail_includes_job_matches_without_crashing(client, auth, db, user_session):
    assert client.post(
        "/api/profile/manual",
        json={"full_name": "Detail Tester", "skills": ["Python", "React", "FastAPI", "SQL"]},
        headers=auth,
    ).status_code == 200
    user = factories.get_user(db, user_session["email"])
    company = factories.make_company(db, "Detail Match Co", technologies=["Python", "React", "FastAPI"])
    job = factories.make_job(db, company, title="Backend Intern")
    factories.add_project(db, user.id, "Detail Project", ["React", "Python"])
    db.commit()

    assert client.post("/api/matches/recalculate", headers=auth).status_code == 200

    resp = client.get(f"/api/startups/{company.id}", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["name"] == "Detail Match Co"
    assert body["match"] is not None
    assert body["job_matches"], "job matches for this company should be serialised"
    assert body["job_matches"][0]["job"]["job_title"] == job.job_title


def test_broker_probe_fails_fast_when_redis_is_down(monkeypatch):
    import app.services.pipeline as pipeline

    class FakeSettings:
        broker_url = "redis://127.0.0.1:1/0"

    monkeypatch.setattr(pipeline, "settings", FakeSettings)
    assert pipeline._broker_reachable() is False
