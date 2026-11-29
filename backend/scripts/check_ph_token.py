"""Verify the Product Hunt developer token without printing it.

Reads PRODUCT_HUNT_TOKEN from the environment/.env, calls the read-only `viewer`
query and prints the authenticated account name and remaining rate limit.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402

ENDPOINT = "https://api.producthunt.com/v2/api/graphql"
QUERY = "query { viewer { user { name username } } }"


def main() -> int:
    token = (get_settings().product_hunt_token or "").strip()
    if not token:
        print("PRODUCT_HUNT_TOKEN is not set — add it to backend/.env and retry.")
        return 1

    response = httpx.post(
        ENDPOINT,
        json={"query": QUERY},
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        timeout=20,
    )
    print(f"HTTP {response.status_code}")
    if response.status_code != 200:
        print(response.text[:400])
        return 1

    payload = response.json()
    if payload.get("errors"):
        print("GraphQL errors:", payload["errors"])
        return 1
    user = ((payload.get("data") or {}).get("viewer") or {}).get("user") or {}
    print(f"authenticated as: {user.get('name')} (@{user.get('username')})")
    print("rate limit remaining:", response.headers.get("X-Rate-Limit-Remaining"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
