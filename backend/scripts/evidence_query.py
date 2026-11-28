"""Print evidence for the live discovery/matching state (read-only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import CandidateStartupMatch, Job, StartupCompany, User
from app.services.serializers import job_out, startup_match_out, startup_out


def _iso(dt):
    return dt.isoformat() if dt else None


def main() -> None:
    db = SessionLocal()
    try:
        active = []
        for company in db.execute(
            select(StartupCompany).where(StartupCompany.hiring_status == "ACTIVE_JOB_FOUND")
        ).scalars():
            jobs = [
                j
                for j in company.jobs
                if j.is_active and j.status == "verified_active" and j.source in {"greenhouse", "lever", "ashby"}
            ]
            if not jobs:
                continue
            job = sorted(jobs, key=lambda j: j.last_verified_at or j.created_at, reverse=True)[0]
            active.append(
                {
                    "company": company.name,
                    "company_website": company.website,
                    "verification_status": company.verification_status,
                    "hiring_status": company.hiring_status,
                    "discovery_source": company.discovery_source,
                    "company_source_urls": company.source_urls,
                    "discovered_at": _iso(company.created_at),
                    "job_title": job.job_title,
                    "job_source": job.source,
                    "job_source_url": job.source_url,
                    "application_url": job.application_url,
                    "verified_at": _iso(job.last_verified_at),
                    "verification_method": job.verification_method,
                }
            )
        active = active[:5]

        no_public = []
        for company in db.execute(
            select(StartupCompany).where(StartupCompany.hiring_status == "NO_PUBLIC_OPENING_FOUND")
        ).scalars():
            no_public.append(
                {
                    "company": company.name,
                    "website": company.website,
                    "domain": company.domain,
                    "discovery_source": company.discovery_source,
                    "source_urls": company.source_urls,
                    "verification_status": company.verification_status,
                    "website_verified": company.website_verified,
                    "last_job_check_at": _iso(company.last_job_check_at),
                    "verification_notes": company.verification_notes,
                    "description": (company.description or "")[:240],
                }
            )
        no_public = no_public[:5]

        recent = []
        for company in db.execute(
            select(StartupCompany).order_by(StartupCompany.created_at.desc()).limit(15)
        ).scalars():
            recent.append(
                {
                    "company": company.name,
                    "source": company.discovery_source,
                    "source_urls": (company.source_urls or [])[:3],
                    "discovered_at": _iso(company.created_at),
                    "hiring_status": company.hiring_status,
                }
            )

        user = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
        hidden = []
        if user:
            rows = list(
                db.execute(
                    select(CandidateStartupMatch)
                    .where(
                        CandidateStartupMatch.user_id == user.id,
                        CandidateStartupMatch.opportunity_type == "potential_fit",
                    )
                    .order_by(CandidateStartupMatch.score.desc())
                    .limit(10)
                ).scalars()
            )
            for m in rows:
                data = startup_match_out(m)
                hidden.append(
                    {
                        "startup": data.get("startup", {}).get("name"),
                        "startup_id": m.startup_id,
                        "score": m.score,
                        "potential_role": m.potential_role,
                        "relevant_skills": m.relevant_skills,
                        "relevant_projects": m.relevant_projects,
                        "potential_contributions": m.potential_contributions,
                        "supporting_evidence": m.supporting_evidence,
                        "explanation": m.explanation,
                        "hiring_status": data.get("startup", {}).get("hiring_status"),
                        "website": data.get("startup", {}).get("website"),
                        "source_urls": data.get("startup", {}).get("source_urls"),
                    }
                )

        # The top startup matches overall, for the founder/email pass.
        top_matches = []
        if user:
            rows = list(
                db.execute(
                    select(CandidateStartupMatch)
                    .where(CandidateStartupMatch.user_id == user.id)
                    .order_by(CandidateStartupMatch.score.desc())
                    .limit(10)
                ).scalars()
            )
            for m in rows:
                top_matches.append(
                    {
                        "startup_id": m.startup_id,
                        "startup": m.startup.name if m.startup else None,
                        "score": m.score,
                        "opportunity_type": m.opportunity_type,
                        "website": m.startup.website if m.startup else None,
                        "hiring_status": m.startup.hiring_status if m.startup else None,
                        "founder_count": len(m.startup.founders) if m.startup else 0,
                    }
                )

        print(
            json.dumps(
                {
                    "smoke_user": {"email": user.email if user else None, "id": user.id if user else None},
                    "active_job_examples": active,
                    "no_public_opening_examples": no_public,
                    "recent_discoveries": recent,
                    "hidden_opportunities": hidden,
                    "top_matches": top_matches,
                },
                indent=2,
            )
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
