"""Clear `website_verified` on rows that were 'verified' at a listing site.

Rows discovered through Arbeitnow, Remotive, Product Hunt, YC or TechCrunch used
to inherit `website_verified = True` from the aggregator page itself, which
overstated the evidence: we had reached the listing, not the company's site.

Usage:
    python -m scripts.repair_company_verification [--apply]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import StartupCompany  # noqa: E402
from app.services.research import LISTING_HOSTS, _is_listing_domain  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write the fix (default: dry run)")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        companies = list(db.execute(select(StartupCompany)).scalars())
        wrong_site = [c for c in companies if c.website and _is_listing_domain(c.domain or "")]
        wrong_flag = [c for c in companies if c.website_verified and _is_listing_domain(c.domain or "")]
        print(f"listing domains tracked: {len(LISTING_HOSTS)}")
        print(f"rows whose stored website is a listing page : {len(wrong_site)}")
        print(f"rows flagged website_verified on such a page: {len(wrong_flag)}")
        for company in wrong_flag[:15]:
            print(f"  - {company.name:<28} domain={company.domain or '-':<24} source={company.discovery_source}")
        if args.apply:
            for company in wrong_flag:
                company.website_verified = False
                note = "Verification withdrawn: evidence came from a listing page, not the company site."
                company.verification_notes = ((company.verification_notes or "") + " " + note)[:2000]
            db.commit()
            print(f"updated {len(wrong_flag)} row(s)")
        else:
            print("dry run only — pass --apply to write")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
