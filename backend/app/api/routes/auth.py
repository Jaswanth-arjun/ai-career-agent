from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AUTH_COOKIE, client_meta, get_current_user
from app.core.rate_limit import check_rate_limit
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import User
from app.schemas.requests import LoginRequest, RegisterRequest
from app.services import audit
from app.services.profile import get_or_create_profile, get_or_create_settings
from app.services.serializers import user_out

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_token(user: User) -> str:
    return create_access_token(user.id, {"ver": user.token_version, "email": user.email})


def _set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        AUTH_COOKIE,
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_rate_limit(request, "auth_register", settings.rate_limit_auth_per_minute)
    email = payload.email.lower().strip()
    existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()
    get_or_create_settings(db, user)
    profile = get_or_create_profile(db, user)
    profile.full_name = user.full_name
    meta = client_meta(request)
    audit.log_event(db, user.id, "auth.register", "user", user.id, meta["ip"], meta["user_agent"])
    db.commit()
    db.refresh(user)

    token = _issue_token(user)
    _set_cookie(response, token)
    return {"access_token": token, "token_type": "bearer", "user": user_out(user)}


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    check_rate_limit(request, "auth_login", settings.rate_limit_auth_per_minute)
    email = payload.email.lower().strip()
    user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
    meta = client_meta(request)
    if user is None or not verify_password(payload.password, user.password_hash):
        audit.log_event(db, user.id if user else None, "auth.login_failed", "user", user.id if user else None, meta["ip"], meta["user_agent"])
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled")

    user.last_login_at = datetime.now(timezone.utc)
    get_or_create_settings(db, user)
    get_or_create_profile(db, user)
    audit.log_event(db, user.id, "auth.login", "user", user.id, meta["ip"], meta["user_agent"])
    db.commit()
    db.refresh(user)

    token = _issue_token(user)
    _set_cookie(response, token)
    return {"access_token": token, "token_type": "bearer", "user": user_out(user)}


@router.post("/logout")
def logout(response: Response, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.token_version = (user.token_version or 1) + 1
    audit.log_event(db, user.id, "auth.logout", "user", user.id)
    db.commit()
    response.delete_cookie(AUTH_COOKIE, path="/")
    return {"ok": True, "message": "Signed out on all devices"}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    from app.services.notifications import unread_count

    return {
        "user": user_out(user),
        "has_profile": user.profile is not None,
        "profile_completeness": user.profile.profile_completeness if user.profile else 0,
        "github_connected": user.github_account is not None,
        "gmail_connected": bool(user.gmail_account and user.gmail_account.send_enabled),
        "unread_notifications": unread_count(db, user.id),
        "ai_mode": "llm" if settings.llm_configured else "heuristic",
    }
