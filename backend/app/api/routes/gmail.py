from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import create_oauth_state, verify_oauth_state
from app.db.session import get_db
from app.models import User
from app.services import audit
from app.services.gmail import (
    GmailError,
    build_connect_url,
    check_replies,
    connect_account,
    disconnect,
    exchange_code,
    status_for,
)
from sqlalchemy.orm import Session

router = APIRouter(prefix="/gmail", tags=["gmail"])


@router.get("/status")
def gmail_status(user: User = Depends(get_current_user)):
    return status_for(user)


@router.get("/connect")
def gmail_connect(redirect: bool = Query(default=False), user: User = Depends(get_current_user)):
    if not settings.gmail_oauth_configured:
        raise HTTPException(
            status_code=503,
            detail=(
                "Gmail OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET and add "
                f"{settings.gmail_redirect_uri} as an authorised redirect URI."
            ),
        )
    state = create_oauth_state(user.id, "gmail")
    url = build_connect_url(state)
    if redirect:
        return RedirectResponse(url)
    return {"auth_url": url, "state": state}


@router.get("/callback")
def gmail_callback(
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
    db: Session = Depends(get_db),
):
    frontend = settings.frontend_url.rstrip("/")
    if error:
        return RedirectResponse(f"{frontend}/settings?error=gmail_{error}")
    user_id = verify_oauth_state(state, "gmail")
    if not user_id:
        return RedirectResponse(f"{frontend}/settings?error=invalid_state")
    user = db.get(User, user_id)
    if user is None:
        return RedirectResponse(f"{frontend}/settings?error=unknown_user")
    try:
        tokens = exchange_code(code)
        connect_account(db, user, tokens)
        audit.log_event(db, user.id, "gmail.oauth_connect", "gmail_account", user.id)
        db.commit()
    except GmailError as exc:
        db.rollback()
        return RedirectResponse(f"{frontend}/settings?error={str(exc)[:100]}")
    return RedirectResponse(f"{frontend}/settings?gmail=connected")


@router.post("/disconnect")
def gmail_disconnect(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.gmail_account is None:
        raise HTTPException(status_code=400, detail="Gmail is not connected")
    disconnect(db, user.gmail_account)
    audit.log_event(db, user.id, "gmail.disconnect", "gmail_account", user.id)
    db.commit()
    return {"ok": True, "message": "Gmail disconnected and tokens revoked"}


@router.post("/check-replies")
def gmail_check_replies(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        result = check_replies(db, user)
    except GmailError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return result
