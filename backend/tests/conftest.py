"""Test configuration: isolated SQLite database, no live network, simulation on."""
from __future__ import annotations

import os
import pathlib
import tempfile
import uuid

TEST_DB = pathlib.Path(tempfile.gettempdir()) / f"aca_test_{uuid.uuid4().hex}.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["ENVIRONMENT"] = "test"
os.environ["DEBUG"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-for-ai-career-agent"
os.environ["ENABLE_LIVE_DISCOVERY"] = "false"
os.environ["GMAIL_SIMULATION"] = "true"
os.environ["GMAIL_SEND_SCOPE"] = "https://www.googleapis.com/auth/gmail.compose"
os.environ["RATE_LIMIT_API_PER_MINUTE"] = "100000"
os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "1000"
os.environ["OPENAI_API_KEY"] = ""
os.environ["BYNARA_API_KEY"] = ""
os.environ["COOKIE_SECURE"] = "false"
# Clear provider credentials explicitly so a developer's .env can never change
# the outcome of the suite (env vars take precedence over .env in pydantic).
for _credential in (
    "GITHUB_CLIENT_ID",
    "GITHUB_CLIENT_SECRET",
    "GITHUB_API_TOKEN",
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "PRODUCT_HUNT_TOKEN",
    "BRAVE_SEARCH_API_KEY",
    "YC_ALGOLIA_API_KEY",
    "ENCRYPTION_KEY",
):
    os.environ[_credential] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.rate_limit import reset_rate_limits  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    try:
        TEST_DB.unlink(missing_ok=True)
    except Exception:
        pass


@pytest.fixture()
def client():
    reset_rate_limits()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


def _register(client, email: str | None = None, name: str = "Test Candidate") -> dict:
    email = email or f"user_{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post(
        "/api/auth/register",
        json={"email": email, "password": "Str0ngPassw0rd!", "full_name": name},
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    data["email"] = email
    return data


@pytest.fixture()
def user_session(client) -> dict:
    return _register(client)


@pytest.fixture()
def auth(user_session) -> dict:
    return {"Authorization": f"Bearer {user_session['access_token']}"}


@pytest.fixture()
def second_user(client) -> dict:
    return _register(client, name="Second Candidate")


@pytest.fixture()
def auth2(second_user) -> dict:
    return {"Authorization": f"Bearer {second_user['access_token']}"}
