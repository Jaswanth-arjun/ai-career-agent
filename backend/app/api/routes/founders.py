from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.deps import Pagination, get_current_user, pagination
from app.db.session import get_db
from app.models import CandidateStartupMatch, Founder, FounderContact, StartupCompany, SuppressionEntry, User
from app.schemas.requests import FounderContactRequest, SuppressionRequest
from app.services import audit
from app.services.serializers import founder_out

router = APIRouter(prefix="/founders", tags=["founders"])


@router.get("")
def list_founders(
    q: str | None = Query(default=None, max_length=120),
    startup_id: str | None = None,
    verified_only: bool = False,
    has_email: bool = False,
    matched_only: bool = False,
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Founder)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            or_(func.lower(Founder.name).like(like), func.lower(Founder.designation).like(like), func.lower(Founder.company).like(like))
        )
    if startup_id:
        stmt = stmt.where(Founder.startup_id == startup_id)
    if verified_only:
        stmt = stmt.where(Founder.verified.is_(True))
    if has_email:
        stmt = stmt.where(Founder.public_email != "")
    if matched_only:
        matched_ids = select(CandidateStartupMatch.startup_id).where(
            CandidateStartupMatch.user_id == user.id,
            CandidateStartupMatch.status != "dismissed",
        )
        stmt = stmt.where(Founder.startup_id.in_(matched_ids))

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = list(
        db.execute(
            stmt.order_by(Founder.seniority_rank.asc(), Founder.name.asc())
            .offset(page.offset)
            .limit(page.page_size)
        ).scalars()
    )
    items = []
    for f in rows:
        item = founder_out(f)
        item["startup"] = {
            "id": f.startup.id,
            "name": f.startup.name,
            "industry": f.startup.industry,
            "logo_url": f.startup.logo_url,
            "website": f.startup.website,
            "discovery_source": f.startup.discovery_source,
            "founder_discovery_status": f.startup.founder_discovery_status,
        } if f.startup else None
        items.append(item)
    return {
        "items": items,
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": max(1, (total + page.page_size - 1) // page.page_size),
    }


@router.get("/{founder_id}")
def get_founder(founder_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    founder = db.get(Founder, founder_id)
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found")
    data = founder_out(founder)
    data["startup"] = (
        {
            "id": founder.startup.id,
            "name": founder.startup.name,
            "website": founder.startup.website,
            "industry": founder.startup.industry,
            "product": founder.startup.product,
            "technologies": founder.startup.technologies or [],
        }
        if founder.startup
        else None
    )
    data["contacts"] = [
        {
            "type": c.contact_type,
            "value": c.value,
            "verification_status": c.verification_status,
            "source_url": c.source_url,
        }
        for c in founder.contacts
    ]
    return data


@router.post("/{founder_id}/email")
def confirm_email(
    founder_id: str,
    payload: FounderContactRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Attach an address the user personally verified. Never guessed by us."""
    founder = db.get(Founder, founder_id)
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found")
    if not payload.confirm_public:
        raise HTTPException(
            status_code=400,
            detail="Only publicly listed or personally verified addresses may be stored",
        )
    email = payload.email.strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="That is not a valid email address")
    founder.public_email = email
    founder.email_verification_status = "user_verified"
    founder.email_source = payload.source_url or "confirmed by user"
    founder.verified = True
    db.add(
        FounderContact(
            founder_id=founder.id,
            contact_type="email",
            value=email,
            verification_status="user_verified",
            source_url=payload.source_url[:800],
            is_public=True,
        )
    )
    audit.log_event(db, user.id, "founder.email_confirm", "founder", founder.id)
    db.commit()
    return {"founder": founder_out(founder)}


@router.post("/{founder_id}/suppress")
def suppress_contact(
    founder_id: str,
    payload: SuppressionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    founder = db.get(Founder, founder_id)
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found")
    email = (payload.email or founder.public_email).strip().lower()
    if not email:
        raise HTTPException(status_code=400, detail="No email address to suppress")
    existing = db.execute(
        select(SuppressionEntry).where(SuppressionEntry.user_id == user.id, SuppressionEntry.email == email)
    ).scalar_one_or_none()
    if existing is None:
        db.add(SuppressionEntry(user_id=user.id, email=email, reason=payload.reason[:200]))
    audit.log_event(db, user.id, "founder.suppress", "founder", founder.id, meta={"email": email})
    db.commit()
    return {"ok": True, "suppressed": email}
