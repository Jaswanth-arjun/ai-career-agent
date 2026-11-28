"""One-off Phase 2 backfill for existing dev records + fresher recalculation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import CandidateStartupMatch, Founder, StartupCompany, User
from app.services.matching import recalculate_for_user
from app.services.status import (
    ACTIVE_JOB_FOUND,
    NO_PUBLIC_OPENING_FOUND,
    PUBLIC_HIRING_SIGNAL_FOUND,
    VERIFICATION_INCOMPLETE,
    record_opening_check,
    refresh_hiring_status,
)


def main() -> None:
    db = SessionLocal()
    try:
        # Rename legacy status strings in place.
        for company in db.execute(select(StartupCompany)).scalars():
            if company.hiring_status == "HIRING_SIGNAL_FOUND":
                company.hiring_status = PUBLIC_HIRING_SIGNAL_FOUND
            elif company.hiring_status == "VERIFICATION_REQUIRED":
                company.hiring_status = VERIFICATION_INCOMPLETE
            refresh_hiring_status(db, company)

        # Backfill opening-check evidence only where none exists. The detail
        # explicitly says this came from the pre-Phase-2 state.
        for company in db.execute(select(StartupCompany)).scalars():
            if company.opening_checks:
                continue
            jobs = list(company.jobs)
            active = [j for j in jobs if j.is_active and j.status == "verified_active"]
            signals = [j for j in jobs if j.is_active and j.status == "hiring_announcement"]
            if active:
                for job in active[:3]:
                    record_opening_check(
                        company,
                        f"{job.source}_board",
                        job.source_url,
                        "active_job",
                        "Backfilled from an already verified active posting",
                    )
            elif signals:
                for job in signals[:3]:
                    record_opening_check(
                        company,
                        job.source or "public_announcement",
                        job.source_url,
                        "hiring_signal",
                        "Backfilled from a public hiring announcement",
                    )
            elif company.hiring_status == NO_PUBLIC_OPENING_FOUND:
                record_opening_check(
                    company,
                    "company_homepage",
                    company.website,
                    "page_checked",
                    "Backfilled: website had been researched before Phase 2",
                )
            else:
                record_opening_check(
                    company,
                    "company_homepage",
                    company.website,
                    "error",
                    "No successful no-opening check was recorded before Phase 2",
                )
            refresh_hiring_status(db, company)

        for founder in db.execute(select(Founder)).scalars():
            if founder.public_email and founder.contact_status in ("", "CONTACT_NOT_FOUND"):
                founder.contact_status = "VERIFIED_PUBLIC_EMAIL"
            elif founder.public_profile_url and founder.contact_status in ("", "CONTACT_NOT_FOUND"):
                founder.contact_status = "PROFILE_ONLY"
            elif founder.contact_status in ("", None):
                founder.contact_status = "CONTACT_NOT_FOUND"

        db.commit()

        user = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
        stats = recalculate_for_user(db, user, company_limit=80) if user else {"ok": False, "reason": "no smoke user"}
        db.commit()

        counts: dict[str, int] = {}
        for company in db.execute(select(StartupCompany)).scalars():
            counts[company.hiring_status] = counts.get(company.hiring_status, 0) + 1
        tiers: dict[str, int] = {}
        for match in db.execute(select(CandidateStartupMatch).where(CandidateStartupMatch.user_id == user.id)).scalars() if user else []:
            tiers[match.quality_tier] = tiers.get(match.quality_tier, 0) + 1
        print(json.dumps({"recalc": stats, "hiring_status": counts, "fit_tiers": tiers}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
