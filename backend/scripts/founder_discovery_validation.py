"""Execute the multi-startup founder-discovery validation against live sources.

The harness supplies only *startup names* for case selection. Every founder
name, designation, profile URL and email is produced by the pipeline from live
company/registry pages. No factories, fixtures, seed rows or mocked responses
are imported.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Founder, StartupCompany, StartupSource
from app.services.founders import discover_founders

CASES = [
    (1, "Clear About/Team page listing multiple co-founders", "AiPrise"),
    (2, "Founders listed on the YC profile but not the website", "Quivly AI"),
    (3, "Team page with founders, engineers, advisors and investors", "AirMyne"),
    (4, "No publicly identifiable founders", "AIPMAndy"),
    (5, "Website inaccessible or returns an error", "Airmada"),
    (6, "Existing founder record that needs re-verification", "Airfordable"),
    (7, "Public founder profile links but no public email", "Adalat AI"),
]

BASE = Path(r"D:\temp")
SURVEY = BASE / "company_survey.json"
OUT = BASE / "founder_validation.json"


def iso(value):
    return value.isoformat() if value else None


def founder_snapshot(f: Founder) -> dict:
    return {
        "id": f.id,
        "name": f.name,
        "designation": f.designation,
        "seniority_rank": f.seniority_rank,
        "identity_verification_status": f.verification_status,
        "designation_verification_status": f.designation_verification_status,
        "profile_verification_status": f.profile_verification_status,
        "email_verification_status": f.email_verification_status,
        "contact_status": f.contact_status,
        "public_profile_url": f.public_profile_url,
        "public_email": f.public_email,
        "unverified_email": f.unverified_email,
        "email_source": f.email_source,
        "evidence_url": f.evidence_url,
        "evidence_excerpt": f.evidence_excerpt,
        "extraction_method": f.extraction_method,
        "source_urls": f.source_urls or [],
        "research_notes": f.research_notes,
        "discovered_at": iso(f.discovered_at),
        "last_verified_at": iso(f.last_verified_at),
        "created_at": iso(f.created_at),
        "updated_at": iso(f.updated_at),
    }


def company_snapshot(c: StartupCompany) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "website": c.website,
        "discovery_source": c.discovery_source,
        "source_urls": c.source_urls or [],
        "founder_discovery_status": c.founder_discovery_status,
        "founder_extraction_method": c.founder_extraction_method,
        "founder_checked_at": iso(c.founder_checked_at),
        "founder_checked_urls": c.founder_checked_urls or [],
        "founder_fetch_log": c.founder_fetch_log or [],
        "founders": [founder_snapshot(f) for f in c.founders],
    }


def load_company(db, name: str) -> StartupCompany:
    company = db.execute(
        select(StartupCompany).where(StartupCompany.name == name)
    ).scalars().first()
    if company is None:
        raise SystemExit(f"startup not in live DB: {name}")
    return company


def main() -> None:
    baseline = {}
    if SURVEY.exists():
        baseline = {row["name"]: row for row in json.loads(SURVEY.read_text(encoding="utf-8"))}

    db = SessionLocal()
    results = []
    try:
        for case_no, label, name in CASES:
            company = load_company(db, name)
            before = company_snapshot(company)
            source_rows = list(
                db.execute(
                    select(StartupSource).where(StartupSource.startup_id == company.id)
                ).scalars()
            )
            started = datetime.now(timezone.utc)
            result = discover_founders(db, company, force=True)
            db.commit()
            db.expire_all()
            company = load_company(db, name)
            after = company_snapshot(company)

            before_ids = {f["id"] for f in before["founders"]}
            after_ids = {f["id"] for f in after["founders"]}
            deleted = [f for f in before["founders"] if f["id"] not in after_ids]
            created = [f for f in after["founders"] if f["id"] not in before_ids]

            dedup = None
            if case_no in (1, 5):
                ids_before_second = {f.id for f in company.founders}
                second = discover_founders(db, company, force=True)
                db.commit()
                db.expire_all()
                company = load_company(db, name)
                ids_after_second = {f.id for f in company.founders}
                dedup = {
                    "created": second.get("created"),
                    "updated": second.get("updated"),
                    "same_ids": ids_before_second == ids_after_second,
                    "id_count_before": len(ids_before_second),
                    "id_count_after": len(ids_after_second),
                }
                after = company_snapshot(company)

            base = baseline.get(name) or {}
            results.append(
                {
                    "case": case_no,
                    "label": label,
                    "startup": name,
                    "started_at": iso(started),
                    "sources": [
                        {
                            "id": s.id,
                            "source_type": s.source_type,
                            "url": s.url,
                            "title": s.title,
                            "retrieved_at": iso(s.retrieved_at),
                            "verified": s.verified,
                            "raw_excerpt": s.raw_excerpt[:600],
                        }
                        for s in source_rows
                    ],
                    "before": before,
                    "result": {
                        k: result.get(k)
                        for k in (
                            "ok", "status", "created", "updated", "founders",
                            "pages", "extraction_method", "reason",
                        )
                    },
                    "created": created,
                    "deleted": deleted,
                    "dedup": dedup,
                    "after": after,
                    "baseline_before_validation": {
                        "founder_status": base.get("founder_status"),
                        "n_founders": base.get("n_founders"),
                        "founder_names": [f["name"] for f in base.get("founders", [])],
                    },
                }
            )
    finally:
        db.close()

    OUT.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(json.dumps(
        [
            {
                "case": r["case"],
                "startup": r["startup"],
                "result": r["result"],
                "created": [f["name"] for f in r["created"]],
                "deleted": [f["name"] for f in r["deleted"]],
                "dedup": r["dedup"],
            }
            for r in results
        ],
        indent=2,
        default=str,
    ))
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()
