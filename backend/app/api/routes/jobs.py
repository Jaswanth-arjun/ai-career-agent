from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import Pagination, get_current_user, pagination
from app.db.session import get_db
from app.models import CandidateJobMatch, Job, StartupCompany, User
from app.services import audit
from app.services.pipeline import queue_discovery
from app.services.serializers import job_match_out, job_out, startup_out

router = APIRouter(prefix="/jobs", tags=["jobs"])

ACTIVE_STATUSES = ("verified_active",)


@router.get("")
def list_jobs(
    q: str | None = Query(default=None, max_length=120),
    status: str | None = Query(default="verified_active", max_length=40),
    source: str | None = Query(default=None, max_length=60),
    remote: bool | None = None,
    min_score: int | None = Query(default=None, ge=0, le=100),
    recommendation: str = Query(default="recommended", pattern="^(all|recommended|caution|rejected)$"),
    matched_only: bool = False,
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Job).where(Job.is_active.is_(True))
    if status and status != "all":
        stmt = stmt.where(Job.status == status)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Job.job_title).like(like),
                func.lower(Job.company_name).like(like),
                func.lower(Job.location).like(like),
            )
        )
    if source:
        stmt = stmt.where(Job.source == source)
    if remote is not None:
        stmt = stmt.where(Job.is_remote.is_(remote))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    needs_match_filter = matched_only or min_score is not None or recommendation != "all"
    if needs_match_filter:
        match_stmt = select(CandidateJobMatch).where(CandidateJobMatch.user_id == user.id)
        if min_score is not None:
            match_stmt = match_stmt.where(CandidateJobMatch.score >= min_score)
        if recommendation == "recommended":
            match_stmt = match_stmt.where(CandidateJobMatch.recommendation_status == "recommended")
        elif recommendation == "caution":
            match_stmt = match_stmt.where(CandidateJobMatch.recommendation_status.in_(["recommended", "caution"]))
        elif recommendation == "rejected":
            match_stmt = match_stmt.where(CandidateJobMatch.recommendation_status == "rejected")
        match_rows = list(db.execute(match_stmt).scalars())
        match_map = {m.job_id: m for m in match_rows}
        job_ids = list(match_map.keys())
        if not job_ids:
            return {"items": [], "total": 0, "page": page.page, "page_size": page.page_size, "pages": 1}
        stmt = stmt.where(Job.id.in_(job_ids))
        total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
        rows = list(
            db.execute(
                stmt.order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
                .offset(page.offset)
                .limit(page.page_size)
            ).scalars()
        )
        items = []
        for job in rows:
            m = match_map.get(job.id)
            item = job_out(job)
            item["match"] = job_match_out(m, include_job=False) if m else None
            item["startup"] = startup_out(job.startup) if job.startup else None
            items.append(item)
        items.sort(key=lambda i: (i["match"]["score"] if i["match"] else -1), reverse=True)
    else:
        stmt = stmt.order_by(Job.posted_at.desc().nullslast(), Job.created_at.desc())
        rows = list(db.execute(stmt.offset(page.offset).limit(page.page_size)).scalars())
        match_map = {
            m.job_id: m
            for m in db.execute(
                select(CandidateJobMatch).where(
                    CandidateJobMatch.user_id == user.id, CandidateJobMatch.job_id.in_([r.id for r in rows])
                )
            ).scalars()
        }
        items = []
        for job in rows:
            m = match_map.get(job.id)
            item = job_out(job)
            item["match"] = job_match_out(m, include_job=False) if m else None
            item["startup"] = startup_out(job.startup) if job.startup else None
            items.append(item)

    sources = [row[0] for row in db.execute(select(Job.source).distinct().limit(30)).all()]
    return {
        "items": items,
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": max(1, (total + page.page_size - 1) // page.page_size),
        "filters": {"sources": sorted(sources)},
        "recommendation": recommendation,
    }


@router.get("/{job_id}")
def get_job(job_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    match = db.execute(
        select(CandidateJobMatch).where(CandidateJobMatch.user_id == user.id, CandidateJobMatch.job_id == job.id)
    ).scalar_one_or_none()
    data = job_out(job, include_description=True)
    data["match"] = job_match_out(match, include_job=False) if match else None
    data["startup"] = startup_out(job.startup, detail=True) if job.startup else None
    return data


@router.post("/discover")
def discover_jobs(
    research_limit: int = Query(default=8, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    run = queue_discovery(db, triggered_by="manual", user_id=user.id, research_limit=research_limit)
    audit.log_event(db, user.id, "jobs.discover", "discovery_run", run.id)
    db.commit()
    return {"run_id": run.id, "status": run.status, "message": "Job discovery started"}
