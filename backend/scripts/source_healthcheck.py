"""Run every configured discovery connector once and print real results.

Usage:
    python -m scripts.source_healthcheck
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.services.discovery.base import SourceResult
from app.services.discovery.sources import (
    fetch_arbeitnow,
    fetch_ashby,
    fetch_github_discovery,
    fetch_greenhouse,
    fetch_hn_hiring,
    fetch_lever,
    fetch_product_hunt,
    fetch_remotive,
    fetch_search_api,
    fetch_techcrunch,
    fetch_yc_directory,
)


def main() -> None:
    tasks: list[tuple[str, callable]] = []
    if settings.enable_source_greenhouse:
        for board in settings.greenhouse_board_list:
            tasks.append((f"greenhouse:{board}", lambda b=board: fetch_greenhouse(b, limit=10)))
    if settings.enable_source_lever:
        for company in settings.lever_company_list:
            tasks.append((f"lever:{company}", lambda c=company: fetch_lever(c, limit=10)))
    if settings.enable_source_ashby:
        for org in settings.ashby_org_list:
            tasks.append((f"ashby:{org}", lambda o=org: fetch_ashby(o, limit=10)))
    if settings.enable_source_hn_hiring:
        tasks.append(("hn_who_is_hiring", lambda: fetch_hn_hiring(limit=20)))
    if settings.enable_source_product_hunt:
        tasks.append(("product_hunt", lambda: fetch_product_hunt(limit=15)))
    if settings.enable_source_techcrunch:
        tasks.append(("techcrunch", lambda: fetch_techcrunch(limit=15)))
    if settings.enable_source_github:
        tasks.append(("github", lambda: fetch_github_discovery(limit=10)))
    if settings.enable_source_remotive:
        tasks.append(("remotive", lambda: fetch_remotive(limit=15)))
    if settings.enable_source_arbeitnow:
        tasks.append(("arbeitnow", lambda: fetch_arbeitnow(limit=15)))
    if settings.enable_source_search_api:
        tasks.append(("search_api", lambda: fetch_search_api(limit=10)))
    if settings.enable_source_yc_directory:
        tasks.append(("yc_directory", lambda: fetch_yc_directory(limit=10)))

    results = []
    for name, fn in tasks:
        started = time.time()
        try:
            result: SourceResult = fn()
            results.append(
                {
                    "source": name,
                    "ok": result.ok,
                    "skipped": result.skipped,
                    "companies": len(result.companies),
                    "jobs": len(result.jobs),
                    "duration_ms": result.duration_ms or int((time.time() - started) * 1000),
                    "error": result.error,
                    "note": result.note,
                    "sample_companies": [c.name for c in result.companies[:5]],
                    "sample_jobs": [j.title for j in result.jobs[:3]],
                }
            )
        except Exception as exc:  # pragma: no cover - diagnostic script
            results.append(
                {
                    "source": name,
                    "ok": False,
                    "skipped": False,
                    "companies": 0,
                    "jobs": 0,
                    "duration_ms": int((time.time() - started) * 1000),
                    "error": str(exc)[:300],
                    "note": "",
                }
            )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
