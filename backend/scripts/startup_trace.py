"""Print the complete live execution trace for one startup.

Only reads existing database rows — no fixtures, no factories, no inserts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import (
    DiscoveryRun,
    Founder,
    FounderContact,
    Job,
    StartupCompany,
    StartupProduct,
    StartupSource,
    StartupTechnology,
)


def iso(value):
    return value.isoformat() if value else None


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "Ailit"
    db = SessionLocal()
    try:
        company = db.execute(
            select(StartupCompany).where(StartupCompany.name == name)
        ).scalars().first()
        if company is None:
            print(json.dumps({"error": f"{name} not found"}))
            return

        out: dict = {}
        out["company"] = {
            "id": company.id,
            "name": company.name,
            "slug": company.slug,
            "website": company.website,
            "domain": company.domain,
            "industry": company.industry,
            "description": company.description,
            "product": company.product,
            "target_market": company.target_market,
            "location": company.location,
            "company_stage": company.company_stage,
            "company_size": company.company_size,
            "technologies": company.technologies,
            "careers_url": company.careers_url,
            "ats_type": company.ats_type,
            "ats_token": company.ats_token,
            "source_urls": company.source_urls,
            "discovery_source": company.discovery_source,
            "verification_status": company.verification_status,
            "website_verified": company.website_verified,
            "hiring_status": company.hiring_status,
            "last_job_check_at": iso(company.last_job_check_at),
            "opening_checks": company.opening_checks,
            "founder_discovery_status": company.founder_discovery_status,
            "founder_checked_at": iso(company.founder_checked_at),
            "founder_checked_urls": company.founder_checked_urls,
            "last_researched_at": iso(company.last_researched_at),
            "research_attempts": company.research_attempts,
            "created_at": iso(company.created_at),
            "updated_at": iso(company.updated_at),
            "raw_data": company.raw_data,
            "verification_notes": company.verification_notes,
        }

        out["sources"] = [
            {
                "id": s.id,
                "source_type": s.source_type,
                "url": s.url,
                "title": s.title,
                "retrieved_at": iso(s.retrieved_at),
                "verified": s.verified,
                "content_hash": s.content_hash,
                "raw_excerpt": s.raw_excerpt,
                "created_at": iso(s.created_at),
            }
            for s in db.execute(
                select(StartupSource).where(StartupSource.startup_id == company.id)
            ).scalars()
        ]

        out["products"] = [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "url": p.url,
                "source_url": p.source_url,
                "created_at": iso(p.created_at),
            }
            for p in db.execute(
                select(StartupProduct).where(StartupProduct.startup_id == company.id)
            ).scalars()
        ]

        out["technologies"] = [
            {
                "id": t.id,
                "name": t.name,
                "category": t.category,
                "evidence_url": t.evidence_url,
                "confidence": t.confidence,
                "created_at": iso(t.created_at),
            }
            for t in db.execute(
                select(StartupTechnology).where(StartupTechnology.startup_id == company.id)
            ).scalars()
        ]

        founders = list(
            db.execute(
                select(Founder)
                .where(Founder.startup_id == company.id)
                .order_by(Founder.seniority_rank, Founder.name)
            ).scalars()
        )
        out["founders"] = []
        for f in founders:
            contacts = list(
                db.execute(
                    select(FounderContact).where(FounderContact.founder_id == f.id)
                ).scalars()
            )
            out["founders"].append(
                {
                    "id": f.id,
                    "name": f.name,
                    "name_normalized": f.name_normalized,
                    "designation": f.designation,
                    "company": f.company,
                    "seniority_rank": f.seniority_rank,
                    "public_profile_url": f.public_profile_url,
                    "public_email": f.public_email,
                    "email_verification_status": f.email_verification_status,
                    "email_source": f.email_source,
                    "unverified_email": f.unverified_email,
                    "contact_status": f.contact_status,
                    "contact_page_url": f.contact_page_url,
                    "contact_form_url": f.contact_form_url,
                    "source_urls": f.source_urls,
                    "research_notes": f.research_notes,
                    "verified": f.verified,
                    "verification_status": f.verification_status,
                    "official_website": f.official_website,
                    "evidence_url": f.evidence_url,
                    "evidence_excerpt": f.evidence_excerpt,
                    "discovered_at": iso(f.discovered_at),
                    "last_verified_at": iso(f.last_verified_at),
                    "created_at": iso(f.created_at),
                    "updated_at": iso(f.updated_at),
                    "contacts": [
                        {
                            "id": c.id,
                            "contact_type": c.contact_type,
                            "value": c.value,
                            "verification_status": c.verification_status,
                            "source_url": c.source_url,
                            "is_public": c.is_public,
                            "created_at": iso(c.created_at),
                        }
                        for c in contacts
                    ],
                }
            )

        out["jobs"] = [
            {
                "id": j.id,
                "job_title": j.job_title,
                "company_name": j.company_name,
                "location": j.location,
                "is_remote": j.is_remote,
                "employment_type": j.employment_type,
                "experience_required": j.experience_required,
                "status": j.status,
                "is_active": j.is_active,
                "source": j.source,
                "source_url": j.source_url,
                "application_url": j.application_url,
                "posted_at": iso(j.posted_at),
                "last_verified_at": iso(j.last_verified_at),
                "created_at": iso(j.created_at),
            }
            for j in db.execute(select(Job).where(Job.startup_id == company.id)).scalars()
        ]

        # Discovery runs around the company creation time.
        out["discovery_runs"] = []
        for run in db.execute(
            select(DiscoveryRun).order_by(DiscoveryRun.started_at.desc()).limit(12)
        ).scalars():
            summary = run.source_summary or []
            mentioned = any(
                isinstance(item, dict)
                and (
                    "ailit" in json.dumps(item).lower()
                )
                for item in summary
            )
            out["discovery_runs"].append(
                {
                    "id": run.id,
                    "run_type": run.run_type,
                    "status": run.status,
                    "triggered_by": run.triggered_by,
                    "started_at": iso(run.started_at),
                    "finished_at": iso(run.finished_at),
                    "duration_seconds": run.duration_seconds,
                    "sources_checked": run.sources_checked,
                    "sources_failed": run.sources_failed,
                    "companies_created": run.companies_created,
                    "companies_updated": run.companies_updated,
                    "jobs_created": run.jobs_created,
                    "jobs_updated": run.jobs_updated,
                    "mentions_ailit": mentioned,
                    "source_summary": summary,
                    "errors": run.errors,
                }
            )

        print(json.dumps(out, indent=2, default=str))
    finally:
        db.close()


if __name__ == "__main__":
    main()
