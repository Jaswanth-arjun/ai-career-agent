"""Evidence for startup hiring classification.

Prints companies classified ACTIVE_JOB_FOUND and NO_PUBLIC_OPENING_FOUND with
the stored evidence behind each verdict, and (with --verify) re-checks the live
ATS board / company website so the claim is current, not historical.

Usage:
    python -m scripts.hiring_evidence [--limit 5] [--verify]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.timeutils import utc_or_min  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import Job, StartupCompany  # noqa: E402
from app.services.status import ACTIVE_JOB_FOUND, NO_PUBLIC_OPENING_FOUND  # noqa: E402


def _ts(value) -> str:
    return utc_or_min(value).strftime("%Y-%m-%d %H:%M UTC") if value else "-"


def _live_board_check(job: Job) -> str:
    """Re-query the official board and report whether the posting still exists."""
    from app.services.discovery.sources import fetch_ashby, fetch_greenhouse, fetch_lever

    raw = job.raw_data or {}
    try:
        if job.source == "greenhouse":
            board = raw.get("board") or job.external_id.split("-")[1]
            result = fetch_greenhouse(str(board), limit=500)
        elif job.source == "lever":
            token = job.external_id.split("-")[1]
            result = fetch_lever(token, limit=500)
        elif job.source == "ashby":
            org = job.external_id.split("-")[1]
            result = fetch_ashby(org, limit=500)
        else:
            return f"no board API re-check for source '{job.source}'"
    except Exception as exc:  # pragma: no cover - diagnostic
        return f"re-check failed: {str(exc)[:120]}"
    if not result.ok:
        return f"board unreachable now: {result.error[:120]}"
    ids = {j.external_id for j in result.jobs}
    if job.external_id in ids:
        return f"CONFIRMED live on {result.source} board ({len(result.jobs)} postings returned)"
    return "NOT present in the board's current response"


def _website_check(url: str) -> str:
    from app.services.discovery.sources import research_website

    if not url:
        return "no website recorded"
    page = research_website(url)
    if not page.get("ok"):
        return f"unreachable: {str(page.get('error'))[:120]}"
    return f"reachable (HTTP ok, title='{(page.get('title') or '')[:60]}')"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        candidates = list(
            db.execute(
                select(StartupCompany).where(
                    StartupCompany.hiring_status == ACTIVE_JOB_FOUND,
                    StartupCompany.ats_type != "",
                )
            ).scalars()
        )
        # Selection rule: most verified active postings first, one board per
        # company, so the examples are the best-evidenced vacancies.
        def _active_count(company: StartupCompany) -> int:
            return len([j for j in company.jobs if j.is_active and j.status == "verified_active"])

        # Selection rule: rank by verified postings, then name; keep the first
        # company seen on each ATS board so two rows from one board (e.g. the
        # same token stored under two companies) cannot fill the list.
        candidates.sort(key=lambda c: (-_active_count(c), c.name.lower()))
        picked: list[StartupCompany] = []
        seen_boards: set[str] = set()
        for company in candidates:
            if len(picked) >= args.limit:
                break
            if _active_count(company) == 0:
                continue
            board_key = f"{company.ats_type}:{company.ats_token}"
            if board_key in seen_boards:
                continue
            seen_boards.add(board_key)
            picked.append(company)

        print("=" * 78)
        print("ACTIVE_JOB_FOUND — verified vacancy evidence")
        for company in picked:
            jobs = [j for j in company.jobs if j.is_active and j.status == "verified_active"]
            print("-" * 78)
            print(f"{company.name}")
            print(f"  website          : {company.website or '-'}")
            print(f"  ATS              : {company.ats_type}:{company.ats_token}")
            print(f"  careers page     : {company.careers_url or '-'}")
            print(f"  hiring status    : {company.hiring_status}")
            print(f"  last job check   : {_ts(company.last_job_check_at)}")
            print(f"  active postings  : {len(jobs)}")
            for job in jobs[:3]:
                print(f"   - {job.job_title}")
                print(f"       source        : {job.source} / {job.verification_method}")
                print(f"       job url       : {job.application_url or job.source_url}")
                print(f"       verified at   : {_ts(job.last_verified_at)}")
                print(f"       posted        : {_ts(job.posted_at)}")
                print(f"       location      : {job.location or '-'}")
                if args.verify:
                    print(f"       live re-check : {_live_board_check(job)}")

        no_open = list(
            db.execute(
                select(StartupCompany)
                .where(StartupCompany.hiring_status == NO_PUBLIC_OPENING_FOUND)
                .order_by(StartupCompany.last_job_check_at.desc().nullslast())
            ).scalars()
        )
        print("\n" + "=" * 78)
        print("NO_PUBLIC_OPENING_FOUND — check evidence")
        for company in no_open[: args.limit]:
            checks = list(company.opening_checks or [])
            active_jobs = [j for j in company.jobs if j.is_active and j.status == "verified_active"]
            print("-" * 78)
            print(f"{company.name}")
            print(f"  website          : {company.website or '-'}")
            print(f"  hiring status    : {company.hiring_status}")
            print(f"  last job check   : {_ts(company.last_job_check_at)}")
            print(f"  detected ATS     : {company.ats_type or 'none'}")
            print(f"  active postings  : {len(active_jobs)}")
            print(f"  decision basis   : {len(checks)} recorded check(s)")
            for check in checks[-3:]:
                print(f"   - source={check.get('source')} outcome={check.get('outcome')}")
                print(f"       url        : {check.get('url') or '-'}")
                print(f"       checked at : {check.get('checked_at')}")
                if check.get("detail"):
                    print(f"       detail     : {check.get('detail')}")
            if args.verify:
                print(f"  live re-check    : {_website_check(company.website)}")
        if len(no_open) < args.limit:
            print(f"\n(only {len(no_open)} companies currently hold this status)")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
