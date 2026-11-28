"""Potential-fit startups for a real candidate profile (no advertised vacancy).

Reads the candidate profile and its matches, keeps only companies with no
active verified opening, recomputes each score with the same scoring functions
the pipeline uses, and prints the project/skill evidence behind the fit.

Usage:
    python -m scripts.potential_fits [--limit 8] [--email user@example.com]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models import CandidateStartupMatch, User  # noqa: E402
from app.services.matching import build_snapshot, score_startup  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--email", default="")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        users = list(db.execute(select(User).where(User.is_active.is_(True))).scalars())
        if args.email:
            users = [u for u in users if u.email.lower() == args.email.lower()]
        users = [u for u in users if u.profile is not None and u.profile.skills]
        if not users:
            print("no candidate with a profile and skills found")
            return 1
        user = max(users, key=lambda u: len(u.profile.skills))
        profile = user.profile
        snapshot = build_snapshot(profile)

        print("=" * 78)
        print(f"CANDIDATE: {profile.full_name or user.full_name} <{user.email}>")
        print(f"  headline        : {profile.headline or '-'}")
        print(f"  location        : {profile.location or '-'}")
        print(f"  graduation      : {profile.graduation_year or '-'}  seniority: {profile.seniority}")
        print(f"  experience      : {profile.years_experience} years")
        print(f"  roles wanted    : {', '.join(profile.preferred_roles or []) or '-'}")
        print(f"  employment      : {', '.join(profile.employment_types or []) or '-'}")
        print(f"  skills ({len(profile.skills)}): {', '.join(sorted(s.name for s in profile.skills))}")

        print(f"\nPROJECTS ON FILE ({len(snapshot.projects)}):")
        for project in snapshot.projects:
            print(f"  - {project.name}  [{project.ownership}]")
            print(f"      {project.url}")
            print(f"      tech: {', '.join(project.technologies[:8]) or '-'}")
            if project.description:
                print(f"      {project.description[:140]}")

        matches = list(
            db.execute(
                select(CandidateStartupMatch)
                .where(CandidateStartupMatch.user_id == user.id)
                .order_by(CandidateStartupMatch.score.desc())
            ).scalars()
        )
        fits = [m for m in matches if m.startup is not None and not m.has_active_job]
        checked = [m for m in fits if m.startup.hiring_status == "NO_PUBLIC_OPENING_FOUND"]
        unchecked = [m for m in fits if m.startup.hiring_status != "NO_PUBLIC_OPENING_FOUND"]
        ordered = checked + unchecked

        print("\n" + "=" * 78)
        print(
            f"POTENTIAL-FIT STARTUPS (no advertised opening): {len(fits)} of {len(matches)} matches "
            f"({len(checked)} with a completed 'no opening' check)"
        )
        for index, match in enumerate(ordered[: args.limit], start=1):
            company = match.startup
            fresh = score_startup(snapshot, company, [], None)
            print("-" * 78)
            print(f"{index}. {company.name}  —  fit {match.score:.1f}/100 (stored) / {fresh['score']:.1f} (recomputed)")
            print(f"   hiring status : {company.hiring_status}   active postings: {match.active_job_count}")
            print(f"   website       : {company.website or '-'}")
            print(f"   builds        : {(company.product or company.description or '-')[:300]}")
            print(f"   opportunity   : {match.opportunity_type}   confidence: {match.confidence}")
            if match.subscores:
                parts = ", ".join(f"{k}={v:.2f}" for k, v in match.subscores.items())
                print(f"   sub-scores    : {parts}")
            if match.relevant_skills:
                print(f"   your skills   : {', '.join(match.relevant_skills)}")
            for project in (match.relevant_projects or [])[:3]:
                shared = ", ".join(project.get("shared_technologies") or []) or "-"
                print(f"   your project  : {project.get('name')}  ({project.get('url')})")
                print(f"     shared tech : {shared}")
                print(f"     why         : {project.get('why')}")
            for contribution in (match.potential_contributions or [])[:3]:
                print(f"   you could add : {contribution}")
            if match.potential_role:
                print(f"   plausible role: {match.potential_role}")
            for evidence in (match.supporting_evidence or [])[:3]:
                print(f"   evidence      : {evidence}")
            if fresh["score"] >= 1 and abs(fresh["score"] - match.score) >= 1:
                print("   NOTE          : stored score differs from a fresh calculation")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
