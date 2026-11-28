from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import Pagination, get_current_user, pagination
from app.db.session import get_db
from app.models import (
    CandidateJobMatch,
    CandidateStartupMatch,
    DismissedMatch,
    StartupCompany,
    User,
)
from app.schemas.requests import MatchStatusRequest
from app.services import audit
from app.services.matching import QUALITY_RANK, recalculate_for_user
from app.services.serializers import job_match_out, startup_match_out

router = APIRouter(prefix="/matches", tags=["matches"])


def _quality_tiers(minimum: str) -> list[str]:
    minimum = minimum if minimum in QUALITY_RANK else "weak"
    floor = QUALITY_RANK[minimum]
    return [tier for tier, rank in QUALITY_RANK.items() if rank >= floor]


@router.get("")
def list_matches(
    type: str = Query(default="all", pattern="^(all|job|fit|startup)$"),
    min_score: int = Query(default=0, ge=0, le=100),
    quality: str = Query(default="weak", pattern="^(excellent|strong|moderate|weak|not_relevant)$"),
    recommended_only: bool = False,
    status: str | None = Query(default=None, max_length=30),
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result: dict = {"startup_matches": [], "job_matches": [], "total": 0}
    tiers = _quality_tiers(quality)

    if type in ("all", "fit", "startup"):
        stmt = select(CandidateStartupMatch).where(
            CandidateStartupMatch.user_id == user.id,
            CandidateStartupMatch.score >= min_score,
            CandidateStartupMatch.quality_tier.in_(tiers),
        )
        if status:
            stmt = stmt.where(CandidateStartupMatch.status == status)
        rows = list(
            db.execute(stmt.order_by(CandidateStartupMatch.score.desc()).offset(page.offset).limit(page.page_size)).scalars()
        )
        result["startup_matches"] = [startup_match_out(m) for m in rows]
        result["startup_total"] = int(
            db.execute(
                select(func.count(CandidateStartupMatch.id)).where(
                    CandidateStartupMatch.user_id == user.id,
                    CandidateStartupMatch.score >= min_score,
                    CandidateStartupMatch.quality_tier.in_(tiers),
                )
            ).scalar_one()
        )

    if type in ("all", "job"):
        stmt = select(CandidateJobMatch).where(
            CandidateJobMatch.user_id == user.id, CandidateJobMatch.score >= min_score
        )
        if recommended_only:
            stmt = stmt.where(CandidateJobMatch.recommendation_status.in_(["recommended", "caution"]))
        if status:
            stmt = stmt.where(CandidateJobMatch.status == status)
        rows = list(
            db.execute(stmt.order_by(CandidateJobMatch.score.desc()).offset(page.offset).limit(page.page_size)).scalars()
        )
        result["job_matches"] = [job_match_out(m) for m in rows]
        count_stmt = select(func.count(CandidateJobMatch.id)).where(
            CandidateJobMatch.user_id == user.id, CandidateJobMatch.score >= min_score
        )
        if recommended_only:
            count_stmt = count_stmt.where(CandidateJobMatch.recommendation_status.in_(["recommended", "caution"]))
        result["job_total"] = int(db.execute(count_stmt).scalar_one())

    result["total"] = result.get("startup_total", 0) + result.get("job_total", 0)
    result["page"] = page.page
    result["page_size"] = page.page_size
    return result


@router.get("/hidden-opportunities")
def hidden_opportunities(
    min_score: int = Query(default=30, ge=0, le=100),
    quality: str = Query(default="moderate", pattern="^(excellent|strong|moderate|weak|not_relevant)$"),
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tiers = _quality_tiers(quality)
    stmt = (
        select(CandidateStartupMatch)
        .where(
            CandidateStartupMatch.user_id == user.id,
            CandidateStartupMatch.score >= min_score,
            CandidateStartupMatch.has_active_job.is_(False),
            CandidateStartupMatch.quality_tier.in_(tiers),
        )
        .order_by(CandidateStartupMatch.score.desc())
    )
    rows = list(db.execute(stmt.offset(page.offset).limit(page.page_size)).scalars())
    total = int(
        db.execute(
            select(func.count(CandidateStartupMatch.id)).where(
                CandidateStartupMatch.user_id == user.id,
                CandidateStartupMatch.score >= min_score,
                CandidateStartupMatch.has_active_job.is_(False),
                CandidateStartupMatch.quality_tier.in_(tiers),
            )
        ).scalar_one()
    )
    return {
        "items": [startup_match_out(m) for m in rows],
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": max(1, (total + page.page_size - 1) // page.page_size),
        "quality": quality,
        "disclaimer": (
            "These companies have no verified published vacancy. Recommendations describe a potential fit only "
            "and never claim that the company is hiring."
        ),
    }


@router.get("/{match_id}")
def get_match(match_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    match = db.get(CandidateStartupMatch, match_id)
    if match is not None and match.user_id == user.id:
        job_matches = list(
            db.execute(
                select(CandidateJobMatch).where(
                    CandidateJobMatch.user_id == user.id, CandidateJobMatch.startup_id == match.startup_id
                )
            ).scalars()
        )
        data = startup_match_out(match)
        data["job_matches"] = [job_match_out(m) for m in job_matches]
        data["jobs_verified"] = [jm["job"] for jm in data["job_matches"]]
        return data

    job_match = db.get(CandidateJobMatch, match_id)
    if job_match is not None and job_match.user_id == user.id:
        return job_match_out(job_match)

    raise HTTPException(status_code=404, detail="Match not found")


@router.post("/recalculate")
def recalculate(
    company_limit: int = Query(default=250, ge=10, le=1000),
    use_llm: bool = Query(default=False),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.profile is None or not user.profile.skills:
        raise HTTPException(status_code=400, detail="Add at least one skill before recalculating matches")
    stats = recalculate_for_user(db, user, company_limit=company_limit, use_llm=use_llm)
    audit.log_event(db, user.id, "matches.recalculate", "user", user.id, meta=stats)
    db.commit()
    return stats


@router.post("/{match_id}/status")
def set_match_status(
    match_id: str,
    payload: MatchStatusRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.get(CandidateStartupMatch, match_id)
    if match is None or match.user_id != user.id:
        job_match = db.get(CandidateJobMatch, match_id)
        if job_match is None or job_match.user_id != user.id:
            raise HTTPException(status_code=404, detail="Match not found")
        job_match.status = payload.status
        db.commit()
        return {"ok": True, "status": payload.status}

    match.status = payload.status
    if payload.status == "dismissed":
        existing = db.execute(
            select(DismissedMatch).where(
                DismissedMatch.user_id == user.id, DismissedMatch.startup_id == match.startup_id
            )
        ).scalar_one_or_none()
        if existing is None:
            db.add(
                DismissedMatch(
                    user_id=user.id,
                    startup_id=match.startup_id,
                    reason="dismissed from matches",
                    created_at=datetime.now(timezone.utc),
                )
            )
    else:
        existing = db.execute(
            select(DismissedMatch).where(
                DismissedMatch.user_id == user.id, DismissedMatch.startup_id == match.startup_id
            )
        ).scalar_one_or_none()
        if existing:
            db.delete(existing)
    db.commit()
    return {"ok": True, "status": payload.status}


@router.post("/{match_id}/save")
def save_match(match_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    match = db.get(CandidateStartupMatch, match_id)
    if match is None or match.user_id != user.id:
        raise HTTPException(status_code=404, detail="Match not found")
    match.status = "saved"
    db.commit()
    return {"ok": True, "status": "saved"}
