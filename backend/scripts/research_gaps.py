"""List potential-fit companies whose stack was never researched.

These are the companies where a fit can currently only be asserted weakly,
because no product/technology evidence was extracted from their site.

Usage:
    python -m scripts.research_gaps [--limit 10] [--research]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import CandidateStartupMatch, User  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--research", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        users = [
            u
            for u in db.execute(select(User).where(User.is_active.is_(True))).scalars()
            if u.profile is not None and u.profile.skills
        ]
        if not users:
            print("no profiled candidate")
            return 1
        user = max(users, key=lambda u: len(u.profile.skills))
        matches = list(
            db.execute(
                select(CandidateStartupMatch)
                .where(CandidateStartupMatch.user_id == user.id)
                .order_by(CandidateStartupMatch.score.desc())
            ).scalars()
        )
        fits = [m for m in matches if m.startup is not None and not m.has_active_job]

        with_site_no_tech = [
            m for m in fits if (m.startup.website or "") and not (m.startup.technologies or [])
        ]
        no_site = [m for m in fits if not (m.startup.website or "")]

        print(f"potential fits: {len(fits)}")
        print(f"  website but no researched stack : {len(with_site_no_tech)}")
        print(f"  no website at all               : {len(no_site)}")
        print("\nTop candidates that research can ground:")
        for match in with_site_no_tech[: args.limit]:
            company = match.startup
            print(
                f"  {company.name:<28} fit {match.score:>5.1f}  "
                f"{company.hiring_status:<24} {company.website}"
            )

        if args.research and with_site_no_tech:
            from app.services.matching import recalculate_for_user
            from app.services.research import research_startup

            done = 0
            for match in with_site_no_tech[: args.limit]:
                company = match.startup
                try:
                    outcome = research_startup(db, company, force=True)
                except Exception as exc:  # pragma: no cover - diagnostic
                    print(f"  {company.name}: research error {str(exc)[:100]}")
                    db.rollback()
                    continue
                db.commit()
                db.refresh(company)
                print(
                    f"  {company.name}: ok={outcome.get('ok')} "
                    f"tech={len(company.technologies or [])} "
                    f"status={company.hiring_status}"
                )
                done += 1
            stats = recalculate_for_user(db, user)
            db.commit()
            print(f"recalculated matches: {stats}")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
