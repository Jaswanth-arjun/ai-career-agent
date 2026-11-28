"""Report what one discovery run actually accessed and what it discovered.

Usage:
    python -m scripts.discovery_report              # latest run
    python -m scripts.discovery_report --run <id>
    python -m scripts.discovery_report --limit 80
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.timeutils import utc_or_min  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import DiscoveryRun, StartupCompany  # noqa: E402


def _fmt(value) -> str:
    if value is None:
        return "-"
    return utc_or_min(value).strftime("%Y-%m-%d %H:%M:%S UTC")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default="")
    parser.add_argument("--limit", type=int, default=40)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.run:
            run = db.get(DiscoveryRun, args.run)
        else:
            run = db.execute(
                select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(1)
            ).scalar_one_or_none()
        if run is None:
            print("no discovery run found")
            return 1

        print("=" * 78)
        print(f"RUN {run.id}")
        print(f"  status           {run.status}  (triggered by {run.triggered_by})")
        print(f"  started          {_fmt(run.started_at)}")
        print(f"  completed        {_fmt(run.finished_at)}")
        print(f"  duration         {run.duration_seconds} s")
        print(
            f"  sources          {run.sources_checked} checked / "
            f"{run.sources_failed} failed / {run.sources_skipped} skipped"
        )
        print(
            f"  companies        {run.companies_discovered} discovered / "
            f"{run.companies_created} created / {run.companies_updated} updated"
        )
        print(
            f"  jobs             {run.jobs_discovered} discovered / "
            f"{run.jobs_created} created / {run.jobs_updated} updated"
        )
        if run.errors:
            print(f"  errors           {run.errors}")

        print("\nSOURCES ACCESSED")
        for entry in run.source_summary or []:
            state = "skipped" if entry.get("skipped") else ("ok" if entry.get("ok") else "FAILED")
            duration = entry.get("duration_ms")
            detail = f"{duration} ms" if duration is not None else "-"
            print(
                f"  {entry.get('source'):<34} {state:<8} "
                f"companies={entry.get('companies', 0):>3} jobs={entry.get('jobs', 0):>3} "
                f"({detail})"
            )
            if entry.get("error"):
                print(f"      error: {entry['error']}")
            elif entry.get("note"):
                print(f"      note:  {entry['note']}")

        started = utc_or_min(run.started_at)
        companies = list(
            db.execute(
                select(StartupCompany)
                .where(StartupCompany.last_seen_at.isnot(None))
                .order_by(StartupCompany.created_at.desc())
            ).scalars()
        )
        touched = [c for c in companies if utc_or_min(c.last_seen_at) >= started]
        new_in_run = [c for c in touched if utc_or_min(c.created_at) >= started]

        print(f"\nSTARTUPS DISCOVERED IN THIS RUN ({len(touched)}, {len(new_in_run)} brand new)")
        for index, company in enumerate(touched[: args.limit], start=1):
            marker = "NEW" if company in new_in_run else "seen before"
            print("-" * 78)
            print(f"{index:>3}. {company.name}   [{marker}]")
            print(f"     first discovered : {_fmt(company.created_at)}")
            print(f"     last seen        : {_fmt(company.last_seen_at)}")
            print(f"     discovery source : {company.discovery_source or '-'}")
            print(f"     website          : {company.website or '-'}")
            print(f"     hiring status    : {company.hiring_status}")
            print(f"     verification     : {company.verification_status}")
            urls = list(company.source_urls or [])
            if urls:
                for url in urls[:4]:
                    print(f"     source url       : {url}")
            sources = list(company.sources)
            for row in sources[:3]:
                print(
                    f"     stored source    : {row.source_type} | {row.url} | "
                    f"retrieved {_fmt(row.retrieved_at)}"
                )
        if len(touched) > args.limit:
            print(f"\n... {len(touched) - args.limit} more (raise --limit)")

        print("\nNEW RECORDS ONLY")
        for company in new_in_run:
            first_url = (company.source_urls or [company.website or "-"])[0]
            print(
                f"  {company.name:<34} {company.discovery_source:<20} "
                f"{_fmt(company.created_at)}  {first_url}"
            )
        if not new_in_run:
            print("  none — every company in this run already existed (duplicate prevention)")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
