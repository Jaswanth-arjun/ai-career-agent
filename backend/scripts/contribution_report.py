"""Grounded potential-fit report: what this candidate could actually contribute.

Companies are grouped by evidence quality so a GitHub topic tag ("python") is
never presented as if it were a technology stack:

  A. researched  — homepage fetched AND a stack extracted (strongest evidence)
  B. product only — homepage fetched, description known, stack unknown
  C. metadata only — name/tags from a listing, no product evidence

Contributions are only claimed where a *specific* technology overlaps a real
repository. Generic overlaps (python, javascript, html, sql) are reported as
weak rather than sold as a fit.

Usage:
    python -m scripts.contribution_report [--limit 5] [--projects]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.timeutils import utc_or_min  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import CandidateStartupMatch, User  # noqa: E402
from app.services.matching import build_snapshot  # noqa: E402

GENERIC = {
    "python", "javascript", "typescript", "html", "css", "sql", "java",
    "rest api", "api", "web", "git", "startup", "startups", "open-source",
    "open-data", "saas", "seo", "list", "directory", "awesome-list",
}

CAPABILITY = {
    "react": "build and extend React product UI (components, state, forms) as in {project}",
    "next.js": "server-rendered Next.js pages as in {project}",
    "tailwind css": "Tailwind-based interface work, as in {project}",
    "supabase": "Supabase auth/database wiring, as in {project}",
    "firebase": "Firebase-backed features",
    "fastapi": "FastAPI service endpoints and request/response models, as in {project}",
    "flask": "Flask routes and server-side logic, as in {project}",
    "sqlalchemy": "SQLAlchemy models and queries, as in {project}",
    "pydantic": "typed schemas and validation, as in {project}",
    "websockets": "realtime/streaming update paths, as in {project}",
    "openai api": "LLM calls, prompt construction and response parsing, as in {project}",
    "anthropic": "Claude/Anthropic API integration, as in {project}",
    "spring boot": "Spring Boot services and REST controllers",
    "sql": "schema design and query work",
    "docker": "containerising services for deployment",
    "aws": "deploying on AWS primitives",
    "pytorch": "model training/inference code, as in {project}",
    "numpy": "numerical/data processing, as in {project}",
    "pandas": "data cleaning and analysis, as in {project}",
    "electron": "desktop client work, as in {project}",
    "python-telegram-bot": "chat-bot integrations, as in {project}",
    "aiohttp": "async HTTP clients/services, as in {project}",
    "twilio": "SMS/voice integrations",
    "rest api": "REST API integration work",
}


def normalise(values) -> set[str]:
    return {str(v).strip().lower() for v in values if str(v).strip()}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--projects", action="store_true")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        users = [
            u
            for u in db.execute(select(User).where(User.is_active.is_(True))).scalars()
            if u.profile is not None and u.profile.skills
        ]
        if not users:
            print("no profiled candidate found")
            return 1
        user = max(users, key=lambda u: len(u.profile.skills))
        snapshot = build_snapshot(user.profile)

        print("=" * 78)
        print(f"CANDIDATE: {user.profile.full_name} <{user.email}>")
        print(f"  {user.profile.headline or ''}")
        print(f"  location {user.profile.location or '-'} | graduation {user.profile.graduation_year} "
              f"| seniority {user.profile.seniority} | {user.profile.years_experience} yrs")
        print(f"  roles wanted: {', '.join(user.profile.preferred_roles or []) or '-'}")
        if args.projects:
            print("\nPROJECTS (evidence source for every claim below):")
            for project in snapshot.projects:
                print(f"  - {project.name}: {project.url}")
                print(f"      tech: {', '.join(project.technologies) or '-'}")
                if project.description:
                    print(f"      {project.description[:150]}")

        matches = list(
            db.execute(
                select(CandidateStartupMatch)
                .where(CandidateStartupMatch.user_id == user.id)
                .order_by(CandidateStartupMatch.score.desc())
            ).scalars()
        )
        fits = [m for m in matches if m.startup is not None and not m.has_active_job]

        def analyse(match):
            company = match.startup
            tech = normalise(company.technologies or [])
            hits = []
            for project in snapshot.projects:
                shared = normalise(project.technologies) & tech
                if shared:
                    hits.append((project, sorted(shared)))
            specific = {t for _, shared in hits for t in shared if t not in GENERIC}
            generic = {t for _, shared in hits for t in shared if t in GENERIC}
            researched = bool(company.website_verified) and bool(tech) and company.discovery_source != "github"
            return {
                "match": match,
                "company": company,
                "hits": hits,
                "specific": specific,
                "generic": generic,
                "researched": researched,
            }

        analysed = [analyse(m) for m in fits]
        group_a = [a for a in analysed if a["researched"] and a["specific"]]
        group_a.sort(key=lambda a: (len(a["specific"]), a["match"].score), reverse=True)
        weak = [a for a in analysed if a not in group_a]
        weak.sort(key=lambda a: (len(a["specific"]) + len(a["generic"]), a["match"].score), reverse=True)

        print(
            f"\n{len(fits)} companies match the profile with NO advertised opening.\n"
            f"  {len(group_a)} have researched product/stack evidence with a specific overlap\n"
            f"  {len(weak)} rely on topic tags or have no stack evidence (not claimed below)"
        )

        for index, item in enumerate(group_a[: args.limit], start=1):
            company = item["company"]
            match = item["match"]
            print("\n" + "=" * 78)
            print(f"{index}. {company.name}   fit {match.score:.1f}/100   [{company.hiring_status}]")
            print(f"   website   : {company.website}")
            print(f"   builds    : {(company.product or company.description or '-')[:300]}")
            print(f"   their stack (researched): {', '.join(sorted(item['specific'] | item['generic']))}")
            print(f"   confident overlap: {', '.join(sorted(item['specific']))}")
            for project, shared in item["hits"]:
                specific = [t for t in shared if t not in GENERIC]
                if not specific:
                    continue
                print(f"   via {project.name}: {project.url}")
                for tech in specific:
                    sentence = CAPABILITY.get(tech)
                    if sentence:
                        print(f"     - {sentence.format(project=project.name)}")
            if item["generic"]:
                print(f"   weaker overlap: {', '.join(sorted(item['generic']))} (generic — not a differentiator)")
            print(f"   vacancy   : none advertised; this is a potential fit, not a hiring claim")

        print("\n" + "=" * 78)
        print("WEAKER (topic tags only or no stack evidence) — no contribution claimed:")
        for item in weak[:10]:
            company = item["company"]
            tags = ", ".join(sorted(item["specific"] | item["generic"])) or "none"
            print(
                f"  {company.name:<26} fit {item['match'].score:>5.1f}  "
                f"matched={tags:<28} {company.hiring_status}"
            )
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
