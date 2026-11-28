"""Re-apply fresher relevance rules to existing job matches without re-embedding."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import CandidateJobMatch, User
from app.services.job_relevance import analyze_job, apply_relevance_penalty, job_quality_tier
from app.services.matching import (
    _job_location_eligible,
    _role_family_supported,
    build_snapshot,
)


def main() -> None:
    db = SessionLocal()
    try:
        user = db.execute(
            select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())
        ).scalars().first()
        if not user or not user.profile:
            print(json.dumps({"ok": False, "reason": "no profile"}))
            return
        snapshot = build_snapshot(user.profile)
        rows = list(
            db.execute(
                select(CandidateJobMatch).where(CandidateJobMatch.user_id == user.id)
            ).scalars()
        )
        counts: dict[str, int] = {}
        for match in rows:
            job = match.job
            if job is None:
                continue
            relevance = analyze_job(
                job,
                graduation_year=snapshot.graduation_year,
                years_experience=snapshot.years_experience,
                preferred_locations=snapshot.preferred_locations,
            )
            matched = list(match.matched_skills or [])
            projects = list(match.relevant_projects or [])
            direct_project = any(
                p.get("shared_technologies") or p.get("shared_families") for p in projects
            )
            if relevance["recommendation_status"] == "recommended":
                if not matched and not direct_project:
                    relevance["recommendation_status"] = "caution"
                    relevance["recommendation_reasons"].append(
                        "Caution: no direct skill or verified-project evidence for this role."
                    )
                if not _role_family_supported(snapshot, relevance["role_family"], matched, projects):
                    relevance["recommendation_status"] = "caution"
                    relevance["recommendation_reasons"].append(
                        f"Caution: no direct {relevance['role_family']} skill or project evidence for this role."
                    )
            location_eligible = _job_location_eligible(snapshot.preferred_locations, job)
            if not location_eligible:
                relevance["recommendation_reasons"].append(
                    "Location warning: not in the candidate's preferred locations; relocation/remote discussion required."
                )
            base_score = float(match.score or 0.0)
            if relevance["recommendation_status"] == "rejected":
                score = min(base_score, 20.0)
            elif relevance["recommendation_status"] == "caution":
                score = round(base_score * 0.8, 1)
            else:
                score = base_score
            match.score = score
            match.recommendation_status = relevance["recommendation_status"]
            match.quality_tier = job_quality_tier(score, relevance["recommendation_status"])
            match.rejection_reasons = relevance["rejection_reasons"]
            match.recommendation_reasons = relevance["recommendation_reasons"]
            match.seniority_level = relevance["seniority_level"]
            match.role_family = relevance["role_family"]
            match.required_experience_years = relevance["required_experience_years"]
            match.is_technical = relevance["is_technical"]
            match.is_fresher_friendly = relevance["is_fresher_friendly"]
            match.graduation_eligible = relevance["graduation_eligible"]
            match.location_eligible = location_eligible
            match.employment_category = relevance["employment_category"]
            counts[match.recommendation_status] = counts.get(match.recommendation_status, 0) + 1
        db.commit()
        print(json.dumps({"ok": True, "matches": len(rows), "counts": counts}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
