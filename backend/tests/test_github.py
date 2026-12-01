"""GitHub integration: dependency parsing, sync, project intelligence, API flow."""
from __future__ import annotations

from datetime import datetime, timezone

from app.models import GitHubAccount, Repository
from app.services.github_service import (
    GitHubClient,
    heuristic_project_intel,
    ownership_type,
    parse_dependencies,
)
from tests import factories


REPO_PAYLOAD = {
    "id": 101,
    "name": "recoveriq-pro",
    "full_name": "Jaswanth-arjun/recoveriq-pro",
    "description": "Recovery tracking dashboard for post-surgery patients",
    "html_url": "https://github.com/Jaswanth-arjun/recoveriq-pro",
    "homepage": "https://recoveriq.test",
    "language": "Python",
    "topics": ["ai", "dashboard"],
    "stargazers_count": 7,
    "forks_count": 1,
    "watchers_count": 7,
    "open_issues_count": 0,
    "size": 2400,
    "fork": False,
    "archived": False,
    "private": False,
    "default_branch": "main",
    "owner": {"login": "Jaswanth-arjun"},
    "pushed_at": "2026-02-01T10:00:00Z",
}


class FakeGitHubClient:
    def __init__(self, token=None):
        self.token = token

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def get(self, path, params=None, raw=False):
        if path == "/users/Jaswanth-arjun":
            return {
                "login": "Jaswanth-arjun",
                "id": 4242,
                "avatar_url": "https://avatars.example/u/4242",
                "html_url": "https://github.com/Jaswanth-arjun",
                "bio": "CS student building full stack apps",
                "company": "",
                "location": "Hyderabad, India",
                "public_repos": 12,
                "followers": 3,
            }
        return None

    def list_repos(self, login=None):
        return [REPO_PAYLOAD]

    def languages(self, full_name):
        return {"Python": 12000, "JavaScript": 5000, "HTML": 900}

    def readme(self, full_name):
        return (
            "RecoverIQ Pro helps clinicians track patient recovery.\n\n"
            "- Real-time recovery score dashboard\n"
            "- Role-based access for nurses and doctors\n"
        )

    def root_tree(self, full_name):
        # Mirrors the real client, which filters secret-looking entries.
        return ["README.md", "package.json", "requirements.txt", "src/"]

    def file_text(self, full_name, path):
        if path == "package.json":
            return '{"dependencies":{"react":"18.2.0","next":"14.0.0"},"devDependencies":{"typescript":"5.3.0"}}'
        if path == "requirements.txt":
            return "fastapi==0.110.0\nsqlalchemy>=2.0\n# comment line\n"
        return None

    def releases(self, full_name):
        return [{"name": "v1.0", "published_at": "2026-01-05", "url": "https://github.com/x/releases/1"}]

    def paginated_count(self, path, params=None):
        return 14

    def user_commit_count(self, full_name, login):
        return 57


def test_parse_dependencies_common_files():
    assert parse_dependencies(
        "package.json", '{"dependencies":{"react":"18"},"devDependencies":{"typescript":"5"}}'
    ) == ["react", "typescript"]
    assert parse_dependencies("requirements.txt", "fastapi>=0.1\n# ignore me\n- extra\nsqlalchemy") == [
        "fastapi",
        "sqlalchemy",
    ]
    assert parse_dependencies("pom.xml", "<artifactId>spring-boot-starter-web</artifactId>") == [
        "spring-boot-starter-web"
    ]


def test_ownership_detection():
    assert ownership_type(REPO_PAYLOAD, "Jaswanth-arjun") == "owner"
    assert ownership_type({**REPO_PAYLOAD, "owner": {"login": "someone-else"}}, "Jaswanth-arjun") == "team_contributor"
    assert ownership_type({**REPO_PAYLOAD, "fork": True}, "Jaswanth-arjun") == "forked"


def test_heuristic_project_intel_is_grounded():
    repo = Repository(
        name="recoveriq-pro",
        full_name="Jaswanth-arjun/recoveriq-pro",
        description="Recovery dashboard",
        language="Python",
        languages={"Python": 100, "JavaScript": 50},
        readme_excerpt="A recovery dashboard.\n\n- Tracks patient scores\n- Exports reports\n",
        dependencies=["fastapi", "react"],
        topics=["ai"],
        structure=["README.md", "src/"],
        html_url="https://github.com/Jaswanth-arjun/recoveriq-pro",
        ownership_type="owner",
        is_fork=False,
        stars=7,
        forks=1,
        last_pushed_at=datetime.now(timezone.utc),
    )
    intel = heuristic_project_intel(repo)
    assert intel["project_name"] == "recoveriq-pro"
    assert "Python" in intel["technologies"]
    assert intel["quality_score"] > 0
    assert any("README" in claim for claim in intel["verified_claims"])
    assert any("not individually verified" in claim for claim in intel["unverified_claims"])


def test_sync_repositories_builds_evidence(db, user_session, monkeypatch):
    import app.services.github_service as gh

    user = factories.get_user(db, user_session["email"])
    account = GitHubAccount(user_id=user.id, login="Jaswanth-arjun")
    db.add(account)
    db.flush()

    monkeypatch.setattr(gh, "GitHubClient", FakeGitHubClient)
    stats = gh.sync_repositories(db, account)
    db.commit()

    assert stats["created"] == 1
    assert stats["errors"] == []
    repo = account.repositories[0]
    assert repo.full_name == "Jaswanth-arjun/recoveriq-pro"
    assert repo.languages == {"Python": 12000, "JavaScript": 5000, "HTML": 900}
    assert repo.language == "Python"
    assert {"react", "next", "typescript", "fastapi", "sqlalchemy"} <= set(repo.dependencies)
    # Secret-looking files are never requested or recorded.
    assert ".env" not in repo.structure
    assert repo.ownership_type == "owner"
    assert repo.user_commit_count == 57
    assert repo.analysis_status != "analyzed"

    profile = factories.make_profile(db, user.id, skills=["Python", "React", "FastAPI"])
    intel = gh.analyze_repository(db, repo, profile)
    db.commit()
    assert intel is not None
    assert intel.quality_score > 0
    assert "React" in intel.technologies or "react" in [t.lower() for t in intel.technologies]
    assert intel.ai_mode == "heuristic"
    assert repo.analysis_status == "analyzed"


def test_sync_catalogues_every_repository(db, user_session, monkeypatch):
    """All repositories are stored; full evidence is fetched in bounded batches."""
    import app.services.github_service as gh

    user = factories.get_user(db, user_session["email"])
    account = GitHubAccount(user_id=user.id, login="Jaswanth-arjun")
    db.add(account)
    db.flush()

    class ManyRepos(FakeGitHubClient):
        def list_repos(self, login=None):
            return [
                {
                    **REPO_PAYLOAD,
                    "id": i,
                    "name": f"repo-{i}",
                    "full_name": f"Jaswanth-arjun/repo-{i}",
                    "stargazers_count": i,
                }
                for i in range(1, 6)
            ]

    monkeypatch.setattr(gh, "GitHubClient", ManyRepos)
    stats = gh.sync_repositories(db, account, limit=1)
    db.commit()

    repos = list(account.repositories)
    assert stats["fetched"] == 5
    assert stats["total"] == 5
    assert len(repos) == 5
    assert stats["detail_synced"] == 1
    assert stats["detail_pending"] == 4
    assert len([r for r in repos if r.readme_excerpt]) == 1


def test_repository_can_be_removed_and_restored(client, auth, db, user_session):
    user = factories.get_user(db, user_session["email"])
    keep = factories.add_project(db, user.id, "keep-me", ["React"], quality=80)
    junk = factories.add_project(db, user.id, "forked-lib", ["JavaScript"], is_fork=True, quality=40)
    db.commit()

    removed = client.post(f"/api/github/repositories/{junk.id}/exclude", headers=auth)
    assert removed.status_code == 200, removed.text
    assert removed.json()["repository"]["is_excluded"] is True
    assert removed.json()["summary"]["excluded"] == 1

    # The removed repository stays in the catalogue but out of the portfolio.
    listed = client.get("/api/github/repositories", headers=auth).json()
    assert {r["name"] for r in listed["repositories"]} == {"keep-me", "forked-lib"}
    assert listed["summary"] == {"total": 2, "included": 1, "excluded": 1, "analyzed": 1}

    analysis = client.get("/api/github/analysis", headers=auth).json()
    assert [p["repository"]["name"] for p in analysis["projects"]] == [keep.name]
    assert analysis["summary"]["excluded"] == 1

    restored = client.post(f"/api/github/repositories/{junk.id}/include", headers=auth)
    assert restored.status_code == 200, restored.text
    assert restored.json()["repository"]["is_excluded"] is False
    assert len(client.get("/api/github/analysis", headers=auth).json()["projects"]) == 2

    missing = client.post("/api/github/repositories/does-not-exist/exclude", headers=auth)
    assert missing.status_code == 404


def test_repositories_can_be_removed_in_bulk(client, auth, db, user_session):
    user = factories.get_user(db, user_session["email"])
    alpha = factories.add_project(db, user.id, "alpha", ["Python"])
    beta = factories.add_project(db, user.id, "beta", ["Python"], is_fork=True)
    gamma = factories.add_project(db, user.id, "gamma", ["Python"])
    db.commit()

    removed = client.post(
        "/api/github/repositories/bulk-exclude",
        json={"repository_ids": [alpha.id, beta.id], "excluded": True},
        headers=auth,
    )
    assert removed.status_code == 200, removed.text
    assert removed.json()["changed"] == 2
    assert removed.json()["summary"]["total"] == 3
    assert removed.json()["summary"]["included"] == 1
    assert removed.json()["summary"]["excluded"] == 2

    listed = client.get("/api/github/repositories", headers=auth).json()
    assert {r["name"]: r["is_excluded"] for r in listed["repositories"]} == {
        "alpha": True,
        "beta": True,
        "gamma": False,
    }

    restored = client.post(
        "/api/github/repositories/bulk-exclude",
        json={"repository_ids": [alpha.id], "excluded": False},
        headers=auth,
    )
    assert restored.status_code == 200
    assert restored.json()["changed"] == 1
    assert restored.json()["summary"]["excluded"] == 1

    empty = client.post(
        "/api/github/repositories/bulk-exclude",
        json={"repository_ids": [], "excluded": True},
        headers=auth,
    )
    assert empty.status_code == 400


def test_removal_is_kept_when_the_refresh_fails(client, auth, db, user_session, monkeypatch):
    """A failing profile/matching refresh must never undo the user's removal."""
    import app.api.routes.github as github_routes

    user = factories.get_user(db, user_session["email"])
    repo = factories.add_project(db, user.id, "noisy-fork", ["Python"], is_fork=True)
    db.commit()

    def boom(*args, **kwargs):
        raise ValueError("could not convert string to float: '['")

    monkeypatch.setattr(github_routes, "recalculate_for_user", boom)

    resp = client.post(f"/api/github/repositories/{repo.id}/exclude", headers=auth)
    assert resp.status_code == 200, resp.text
    assert resp.json()["repository"]["is_excluded"] is True

    listed = client.get("/api/github/repositories", headers=auth).json()
    assert listed["summary"]["excluded"] == 1
    assert [r["name"] for r in listed["repositories"] if not r["is_excluded"]] == []


def test_github_status_defaults(client, auth):
    resp = client.get("/api/github/status", headers=auth)
    assert resp.status_code == 200
    body = resp.json()
    assert body["connected"] is False
    assert body["oauth_configured"] is False
    assert body["repositories"] == 0


def test_oauth_connect_rejected_when_unconfigured(client, auth):
    resp = client.get("/api/github/connect", headers=auth)
    assert resp.status_code == 503
    assert "GITHUB_CLIENT_ID" in resp.json()["detail"]


def test_public_connect_requires_username(client, auth):
    resp = client.post("/api/github/public", json={}, headers=auth)
    assert resp.status_code == 400


class TokenGitHubClient(FakeGitHubClient):
    """Authenticated client: /user plus every repository, private included."""

    def user(self):
        return self.get("/user")

    def get(self, path, params=None, raw=False):
        if path == "/user":
            return {
                "login": "Jaswanth-arjun",
                "id": 4242,
                "avatar_url": "https://avatars.example/u/4242",
                "html_url": "https://github.com/Jaswanth-arjun",
                "bio": "",
                "company": "",
                "location": "",
                "public_repos": 43,
                "followers": 3,
            }
        return super().get(path, params, raw)

    def list_repos(self, login=None):
        return [
            {**REPO_PAYLOAD, "id": 1, "name": "public-repo", "full_name": "Jaswanth-arjun/public-repo"},
            {
                **REPO_PAYLOAD,
                "id": 2,
                "name": "private-repo",
                "full_name": "Jaswanth-arjun/private-repo",
                "private": True,
            },
        ]


def test_token_connect_imports_private_repositories(client, auth, db, monkeypatch):
    """A username lists 43 public repos; a token must import all 55, private too."""
    import app.api.routes.github as gh_routes
    import app.services.github_service as gh

    monkeypatch.setattr(gh, "GitHubClient", TokenGitHubClient)
    monkeypatch.setattr(
        gh_routes,
        "sync_repositories",
        lambda db_, account, **kwargs: {
            "fetched": 2,
            "total": 2,
            "created": 2,
            "updated": 0,
            "detail_synced": 0,
            "detail_pending": 2,
            "analyzed": 0,
            "errors": [],
            "truncated": False,
        },
    )
    monkeypatch.setattr(
        gh_routes,
        "analyze_all_repositories",
        lambda db_, account, profile: {"analyzed": 0, "failed": 0},
    )
    monkeypatch.setattr(
        gh_routes,
        "recalculate_for_user",
        lambda db_, user_, company_limit=120: {"ok": True, "startup_matches": 0, "job_matches": 0},
    )

    resp = client.post(
        "/api/github/token", json={"token": "ghp_" + "a" * 36}, headers=auth
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["sync"]["total"] == 2
    assert "ghp_" not in resp.text

    status = client.get("/api/github/status", headers=auth).json()
    assert status["connected"] is True
    # The stored token switches the account out of public-only mode.
    assert status["public_mode"] is False


def test_token_connect_rejects_a_placeholder_token(client, auth):
    resp = client.post("/api/github/token", json={"token": "abc"}, headers=auth)
    assert resp.status_code == 400
    assert "personal access token" in resp.json()["detail"]


def test_public_connect_flow(client, auth, db, monkeypatch):
    import app.api.routes.github as gh_routes

    monkeypatch.setattr(gh_routes, "GitHubClient", FakeGitHubClient)
    monkeypatch.setattr(
        gh_routes,
        "sync_repositories",
        lambda db_, account, **kwargs: {
            "fetched": 1,
            "created": 1,
            "updated": 0,
            "analyzed": 0,
            "errors": [],
            "truncated": False,
            **kwargs,
        },
    )
    monkeypatch.setattr(
        gh_routes,
        "analyze_all_repositories",
        lambda db_, account, profile: {"analyzed": 0, "failed": 0},
    )
    monkeypatch.setattr(
        gh_routes,
        "recalculate_for_user",
        lambda db_, user_, company_limit=120: {"ok": True, "startup_matches": 0, "job_matches": 0},
    )

    resp = client.post("/api/github/public", json={"username": "@Jaswanth-arjun"}, headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["account"]["connected"] is True
    assert body["account"]["account"]["login"] == "Jaswanth-arjun"
    assert "access_token" not in resp.text.lower()
    assert "token" not in body["account"]["account"]

    status = client.get("/api/github/status", headers=auth).json()
    assert status["connected"] is True
    assert status["public_mode"] is True

    repos = client.get("/api/github/repositories", headers=auth).json()
    assert repos["connected"] is True

    deleted = client.delete("/api/github/disconnect", headers=auth)
    assert deleted.status_code == 200
    assert client.get("/api/github/status", headers=auth).json()["connected"] is False
    assert client.delete("/api/github/disconnect", headers=auth).status_code == 400
