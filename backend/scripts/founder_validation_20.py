"""Live 20-startup founder-discovery validation.

What this script does
---------------------
1. Selects 20 startups deterministically from the live database (rule below),
   excluding Ailit and the seven startups used by the earlier 7-case run so the
   result is independent of that sample.
2. Runs the *production* founder-discovery service
   (``app.services.founders.discover_founders``) twice against live HTTP
   sources, committing each company between calls.
3. Snapshots the database before/after each pass and records provider usage
   deltas, HTTP statuses, evidence URLs/excerpts and insert-vs-update outcomes.
4. Re-opens a fresh session at the end and re-reads every founder row by ID to
   prove the records are persisted, not in-memory objects.

Selection rule (fixed before any pipeline call, not outcome-based)
------------------------------------------------------------------
* eligible = active companies with a real company website whose domain is not a
  job board / launch listing; Ailit and the previous seven cases excluded;
* fixed source quotas: yc_directory 15, github 3, product_hunt 1, arbeitnow 1;
* inside a source, companies are bucketed by industry, ordered by the MD5 of
  their UUID (reproducible, unbiased), and picked round-robin across industry
  buckets so the sample spans industries.

Only startup *names* are selected by this script. Founder names, designations,
profile URLs and emails are produced by the pipeline from fetched pages. No
factory, fixture, seed row or mocked HTTP response is imported.

Usage:
    python -m scripts.founder_validation_20
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Founder, StartupCompany, StartupSource
from app.services.ai.provider import ai_call_stats, reset_ai_call_stats
from app.services.founders import discover_founders
from app.services.research import _is_listing_domain
from app.services.text import domain_from_url

OUT_JSON = Path(__file__).resolve().parents[1] / "evidence" / "founder_validation_20.json"

EXCLUDED = {
    "ailit",
    "aiprise",
    "quivly ai",
    "airmyne",
    "airmada",
    "airfordable",
    "adalat ai",
    "aipmandy",
}

QUOTAS: list[tuple[str, int]] = [
    ("yc_directory", 15),
    ("github", 3),
    ("product_hunt", 1),
    ("arbeitnow", 1),
]

REQUIRES_WEBSITE = {"yc_directory", "github"}


def iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def select_startups(db) -> list[dict[str, Any]]:
    """Deterministic, outcome-independent selection of 20 live startups."""
    chosen: list[StartupCompany] = []
    chosen_names: set[str] = set()
    plan: list[dict[str, Any]] = []

    for source, quota in QUOTAS:
        rows = list(
            db.execute(
                select(StartupCompany)
                .where(
                    StartupCompany.discovery_source == source,
                    StartupCompany.is_active.is_(True),
                )
                .order_by(StartupCompany.name)
            ).scalars()
        )
        rows = [r for r in rows if r.name.strip().lower() not in EXCLUDED]
        if source in REQUIRES_WEBSITE:
            rows = [
                r
                for r in rows
                if (r.website or "").strip()
                and not _is_listing_domain(domain_from_url(r.website))
            ]

        buckets: dict[str, list[StartupCompany]] = {}
        for r in rows:
            key = (r.industry or "unspecified").strip().lower() or "unspecified"
            buckets.setdefault(key, []).append(r)
        for key in buckets:
            buckets[key].sort(key=lambda r: hashlib.md5(r.id.encode("utf-8")).hexdigest())
        order = sorted(buckets)

        picked: list[StartupCompany] = []
        while len(picked) < quota and any(buckets[k] for k in order):
            for key in order:
                if len(picked) >= quota:
                    break
                if buckets[key]:
                    candidate = buckets[key].pop(0)
                    if candidate.name.strip().lower() in chosen_names:
                        continue
                    picked.append(candidate)
        chosen.extend(picked)
        chosen_names.update(p.name.strip().lower() for p in picked)
        plan.append(
            {
                "source": source,
                "quota": quota,
                "eligible_pool": len(rows),
                "industries_in_pool": len(buckets),
                "selected": [p.name for p in picked],
            }
        )

    return [{"company": c, "selection_plan": plan} for c in chosen]


def founder_snapshot(f: Founder) -> dict[str, Any]:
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
        "public_profile_url": f.public_profile_url or "",
        "public_email": f.public_email or "",
        "unverified_email": f.unverified_email or "",
        "email_source": f.email_source or "",
        "evidence_url": f.evidence_url or "",
        "evidence_excerpt": f.evidence_excerpt or "",
        "extraction_method": f.extraction_method or "",
        "research_notes": f.research_notes or "",
        "source_urls": list(f.source_urls or []),
        "contact_page_url": f.contact_page_url or "",
        "contact_form_url": f.contact_form_url or "",
        "discovered_at": iso(f.discovered_at),
        "last_verified_at": iso(f.last_verified_at),
        "created_at": iso(f.created_at),
        "updated_at": iso(f.updated_at),
    }


def company_snapshot(c: StartupCompany) -> dict[str, Any]:
    return {
        "id": c.id,
        "name": c.name,
        "website": c.website or "",
        "industry": c.industry or "",
        "discovery_source": c.discovery_source or "",
        "source_urls": list(c.source_urls or []),
        "founder_discovery_status": c.founder_discovery_status or "",
        "founder_extraction_method": c.founder_extraction_method or "",
        "founder_checked_at": iso(c.founder_checked_at),
        "founder_checked_urls": list(c.founder_checked_urls or []),
        "founder_fetch_log": list(c.founder_fetch_log or []),
        "verification_notes": (c.verification_notes or "")[-600:],
        "founders": [founder_snapshot(f) for f in c.founders],
    }


def source_rows(db, startup_id: str) -> list[dict[str, Any]]:
    rows = list(
        db.execute(
            select(StartupSource).where(StartupSource.startup_id == startup_id)
        ).scalars()
    )
    return [
        {
            "id": s.id,
            "source_type": s.source_type,
            "url": s.url,
            "title": s.title,
            "retrieved_at": iso(s.retrieved_at),
            "verified": s.verified,
            "raw_excerpt": (s.raw_excerpt or "")[:400],
        }
        for s in rows
    ]


def reload(db, startup_id: str) -> StartupCompany:
    db.expire_all()
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise RuntimeError(f"company disappeared: {startup_id}")
    return company


def provider_delta(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    return {key: after.get(key, 0) - before.get(key, 0) for key in after}


def diff_pass(
    before: dict[str, Any],
    after: dict[str, Any],
    result: dict[str, Any],
) -> dict[str, Any]:
    before_ids = {f["id"]: f for f in before["founders"]}
    after_ids = {f["id"]: f for f in after["founders"]}
    return {
        "created_names": sorted(
            f["name"] for fid, f in after_ids.items() if fid not in before_ids
        ),
        "updated_names": sorted(
            f["name"] for fid, f in after_ids.items() if fid in before_ids
        ),
        "deleted_names": sorted(
            f["name"] for fid, f in before_ids.items() if fid not in after_ids
        ),
        "created_ids": sorted(fid for fid in after_ids if fid not in before_ids),
        "deleted_ids": sorted(fid for fid in before_ids if fid not in after_ids),
        "id_set_stable": set(before_ids) == set(after_ids),
        "reported_created": result.get("created"),
        "reported_updated": result.get("updated"),
    }


def run_pass(
    db,
    company: StartupCompany,
    pass_no: int,
    log: list[str],
) -> dict[str, Any]:
    company_id = company.id
    before = company_snapshot(reload(db, company_id))
    stats_before = ai_call_stats()
    started = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    error = ""
    result: dict[str, Any] = {}
    try:
        result = discover_founders(db, company, force=True)
        db.commit()
    except Exception as exc:  # noqa: BLE001 - a per-company failure must not abort the run
        db.rollback()
        error = f"{type(exc).__name__}: {exc}"
        log.append(f"    ERROR pass {pass_no}: {error}")
        traceback.print_exc()
    duration_ms = int((time.perf_counter() - t0) * 1000)
    finished = datetime.now(timezone.utc)
    after = company_snapshot(reload(db, company_id))
    delta = provider_delta(stats_before, ai_call_stats())
    outcome = diff_pass(before, after, result or {})
    log.append(
        f"    pass {pass_no}: status={after['founder_discovery_status']} "
        f"founders={len(after['founders'])} created={outcome['reported_created']} "
        f"updated={outcome['reported_updated']} pages={len(after['founder_checked_urls'])} "
        f"fetches={len(after['founder_fetch_log'])} llm_calls={delta.get('chat_attempts', 0)} "
        f"fallbacks={delta.get('structured_fallback', 0)} {duration_ms} ms"
    )
    return {
        "pass": pass_no,
        "started_at": iso(started),
        "finished_at": iso(finished),
        "duration_ms": duration_ms,
        "error": error,
        "result": {
            key: result.get(key)
            for key in (
                "ok",
                "cached",
                "status",
                "created",
                "updated",
                "founders",
                "pages",
                "extraction_method",
                "ai_mode",
                "reason",
                "diagnostics",
            )
        },
        "outcome": outcome,
        "provider_delta": delta,
        "before": before,
        "after": after,
    }


def verify_persistence(db, expected: list[dict[str, Any]]) -> dict[str, Any]:
    """Re-read every founder row through a fresh session to prove persistence."""
    ids = [f["id"] for row in expected for f in row["final"]["founders"]]
    if not ids:
        return {"checked": 0, "found": 0, "missing": [], "details": []}
    rows = list(db.execute(select(Founder).where(Founder.id.in_(ids))).scalars())
    found_ids = {r.id for r in rows}
    return {
        "checked": len(ids),
        "found": len(found_ids),
        "missing": sorted(set(ids) - found_ids),
        "details": [
            {
                "id": r.id,
                "name": r.name,
                "startup_id": r.startup_id,
                "identity": r.verification_status,
                "contact_status": r.contact_status,
                "evidence_url": r.evidence_url,
                "last_verified_at": iso(r.last_verified_at),
                "created_at": iso(r.created_at),
                "updated_at": iso(r.updated_at),
            }
            for r in rows
        ],
    }


def checkpoint(
    run_id: str,
    started_at: datetime,
    selection_plan: list[dict[str, Any]],
    results: list[dict[str, Any]],
    *,
    provider_usage: dict[str, int],
    log: list[str],
    persistence: dict[str, Any] | None,
    complete: bool,
) -> dict[str, Any]:
    """Write the evidence file, complete or partial, so a crash loses nothing."""
    now = datetime.now(timezone.utc)
    payload = {
        "run_id": run_id,
        "started_at": iso(started_at),
        "finished_at": iso(now) if complete else None,
        "duration_seconds": round((now - started_at).total_seconds(), 1),
        "complete": complete,
        "provider": {
            "name": settings.ai_provider,
            "model": settings.ai_model,
            "embeddings": settings.ai_embeddings_mode,
            "database": settings.database_url.split("://")[0],
        },
        "selection": {
            "rule": (
                "active + real company website (for yc_directory/github), exclude Ailit and the "
                "previous seven cases, fixed source quotas, industry-bucketed round-robin ordered "
                "by MD5(company UUID)"
            ),
            "quotas": [{"source": s, "quota": q} for s, q in QUOTAS],
            "plan": selection_plan,
        },
        "provider_usage_total": provider_usage,
        "persistence_check": persistence or {},
        "startups": results,
        "execution_log": list(log),
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return payload


def main() -> None:
    if "--select-only" in sys.argv:
        db = SessionLocal()
        try:
            selected = select_startups(db)
            for entry in selected:
                c = entry["company"]
                print(
                    f"{c.discovery_source:14} | {str(c.industry)[:30]:30} | {c.name[:36]:36} | "
                    f"{c.website or '(no website)'}"
                )
            print(f"total={len(selected)}")
            for entry in selected[0]["selection_plan"] if selected else []:
                print(f"  {entry['source']}: {entry['eligible_pool']} eligible -> {entry['selected']}")
        finally:
            db.close()
        return

    run_id = str(uuid.uuid4())
    started_at = datetime.now(timezone.utc)
    reset_ai_call_stats()
    log: list[str] = []
    log.append(f"run_id={run_id}")
    log.append(f"started_at={started_at.isoformat()}")
    log.append(
        f"provider={settings.ai_provider} model={settings.ai_model} "
        f"embeddings={settings.ai_embeddings_mode} db={settings.database_url.split('://')[0]}"
    )

    db = SessionLocal()
    results: list[dict[str, Any]] = []
    selection_plan: list[dict[str, Any]] = []
    persistence: dict[str, Any] = {
        "checked": 0,
        "found": 0,
        "missing": [],
        "details": [],
    }
    try:
        selected = select_startups(db)
        selection_plan = selected[0]["selection_plan"] if selected else []
        log.append(f"selected {len(selected)} startups")
        for entry in selection_plan:
            log.append(
                f"  {entry['source']}: quota={entry['quota']} pool={entry['eligible_pool']} "
                f"-> {', '.join(entry['selected'])}"
            )

        for index, entry in enumerate(selected, start=1):
            company = entry["company"]
            log.append(
                f"[{index:02d}] {company.name} ({company.id}) source={company.discovery_source} "
                f"website={company.website or '(none)'}"
            )
            row: dict[str, Any] = {
                "seq": index,
                "name": company.name,
                "id": company.id,
                "website": company.website or "",
                "industry": company.industry or "",
                "discovery_source": company.discovery_source or "",
                "source_rows": source_rows(db, company.id),
                "researchable_website": bool(company.website),
            }
            row["pass1"] = run_pass(db, company, 1, log)
            company = reload(db, company.id)
            row["pass2"] = run_pass(db, company, 2, log)
            company = reload(db, company.id)
            row["final"] = company_snapshot(company)
            results.append(row)
            # Checkpoint after every startup: a crash must never discard evidence
            # that was already produced by live pipeline calls.
            checkpoint(
                run_id,
                started_at,
                selection_plan,
                results,
                provider_usage=ai_call_stats(),
                log=log,
                persistence=None,
                complete=False,
            )
    finally:
        db.close()

    # Fresh session: prove the rows survive a new unit of work.
    check_db = SessionLocal()
    try:
        persistence = verify_persistence(check_db, results)
    finally:
        check_db.close()
    log.append(
        f"persistence check: {persistence['found']}/{persistence['checked']} founder rows re-read by ID "
        f"in a new session"
    )

    finished_at = datetime.now(timezone.utc)
    payload = checkpoint(
        run_id,
        started_at,
        selection_plan,
        results,
        provider_usage=ai_call_stats(),
        log=log,
        persistence=persistence,
        complete=True,
    )
    print("\n".join(log))
    print(f"\nwrote {OUT_JSON}")
    print(f"total provider usage: {json.dumps(ai_call_stats())}")
    return payload


if __name__ == "__main__":
    main()
