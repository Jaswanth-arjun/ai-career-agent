from __future__ import annotations


def test_register_login_and_me(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "Str0ngPassw0rd!", "full_name": "Alice Doe"},
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["user"]["full_name"] == "Alice Doe"

    login = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "Str0ngPassw0rd!"})
    assert login.status_code == 200
    assert login.json()["access_token"]

    bad = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-pass1"})
    assert bad.status_code == 401


def test_duplicate_email_rejected(client):
    payload = {"email": "dupe@example.com", "password": "Str0ngPassw0rd!", "full_name": "Dupe"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    again = client.post("/api/auth/register", json=payload)
    assert again.status_code == 409


def test_weak_password_rejected(client):
    resp = client.post(
        "/api/auth/register",
        json={"email": "weak@example.com", "password": "onlyletters", "full_name": "Weak"},
    )
    assert resp.status_code == 422


def test_unauthenticated_access_blocked(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/dashboard/overview").status_code == 401


def test_logout_revokes_token(client, auth):
    assert client.get("/api/profile", headers=auth).status_code == 200
    assert client.post("/api/auth/logout", headers=auth).status_code == 200
    # token_version bumped -> old token invalid
    assert client.get("/api/profile", headers=auth).status_code == 401


def test_rate_limit_auth(client, monkeypatch):
    from app.core.config import settings
    from app.core.rate_limit import reset_rate_limits

    monkeypatch.setattr(settings, "rate_limit_auth_per_minute", 3)
    reset_rate_limits()
    codes = []
    for _ in range(5):
        codes.append(
            client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "N0tRealPass!"}).status_code
        )
    assert 429 in codes
