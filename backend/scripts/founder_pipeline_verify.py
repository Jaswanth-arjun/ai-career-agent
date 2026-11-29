"""Live proof for founder discovery: TEST A-E against the real pipeline.

Runs one genuine discovery pass over a chosen board, then reports what the
founder pipeline did with the companies it found. No founder names are supplied
by this script — everything printed comes from rows the pipeline created.

Usage (from backend/):
    python -m scripts.founder_pipeline_verify --boards retool --research-limit 4
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--boards", default="retool")
    parser.add_argument("--research-limit", type=int, default=4)
    parser.add_argument("--no-discover", action="store_true")
    args = parser.parse_args()

    os.environ["ENABLE_LIVE_DISCOVERY"] = "true"
    os.environ["GREENHOUSE_BOARDS"] = args.boards
    for source in (
        "LEVER", "ASHBY", "HN_HIRING", "PRODUCT_HUNT", "TECHRUNCH", "GITHUB",
        "REMOTIVE", "ARBEITNOW", "SEARCH_API", "YC_DIRECTORY",
    ):
        os.environ[f"ENABLE_SOURCE_{source}"] = "false"

    from sqlalchemy import select

    from app.db.session import SessionLocal
    from app.models import Founder, StartupCompany
    from app.services.pipeline import run_discovery

    db = SessionLocal()
    try:
        from datetime import datetime, timezone

        from app.core.timeutils import ensure_utc

        before = db.execute(select(StartupCompany.id)).scalars().all()
        run_started = datetime.now(timezone.utc)

        if not args.no_discover:
            print(f"=== TEST A: live discovery over greenhouse:{args.boards} ===")
            run = run_discovery(db, triggered_by="manual", research_limit=args.research_limit)
            db.commit()
            print(f"run {run.id[:8]} status={run.status} sources={run.sources_checked} "
                  f"companies_created={run.companies_created} jobs_created={run.jobs_created}")

        companies = list(
            db.execute(
                select(StartupCompany).where(StartupCompany.founder_checked_at.isnot(None))
            ).scalars()
        )
        new_ids = [c.id for c in companies if c.id not in set(before)]
        checked_now = [
            c
            for c in companies
            if (ensure_utc(c.founder_checked_at) or run_started) >= run_started
        ]
        print(f"\ncompanies with a founder verdict: {len(companies)} "
              f"(discovered this run: {len(new_ids)}, founder-checked this run: {len(checked_now)})")

        statuses: dict[str, int] = {}
        for company in companies:
            statuses[company.founder_discovery_status] = statuses.get(company.founder_discovery_status, 0) + 1
        print(f"verdict distribution: {statuses}")

        print("\n=== TEST A: founder discovery started automatically ===")
        for company in checked_now[:8]:
            print(f"  {company.name:<24} discovery={company.discovery_source:<14} "
                  f"verdict={company.founder_discovery_status:<20} "
                  f"checked={company.founder_checked_at}")
        for company in [c for c in companies if c.id in set(new_ids)][:6]:
            print(f"  {company.name:<24} verdict={company.founder_discovery_status:<20} "
                  f"checked={company.founder_checked_at} founders={len(company.founders)}")

        print("\n=== TEST B: discovered founder + evidence ===")
        verified = list(
            db.execute(
                select(Founder).where(Founder.verification_status == "VERIFIED").limit(6)
            ).scalars()
        )
        for f in verified:
            print(f"  {f.name} — {f.designation} @ {f.company}")
            print(f"     evidence : {f.evidence_url}")
            print(f"     excerpt  : {(f.evidence_excerpt or '')[:150]}")
            print(f"     grade    : {f.verification_status} | email: {f.public_email or '-'} ({f.contact_status})")

        print("\n=== TEST C: NOT_FOUND companies (no invented names) ===")
        not_found = list(
            db.execute(
                select(StartupCompany).where(StartupCompany.founder_discovery_status == "NOT_FOUND").limit(6)
            ).scalars()
        )
        for company in not_found:
            print(f"  {company.name:<26} website={company.website or '-':<34} "
                  f"founders={len(company.founders)} checked_urls={len(company.founder_checked_urls or [])}")

        print("\n=== TEST D: duplicate check ===")
        dupes = db.execute(
            select(Founder.startup_id, Founder.name_normalized)
            .group_by(Founder.startup_id, Founder.name_normalized)
            .having(__import__("sqlalchemy").func.count() > 1)
        ).all()
        print(f"  duplicate (startup, name) pairs: {len(dupes)}")

        print("\n=== TEST E: email status distribution ===")
        email_status: dict[str, int] = {}
        for f in db.execute(select(Founder)).scalars():
            email_status[f.contact_status] = email_status.get(f.contact_status, 0) + 1
        print(f"  {email_status}")
        for f in db.execute(select(Founder).where(Founder.public_email != "")).scalars():
            print(f"  public email: {f.name} <{f.public_email}> evidence={f.evidence_url}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
