"""Refresh websites and published contact emails for companies that lack them.

Companies discovered on job boards are often stored without a website, so
research and founder/contact discovery had nothing to read. This script
resolves the real site (following the job-board listing links, or a guess
confirmed by page content), researches it, re-runs public contact discovery,
and optionally refills email drafts that have no recipient yet.

Run from ``backend/``:

    python -m scripts.backfill_outreach_contacts --company "Lemon.io"
    python -m scripts.backfill_outreach_contacts --limit 20
    python -m scripts.backfill_outreach_contacts --limit 50 --regenerate-drafts

Safe to re-run: it only refetches public pages and updates stored contacts.
"""
from __future__ import annotations

import argparse

from sqlalchemy import or_, select

from app.db.session import SessionLocal
from app.models import EmailDraft, Founder, StartupCompany, User
from app.services.emails import generate_email
from app.services.founders import discover_founders
from app.services.research import research_startup


def _regenerate_empty_drafts(db, startup_ids: list[str] | None = None) -> tuple[int, int]:
    """Refill drafts whose recipient is still empty after the contact refresh."""
    query = select(EmailDraft).where(
        EmailDraft.status.in_(("draft", "pending_approval")),
        or_(EmailDraft.recipient_email.is_(None), EmailDraft.recipient_email == ""),
    )
    if startup_ids is not None:
        query = query.where(EmailDraft.startup_id.in_(startup_ids))
    rows = list(db.execute(query).scalars())
    filled = 0
    for draft in rows:
        user = db.get(User, draft.user_id)
        if user is None or user.profile is None:
            continue
        try:
            # regenerate=False keeps the draft's written text and only refreshes
            # the recipient, delivery channel and contact details.
            updated = generate_email(
                db,
                user,
                draft.startup_id,
                founder_id=draft.founder_id,
                job_id=draft.job_id,
                mode=draft.mode,
                use_company_email=(draft.delivery_channel == "company_email"),
            )
        except Exception as exc:  # noqa: BLE001 - one bad draft must not stop the run
            db.rollback()
            print(f"  ! draft {draft.id} for {draft.company_name}: {exc}")
            continue
        if updated.recipient_email:
            filled += 1
        db.commit()
    return filled, len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=25, help="max companies to refresh")
    parser.add_argument("--company", default="", help="only companies whose name contains this")
    parser.add_argument("--all", action="store_true", help="refresh even companies that have contacts")
    parser.add_argument("--include-inactive", action="store_true", help="also refresh inactive companies")
    parser.add_argument(
        "--regenerate-drafts",
        action="store_true",
        help="refill drafts with no recipient (keeps their written text)",
    )
    args = parser.parse_args()

    db = SessionLocal()
    try:
        query = select(StartupCompany)
        if not args.include_inactive:
            query = query.where(StartupCompany.is_active.is_(True))
        if args.company:
            query = query.where(StartupCompany.name.ilike(f"%{args.company}%"))
        # Companies that already have a draft waiting are the visible failures,
        # so refresh them before the rest.
        has_draft = select(EmailDraft.id).where(EmailDraft.startup_id == StartupCompany.id).exists()
        query = query.order_by(has_draft.desc(), StartupCompany.name)
        if not args.all:
            query = query.where(
                or_(
                    StartupCompany.website == "",
                    StartupCompany.website.is_(None),
                    ~StartupCompany.founders.any(),
                    StartupCompany.public_email == "",
                    StartupCompany.public_email.is_(None),
                    ~StartupCompany.founders.any(Founder.public_email != ""),
                )
            )
        companies = list(db.execute(query.limit(args.limit)).scalars())
        print(f"refreshing {len(companies)} company(ies)\n")

        resolved = 0
        with_emails = 0
        for index, company in enumerate(companies, 1):
            try:
                research = research_startup(db, company, force=True)
                discovery = discover_founders(db, company, force=True)
                db.commit()
            except Exception as exc:  # noqa: BLE001 - keep going through the batch
                db.rollback()
                print(f"[{index}/{len(companies)}] {company.name}: FAILED ({exc})")
                continue

            founder_emails = [f.public_email for f in company.founders if f.public_email]
            if company.website:
                resolved += 1
            if company.public_email or founder_emails:
                with_emails += 1
            print(
                f"[{index}/{len(companies)}] {company.name}: site={company.website or '-'} "
                f"founders={len(company.founders)} founder_emails={len(founder_emails)} "
                f"company_email={company.public_email or '-'} "
                f"status={discovery.get('status') or company.founder_discovery_status or '-'} "
                f"research={research.get('reason') or 'ok'}"
            )

        print(f"\nwebsites present: {resolved}/{len(companies)}")
        print(f"companies with at least one email: {with_emails}/{len(companies)}")

        if args.regenerate_drafts:
            filled, total = _regenerate_empty_drafts(db)
            print(f"drafts with a recipient now: {filled}/{total} checked")
    finally:
        db.close()


if __name__ == "__main__":
    main()
