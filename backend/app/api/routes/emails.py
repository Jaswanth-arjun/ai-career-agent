from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import Pagination, get_current_user, pagination
from app.core.timeutils import iso_or_none, utc_or_min
from app.db.session import get_db
from app.models import EmailDraft, EmailLog, StartupCompany, User
from app.schemas.requests import BatchApproveRequest, EmailGenerateRequest, EmailUpdateRequest
from app.services import audit
from app.services.emails import approve_email, generate_email, is_suppressed, validate_email
from app.services.gmail import GmailError, save_gmail_draft, send_draft
from app.services.notifications import push_notifications
from app.services.serializers import email_out

router = APIRouter(prefix="/emails", tags=["emails"])


@router.get("")
def list_emails(
    status: str | None = Query(default=None, max_length=40),
    mode: str | None = Query(default=None, max_length=40),
    startup_id: str | None = None,
    page: Pagination = Depends(pagination),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(EmailDraft).where(EmailDraft.user_id == user.id)
    if status and status != "all":
        stmt = stmt.where(EmailDraft.status == status)
    if mode:
        stmt = stmt.where(EmailDraft.mode == mode)
    if startup_id:
        stmt = stmt.where(EmailDraft.startup_id == startup_id)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    rows = list(
        db.execute(stmt.order_by(EmailDraft.created_at.desc()).offset(page.offset).limit(page.page_size)).scalars()
    )
    counts = {
        row[0]: row[1]
        for row in db.execute(
            select(EmailDraft.status, func.count(EmailDraft.id))
            .where(EmailDraft.user_id == user.id)
            .group_by(EmailDraft.status)
        ).all()
    }
    return {
        "items": [email_out(d, include_bodies=False) for d in rows],
        "total": total,
        "page": page.page,
        "page_size": page.page_size,
        "pages": max(1, (total + page.page_size - 1) // page.page_size),
        "counts": counts,
    }


@router.get("/{draft_id}")
def get_email(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    data = email_out(draft)
    startup = db.get(StartupCompany, draft.startup_id)
    data["startup"] = {
        "id": startup.id,
        "name": startup.name,
        "website": startup.website,
        "logo_url": startup.logo_url,
        "product": startup.product,
        "technologies": startup.technologies or [],
    } if startup else None
    data["logs"] = [
        {
            "action": log.action,
            "status": log.status,
            "detail": log.detail,
            "created_at": iso_or_none(log.created_at),
        }
        for log in sorted(draft.logs, key=lambda x: utc_or_min(x.created_at))
    ]
    return data


@router.post("/generate")
def generate(
    payload: EmailGenerateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.profile is None:
        raise HTTPException(status_code=400, detail="Complete your profile before generating emails")
    try:
        draft = generate_email(
            db,
            user,
            startup_id=payload.startup_id,
            founder_id=payload.founder_id,
            job_id=payload.job_id,
            mode=payload.mode,
            regenerate=payload.regenerate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit.log_event(db, user.id, "email.generate", "email_draft", draft.id, meta={"mode": draft.mode, "ai_mode": draft.ai_mode})
    db.commit()
    db.refresh(draft)
    if draft.status == "pending_approval":
        push_notifications(
            db,
            user,
            [
                {
                    "type": "email_ready",
                    "title": f"Draft ready for {draft.company_name}",
                    "body": draft.subject,
                    "link": f"/email-studio/{draft.id}",
                    "meta": {"draft_id": draft.id},
                }
            ],
        )
        db.commit()
    return {"draft": email_out(draft), "message": "Draft generated — review before sending"}


@router.put("/{draft_id}")
def update_email(
    draft_id: str,
    payload: EmailUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Sent emails cannot be edited")
    if payload.subject is not None:
        draft.subject = payload.subject.strip()[:400]
    if payload.body is not None:
        draft.body = payload.body.strip()
    if payload.recipient_email is not None:
        email = payload.recipient_email.strip().lower()
        if email and ("@" not in email or "." not in email.split("@")[-1]):
            raise HTTPException(status_code=400, detail="Invalid recipient email address")
        if email and is_suppressed(db, user.id, email):
            draft.status = "suppressed"
            db.commit()
            raise HTTPException(status_code=400, detail="That address is on your suppression list")
        draft.recipient_email = email
        if email and draft.status == "draft":
            draft.status = "pending_approval"

    if draft.subject and draft.body:
        startup = db.get(StartupCompany, draft.startup_id)
        projects = draft.repository_links or []
        _, _, issues = validate_email(draft.subject, draft.body, startup, None, projects)
        db.add(
            EmailLog(
                draft_id=draft.id,
                user_id=user.id,
                action="edit",
                status="ok",
                detail="; ".join(issues)[:800] if issues else "edited by user",
                created_at=datetime.now(timezone.utc),
            )
        )
    audit.log_event(db, user.id, "email.update", "email_draft", draft.id)
    db.commit()
    db.refresh(draft)
    return {"draft": email_out(draft), "message": "Draft saved"}


@router.post("/{draft_id}/approve")
def approve(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    try:
        approve_email(db, user, draft)
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit.log_event(db, user.id, "email.approve", "email_draft", draft.id)
    db.commit()
    db.refresh(draft)
    return {"draft": email_out(draft), "message": "Approved — ready to send"}


@router.post("/batch-approve")
def batch_approve(
    payload: BatchApproveRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    approved, skipped = [], []
    for draft_id in payload.draft_ids:
        draft = db.get(EmailDraft, draft_id)
        if draft is None or draft.user_id != user.id:
            skipped.append({"id": draft_id, "reason": "not found"})
            continue
        try:
            approve_email(db, user, draft)
            approved.append(draft_id)
        except (ValueError, PermissionError) as exc:
            skipped.append({"id": draft_id, "reason": str(exc)})
    audit.log_event(db, user.id, "email.batch_approve", "email_draft", meta={"approved": len(approved)})
    db.commit()
    return {"approved": approved, "skipped": skipped, "message": f"{len(approved)} draft(s) approved"}


@router.post("/{draft_id}/save-gmail-draft")
def save_draft_endpoint(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="This email has already been sent")
    if not draft.recipient_email:
        fallback = draft.contact_form_url or draft.contact_page_url or draft.professional_profile_url
        raise HTTPException(
            status_code=400,
            detail=(
                "No verified recipient email. Use the company contact channel instead: "
                + (fallback or "none available")
            ),
        )
    try:
        result = save_gmail_draft(db, user, draft)
    except GmailError as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    audit.log_event(db, user.id, "email.save_gmail_draft", "email_draft", draft.id, meta=result)
    db.commit()
    db.refresh(draft)
    return {
        "draft": email_out(draft),
        "simulated": result.get("simulated", False),
        "message": (
            "Simulated Gmail draft recorded (no Gmail account connected)"
            if result.get("simulated")
            else "Saved as a Gmail draft — nothing was sent"
        ),
    }


@router.post("/{draft_id}/send")
def send(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status not in {"approved"}:
        raise HTTPException(
            status_code=400,
            detail=f"Draft status '{draft.status}' cannot be sent. Approve the draft first.",
        )
    if not draft.recipient_email:
        raise HTTPException(status_code=400, detail="No verified recipient email address on this draft")
    if is_suppressed(db, user.id, draft.recipient_email):
        draft.status = "suppressed"
        db.commit()
        raise HTTPException(status_code=400, detail="Recipient is on your suppression list")
    try:
        result = send_draft(db, user, draft)
    except GmailError as exc:
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if draft.startup_match_id:
        from app.models import CandidateStartupMatch

        match = db.get(CandidateStartupMatch, draft.startup_match_id)
        if match and match.user_id == user.id:
            match.status = "contacted"
    audit.log_event(
        db,
        user.id,
        "email.send",
        "email_draft",
        draft.id,
        meta={"simulated": result.get("simulated", False)},
    )
    db.commit()
    db.refresh(draft)
    return {
        "draft": email_out(draft),
        "simulated": result.get("simulated", False),
        "message": (
            "Simulated send recorded (no Gmail account connected — nothing was delivered)"
            if result.get("simulated")
            else "Email sent"
        ),
    }


@router.post("/{draft_id}/reject")
def reject(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    if draft.status == "sent":
        raise HTTPException(status_code=400, detail="Cannot reject a sent email")
    draft.status = "rejected"
    db.commit()
    return {"ok": True, "message": "Draft rejected"}


@router.delete("/{draft_id}")
def delete_email(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    db.delete(draft)
    audit.log_event(db, user.id, "email.delete", "email_draft", draft_id)
    db.commit()
    return {"ok": True}


@router.get("/{draft_id}/logs")
def email_logs(draft_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    draft = db.get(EmailDraft, draft_id)
    if draft is None or draft.user_id != user.id:
        raise HTTPException(status_code=404, detail="Email draft not found")
    return {
        "items": [
            {
                "action": log.action,
                "status": log.status,
                "detail": log.detail,
                "provider_response": log.provider_response,
                "created_at": iso_or_none(log.created_at),
            }
            for log in sorted(draft.logs, key=lambda x: utc_or_min(x.created_at))
        ]
    }
