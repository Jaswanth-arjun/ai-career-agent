"""Re-verify existing founder rows through the real evidence pipeline.

1. Purges rows that are not people or not leadership roles (legacy heuristic junk).
2. Re-runs discover_founders(force=True) for companies that have founder rows or a
   verdict, so every remaining row carries a source URL and an evidence excerpt.

Run from backend/:  python -m scripts.reverify_founders [--limit N]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import Founder, StartupCompany  # noqa: E402
from app.services.founders import (  # noqa: E402
    discover_founders,
    is_leadership_designation,
    is_person_name,
)
from app.services.research import (  # noqa: E402
    _is_asset_domain,
    _is_ats_domain,
    _is_listing_domain,
)
from app.services.text import domain_from_url  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=60)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        purged = 0
        for founder in db.execute(select(Founder)).scalars().all():
            if is_person_name(founder.name) and is_leadership_designation(founder.designation or ""):
                continue
            try:
                db.delete(founder)
                db.flush()
                purged += 1
            except Exception:
                db.rollback()
        db.commit()
        print(f"purged non-leadership / non-person rows: {purged}")

        # Companies whose "website" is an ATS/listing vendor were never about that
        # company; clear it and drop people harvested from the vendor's own pages.
        cleared = 0
        for company in db.execute(select(StartupCompany)).scalars().all():
            domain = domain_from_url(company.website or "")
            if not domain or not (
                _is_ats_domain(domain) or _is_listing_domain(domain) or _is_asset_domain(domain)
            ):
                continue
            for founder in list(company.founders):
                db.delete(founder)
            company.website = ""
            company.domain = ""
            company.website_verified = False
            company.founder_discovery_status = ""
            company.founder_checked_at = None
            company.founder_checked_urls = []
            cleared += 1
        db.commit()
        print(f"cleared ATS/listing websites that were never the company: {cleared}")

        company_ids = {f.startup_id for f in db.execute(select(Founder)).scalars().all()}
        companies = list(
            db.execute(
                select(StartupCompany).where(
                    (StartupCompany.id.in_(company_ids))
                    | (StartupCompany.founder_discovery_status != "")
                )
            ).scalars()
        )
        print(f"companies to re-verify: {len(companies)}")

        for index, company in enumerate(companies[: args.limit], start=1):
            try:
                result = discover_founders(db, company, force=True)
                db.commit()
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                print(f"  [{index}/{len(companies)}] {company.name}: ERROR {exc}")
                continue
            print(
                f"  [{index}/{len(companies)}] {company.name:<26} "
                f"{result.get('status'):<20} founders={result.get('founders')} "
                f"pages={len(result.get('pages') or [])}"
            )
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
