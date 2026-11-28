"""Generate founder-outreach drafts for the top potential-fit matches with founders.

This does not approve or send anything.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import CandidateStartupMatch, User
from app.services.emails import generate_email


def main() -> None:
    db = SessionLocal()
    try:
        user = db.execute(select(User).where(User.email.like("smoke.%")).order_by(User.created_at.desc())).scalars().first()
        if not user:
            print(json.dumps({"error": "no smoke user"}))
            return
        matches = list(
            db.execute(
                select(CandidateStartupMatch)
                .where(
                    CandidateStartupMatch.user_id == user.id,
                    CandidateStartupMatch.opportunity_type == "potential_fit",
                )
                .order_by(CandidateStartupMatch.score.desc())
            ).scalars()
        )
        selected = [
            m
            for m in matches
            if m.startup
            and m.startup.website
            and m.startup.founders
        ][:5]

        output = []
        for match in selected:
            company = match.startup
            founder = sorted(company.founders, key=lambda f: (f.seniority_rank, f.name))[0]
            draft = generate_email(
                db,
                user,
                company.id,
                founder_id=founder.id,
                mode="founder_outreach",
            )
            db.commit()
            output.append(
                {
                    "startup": company.name,
                    "score": match.score,
                    "website": company.website,
                    "hiring_status": company.hiring_status,
                    "opportunity_type": match.opportunity_type,
                    "relevant_projects": match.relevant_projects,
                    "potential_contributions": match.potential_contributions,
                    "supporting_evidence": match.supporting_evidence,
                    "explanation": match.explanation,
                    "founders": [
                        {
                            "name": f.name,
                            "designation": f.designation,
                            "email_status": f.email_verification_status,
                            "public_email": f.public_email,
                            "source_urls": f.source_urls,
                            "research_notes": f.research_notes,
                        }
                        for f in sorted(company.founders, key=lambda f: f.seniority_rank)
                    ],
                    "email_draft": {
                        "id": draft.id,
                        "status": draft.status,
                        "recipient_email": draft.recipient_email,
                        "recipient_name": draft.recipient_name,
                        "subject": draft.subject,
                        "body": draft.body,
                        "personalization_rationale": draft.personalization_rationale,
                        "evidence_used": draft.evidence_used,
                        "repository_links": draft.repository_links,
                        "ai_mode": draft.ai_mode,
                    },
                }
            )
        print(json.dumps(output, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
