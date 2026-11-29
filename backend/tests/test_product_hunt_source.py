"""Product Hunt connector: parsing and failure reporting (no network)."""
from __future__ import annotations

from app.services.discovery import sources


class _FakeResponse:
    status_code = 200

    def __init__(self, payload):
        self._payload = payload

    def json(self):
        return self._payload


class _FakeClient:
    def __init__(self, payload):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def post(self, *args, **kwargs):
        return _FakeResponse(self._payload)


def test_product_hunt_parses_graphql_posts(monkeypatch):
    payload = {
        "data": {
            "posts": {
                "edges": [
                    {
                        "node": {
                            "name": "Acme AI",
                            "tagline": "Founder tools",
                            "url": "https://www.producthunt.com/posts/acme-ai",
                            "website": "https://acme.ai",
                            "createdAt": "2026-11-20T00:00:00Z",
                            "topics": {"edges": [{"node": {"name": "Artificial Intelligence"}}]},
                        }
                    }
                ]
            }
        }
    }
    monkeypatch.setattr(sources.httpx, "Client", lambda **_: _FakeClient(payload))
    monkeypatch.setattr(sources.settings, "product_hunt_token", "test-token", raising=False)

    result = sources.fetch_product_hunt(limit=5)

    assert result.ok is True
    assert [c.name for c in result.companies] == ["Acme AI"]
    assert result.companies[0].website == "https://acme.ai"


def test_product_hunt_reports_invalid_token(monkeypatch):
    monkeypatch.setattr(
        sources.httpx,
        "Client",
        lambda **_: _FakeClient({"data": None, "errors": [{"error": "invalid_oauth_token"}]}),
    )
    monkeypatch.setattr(sources.settings, "product_hunt_token", "bad-token", raising=False)

    result = sources.fetch_product_hunt(limit=5)

    assert result.ok is False
    assert "invalid_oauth_token" in (result.error or "")
    assert result.companies == []
