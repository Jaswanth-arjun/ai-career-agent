from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import Pagination, get_current_user, pagination
from app.db.session import get_db
from app.models import (
    CandidateStartupMatch,
    DismissedMatch,
    Job,
    SavedStartup,
    StartupCompany,
    User,
)
from app.schemas.requests import ManualStartupRequest
from app.services import audit
from app.services.discovery.base import DiscoveredCompany, upsert_startup
from app.services.founders import discover_founders
from app.services.pipeline import queue_discovery
from app.services.research import fetch_company_jobs, research_startup
from app.services.serializers import (
    founder_out,
    job_match_out,
    job_out,
    startup_match_out,
    startup_out,
)

router = APIRouter(prefix="/startups", tags=["startups"])


@router.get("")
def list_startups(
    q: str | None = Query(default=None, max_length=120),
    industry: str | None = Query(default=None, max_length=80),
    source: str | None = Query(default=None, max_length=80),
    has_jobs: bool | None = None,
    hiring_status: str | None = Query(default=None, max_length=40),
    verified_only: bool = False,
    sort: str = Query(default="recent", pattern="^(recent|name|jobs|match)$"),
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(StartupCompany).where(StartupCompany.is_active.is_(True))
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(StartupCompany.name).like(like),
                func.lower(StartupCompany.description).like(like),
                func.lower(StartupCompany.industry).like(like),
            )
        )
    if industry:
        stmt = stmt.where(func.lower(StartupCompany.industry) == industry.lower())
    if source:
        stmt = stmt.where(StartupCompany.discovery_source == source)
    if verified_only:
        stmt = stmt.where(StartupCompany.verification_status.like("verified%"))
    if has_jobs:
        stmt = stmt.where(
            StartupCompany.id.in_(
                select(Job.startup_id).where(Job.is_active.is_(True), Job.status == "verified_active")
            )
        )
    if hiring_status:
        stmt = stmt.where(StartupCompany.hiring_status == hiring_status)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    if sort == "name":
        stmt = stmt.order_by(StartupCompany.name.asc())
    elif sort == "jobs":
        job_count = (
            select(func.count(Job.id))
            .where(Job.startup_id == StartupCompany.id, Job.is_active.is_(True))
            .correlate(StartupCompany)
            .scalar_subquery()
        )
        stmt = stmt.order_by(job_count.desc(), StartupCompany.name.asc())
    else:
        stmt = stmt.order_by(StartupCompany.created_at.desc())

    rows = list(db.execute(stmt.offset(page.offset).limit(page.page_size)).scalars())

    matches = {}
    if sort == "match":
        match_rows = db.execute(
            select(CandidateStartupMatch).where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.startup_id.in_([r.id for r in rows]),
            )
        ).scalars()
        matches = {m.startup_id: m for m in match_rows}

    saved = {
        s.startup_id
        for s in db.execute(select(SavedStartup).where(SavedStartup.user_id == user.id)).scalars()
    }
    dismissed = {
        d.startup_id
        for d in db.execute(select(DismissedMatch).where(DismissedMatch.user_id == user.id)).scalars()
    }

    items = []
    for company in rows:
        item = startup_out(company)
        match = matches.get(company.id)
        item["match_score"] = match.score if match else None
        item["saved"] = company.id in saved
        item["dismissed"] = company.id in dismissed
        items.append(item)

    if sort == "match":
        items.sort(key=lambda i: (i["match_score"] or -1), reverse=True)

    industries = [
        row[0]
        for row in db.execute(
            select(StartupCompany.industry)
            .where(StartupCompany.industry != "", StartupCompany.is_active.is_(True))
            .distinct()
            .limit(40)
        ).all()
    ]

    return {
        "items": items,
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": max(1, (total + page.page_size - 1) // page.page_size),
        "filters": {"industries": sorted(industries)},
    }


@router.get("/{startup_id}")
def get_startup(
    startup_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Startup not found")
    match = db.execute(
        select(CandidateStartupMatch).where(
            CandidateStartupMatch.user_id == user.id, CandidateStartupMatch.startup_id == company.id
        )
    ).scalar_one_or_none()
    saved = db.execute(
        select(SavedStartup).where(SavedStartup.user_id == user.id, SavedStartup.startup_id == company.id)
    ).scalar_one_or_none()
    job_matches = []
    if match:
        from app.models import CandidateJobMatch

        job_matches = [
            jm
            for jm in db.execute(
                select(CandidateJobMatch).where(
                    CandidateJobMatch.user_id == user.id, CandidateJobMatch.startup_id == company.id
                )
            ).scalars()
        ]
    data = startup_out(company, detail=True)
    data["saved"] = saved is not None
    data["match"] = startup_match_out(match, include_startup=False) if match else None
    data["job_matches"] = [job_match_out(m) for m in job_matches]
    return data


@router.post("/discover")
def discover_startups(
    research_limit: int = Query(default=8, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = queue_discovery(db, triggered_by="manual", user_id=user.id, research_limit=research_limit)
    audit.log_event(db, user.id, "startups.discover", "discovery_run", run.id)
    db.commit()
    return {
        "run_id": run.id,
        "status": run.status,
        "message": "Discovery started. New startups will appear as sources respond.",
    }


@router.get("/{startup_id}/research")
def research_startup_now(
    startup_id: str,
    refresh: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Startup not found")
    outcome = research_startup(db, company, force=refresh)
    jobs_outcome = fetch_company_jobs(db, company) if company.ats_type else {"ok": False, "reason": "no ATS detected"}
    founders_outcome = discover_founders(db, company, force=refresh)
    db.commit()
    db.refresh(company)
    return {
        "research": outcome,
        "jobs": jobs_outcome,
        "founders": founders_outcome,
        "startup": startup_out(company, detail=True),
    }


@router.post("/manual")
def create_manual_startup(
    payload: ManualStartupRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    company, created = upsert_startup(
        db,
        DiscoveredCompany(
            name=payload.name,
            website=payload.website,
            industry=payload.industry,
            description=payload.description,
            location=payload.location,
            careers_url=payload.careers_url,
            source="manual",
            source_url=payload.website,
            verified=bool(payload.website),
        ),
    )
    research_outcome = {}
    if payload.research_now and company.website:
        research_outcome = research_startup(db, company, force=True)
        if company.ats_type:
            fetch_company_jobs(db, company)
        discover_founders(db, company)
    audit.log_event(db, user.id, "startups.manual_create", "startup", company.id)
    db.commit()
    db.refresh(company)
    return {"startup": startup_out(company, detail=True), "created": created, "research": research_outcome}


@router.post("/{startup_id}/save")
def save_startup(startup_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Startup not found")
    existing = db.execute(
        select(SavedStartup).where(SavedStartup.user_id == user.id, SavedStartup.startup_id == startup_id)
    ).scalar_one_or_none()
    if existing is None:
        from datetime import datetime, timezone

        db.add(SavedStartup(user_id=user.id, startup_id=startup_id, created_at=datetime.now(timezone.utc)))
        db.commit()
    return {"saved": True}


@router.delete("/{startup_id}/save")
def unsave_startup(startup_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.execute(
        select(SavedStartup).where(SavedStartup.user_id == user.id, SavedStartup.startup_id == startup_id)
    ).scalar_one_or_none()
    if existing:
        db.delete(existing)
        db.commit()
    return {"saved": False}


@router.get("/{startup_id}/founders")
def startup_founders(startup_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Startup not found")
    if not company.founders and company.website:
        discover_founders(db, company)
        db.commit()
        db.refresh(company)
    return {
        "items": [founder_out(f) for f in sorted(company.founders, key=lambda f: f.seniority_rank)],
        "count": len(company.founders),
        "verified_email_count": len([f for f in company.founders if f.public_email]),
    }


@router.get("/{startup_id}/jobs")
def startup_jobs(startup_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Startup not found")
    return {"items": [job_out(j) for j in company.jobs], "count": len(company.jobs)}
