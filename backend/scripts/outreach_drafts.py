"""Discover founders from public pages and draft one outreach email per startup.

Everything printed here comes from the stored records: no name, role or email
address is written by this script. Founder discovery only keeps names that
appear verbatim on a fetched public page, and emails are only stored when they
are listed beside that person (``public_listed``).

Usage:
    python -m scripts.outreach_drafts [--companies "A,B"] [--no-generate]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import StartupCompany, User  # noqa: E402
from app.services.emails import generate_email  # noqa: E402
from app.services.founders import discover_founders  # noqa: E402

DEFAULT = ["Remind-Karo", "AiSupervision", "Cortex AI", "Callbook AI", "AiPrise"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--companies", default=",".join(DEFAULT))
    parser.add_argument("--no-generate", action="store_true")
    args = parser.parse_args()

    names = [n.strip() for n in args.companies.split(",") if n.strip()]
    db = SessionLocal()
    try:
        user = db.execute(
            select(User).where(User.email == "smoke.1795858239339@example.com")
        ).scalar_one()
        for index, name in enumerate(names, start=1):
            company = db.execute(
                select(StartupCompany).where(StartupCompany.name == name)
            ).scalar_one_or_none()
            print("\n" + "=" * 78)
            if company is None:
                print(f"{index}. {name}: not in database")
                continue
            print(f"{index}. {company.name}")
            print(f"   website  : {company.website}")
            print(f"   hiring   : {company.hiring_status}")
            print(f"   product  : {(company.product or company.description or '-')[:220]}")

            result = discover_founders(db, company, force=False)
            db.commit()
            db.refresh(company)
            print(f"   discovery: {result}")
            founders = sorted(company.founders, key=lambda f: (f.seniority_rank or 9, f.name))
            if not founders:
                print("   FOUNDERS : none found on public pages")
            for founder in founders[:4]:
                print(f"   founder  : {founder.name} — {founder.designation or '-'} (rank {founder.seniority_rank})")
                print(f"     contact status : {founder.contact_status}")
                print(f"     public email   : {founder.public_email or 'none published'}")
                print(f"     profile url    : {founder.public_profile_url or '-'}")
                print(f"     contact page   : {founder.contact_page_url or '-'}")
                print(f"     contact form   : {founder.contact_form_url or '-'}")
                print(f"     source urls    : {', '.join((founder.source_urls or [])[:4]) or '-'}")
                print(f"     notes          : {(founder.research_notes or '-')[:220]}")

            if args.no_generate:
                continue
            target = founders[0] if founders else None
            draft = generate_email(
                db,
                user,
                company.id,
                founder_id=target.id if target else None,
                mode="founder_outreach",
                regenerate=True,
            )
            db.commit()
            print(f"\n   DRAFT  subject : {draft.subject}")
            print(f"   recipient      : {draft.recipient_name or '(unaddressed)'} "
                  f"{('<'+draft.recipient_email+'>') if draft.recipient_email else ''}")
            print(f"   contact status : {draft.contact_status}")
            print(f"   channel        : {draft.delivery_channel}")
            print(f"   draft status   : {draft.status}   ai_mode: {draft.ai_mode}")
            print(f"   rationale      : {draft.personalization_rationale}")
            print(f"   evidence used  :")
            for item in draft.evidence_used:
                print(f"     - {item}")
            print(f"   repositories   :")
            for repo in draft.repository_links:
                print(f"     - {repo.get('name')} {repo.get('url')} [{', '.join(repo.get('technologies') or [])}]")
            print(f"   sources        : {', '.join(draft.supporting_sources[:4]) or '-'}")
            print("   --- body ---")
            for line in draft.body.splitlines():
                print(f"   {line}")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
