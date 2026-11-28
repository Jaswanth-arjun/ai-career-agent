"""Gmail OAuth + sending + reply detection.

Without OAuth credentials the endpoints return an explicit "not configured"
error. A clearly-labelled simulation mode exists for local development only and
is disabled by default; simulated sends are tagged ``simulated:`` in the message
id so the UI can never present them as real deliveries.
"""
from __future__ import annotations

import base64
import logging
import secrets
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decrypt_secret, encrypt_secret
from app.core.timeutils import iso_or_none
from app.models import EmailDraft, EmailLog, GmailAccount, User
from app.services.emails import count_sent_today, schedule_followup

logger = logging.getLogger(__name__)

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE = "https://oauth2.googleapis.com/revoke"
GMAIL_API = "https://gmail.googleapis.com/gmail/v1/users/me"


class GmailError(RuntimeError):
    pass


def build_connect_url(state: str) -> str:
    scopes = [
        "openid",
        "https://www.googleapis.com/auth/userinfo.email",
        settings.gmail_send_scope,
        settings.gmail_read_scope,
    ]
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.gmail_redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    return f"{GOOGLE_AUTH}?{urlencode(params)}"


def exchange_code(code: str) -> dict[str, Any]:
    if not settings.gmail_oauth_configured:
        raise GmailError("Gmail OAuth is not configured (GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET missing)")
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.gmail_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
    if resp.status_code >= 400:
        raise GmailError(f"Google token exchange failed: {resp.text[:200]}")
    return resp.json()


def _refresh(account: GmailAccount) -> str:
    refresh_token = decrypt_secret(account.refresh_token_encrypted)
    if not refresh_token:
        raise GmailError("No refresh token stored; reconnect Gmail")
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN,
            data={
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
    if resp.status_code >= 400:
        raise GmailError("Google rejected the refresh token; reconnect Gmail")
    data = resp.json()
    access = data["access_token"]
    account.access_token_encrypted = encrypt_secret(access)
    account.token_expiry = datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 3600)))
    if data.get("refresh_token"):
        account.refresh_token_encrypted = encrypt_secret(data["refresh_token"])
    return access


def access_token(account: GmailAccount) -> str:
    if account.token_expiry and account.token_expiry - timedelta(minutes=2) > datetime.now(timezone.utc):
        cached = decrypt_secret(account.access_token_encrypted)
        if cached:
            return cached
    return _refresh(account)


def connect_account(db: Session, user: User, tokens: dict[str, Any]) -> GmailAccount:
    access = tokens.get("access_token", "")
    with httpx.Client(timeout=30) as client:
        resp = client.get(
            f"{GMAIL_API}/profile", headers={"Authorization": f"Bearer {access}"}
        )
    email_address = ""
    if resp.status_code == 200:
        email_address = resp.json().get("emailAddress", "")
    else:
        with httpx.Client(timeout=30) as client:
            info = client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {access}"},
            )
        if info.status_code == 200:
            email_address = info.json().get("email", "")

    account = user.gmail_account or GmailAccount(user_id=user.id)
    account.email_address = email_address
    account.access_token_encrypted = encrypt_secret(access)
    if tokens.get("refresh_token"):
        account.refresh_token_encrypted = encrypt_secret(tokens["refresh_token"])
    account.token_expiry = datetime.now(timezone.utc) + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    account.scopes = str(tokens.get("scope") or "")[:600]
    account.connected_at = datetime.now(timezone.utc)
    account.revoked_at = None
    account.send_enabled = True
    db.add(account)
    db.flush()
    return account


def disconnect(db: Session, account: GmailAccount) -> None:
    token = decrypt_secret(account.refresh_token_encrypted) or decrypt_secret(account.access_token_encrypted)
    if token:
        try:
            with httpx.Client(timeout=15) as client:
                client.post(GOOGLE_REVOKE, data={"token": token})
        except Exception:
            logger.warning("token revoke call failed")
    db.delete(account)
    db.flush()


def _build_raw(from_addr: str, to_addr: str, subject: str, body: str) -> str:
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg["Date"] = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    msg.set_content(body)
    return base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")


def send_draft(db: Session, user: User, draft: EmailDraft) -> dict[str, Any]:
    if draft.status == "sent":
        raise GmailError("This email has already been sent")
    if draft.status != "approved":
        raise GmailError("Draft must be approved before sending")
    if not draft.recipient_email:
        raise GmailError("No verified recipient address")

    limit = (user.settings.daily_email_limit if user.settings else settings.max_daily_emails) or 20
    if count_sent_today(db, user.id) >= limit:
        raise GmailError(f"Daily send limit of {limit} reached")

    account = user.gmail_account
    if account is None or not account.send_enabled:
        if settings.gmail_simulation:
            draft.status = "sent"
            draft.sent_at = datetime.now(timezone.utc)
            draft.gmail_message_id = f"simulated:{secrets.token_hex(8)}"
            draft.gmail_thread_id = f"simulated-thread:{secrets.token_hex(6)}"
            schedule_followup(draft)
            db.add(
                EmailLog(
                    draft_id=draft.id,
                    user_id=user.id,
                    action="send",
                    status="simulated",
                    detail="GMAIL_SIMULATION enabled — no email left the server",
                    created_at=datetime.now(timezone.utc),
                )
            )
            db.flush()
            return {"simulated": True, "message_id": draft.gmail_message_id}
        raise GmailError("Gmail is not connected. Connect Gmail or enable simulation for local testing.")

    token = access_token(account)
    raw = _build_raw(account.email_address or "me", draft.recipient_email, draft.subject, draft.body)
    try:
        with httpx.Client(timeout=45) as client:
            resp = client.post(
                f"{GMAIL_API}/messages/send",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"raw": raw},
            )
    except httpx.HTTPError as exc:
        draft.status = "failed"
        draft.send_error = str(exc)[:800]
        db.flush()
        raise GmailError(f"Network error while sending: {exc}") from exc

    if resp.status_code >= 400:
        draft.status = "failed"
        draft.send_error = resp.text[:800]
        db.add(
            EmailLog(
                draft_id=draft.id,
                user_id=user.id,
                action="send",
                status="error",
                detail=resp.text[:800],
                created_at=datetime.now(timezone.utc),
            )
        )
        db.flush()
        raise GmailError(f"Gmail API error {resp.status_code}")

    payload = resp.json()
    draft.status = "sent"
    draft.sent_at = datetime.now(timezone.utc)
    draft.gmail_message_id = str(payload.get("id") or "")
    draft.gmail_thread_id = str(payload.get("threadId") or "")
    draft.send_error = ""
    schedule_followup(draft)
    db.add(
        EmailLog(
            draft_id=draft.id,
            user_id=user.id,
            action="send",
            status="ok",
            detail="delivered to Gmail API",
            provider_response={"id": draft.gmail_message_id, "threadId": draft.gmail_thread_id},
            created_at=datetime.now(timezone.utc),
        )
    )
    db.flush()
    return {"simulated": False, "message_id": draft.gmail_message_id, "thread_id": draft.gmail_thread_id}


def save_gmail_draft(db: Session, user: User, draft: EmailDraft) -> dict[str, Any]:
    """Create a Gmail draft without sending it. Requires explicit Gmail OAuth."""
    if draft.status == "sent":
        raise GmailError("This email has already been sent")
    if not draft.recipient_email:
        raise GmailError("No verified recipient address to place in a Gmail draft")

    account = user.gmail_account
    if account is None or not account.send_enabled:
        if settings.gmail_simulation:
            draft.gmail_draft_id = f"simulated-draft:{secrets.token_hex(8)}"
            db.add(
                EmailLog(
                    draft_id=draft.id,
                    user_id=user.id,
                    action="save_gmail_draft",
                    status="simulated",
                    detail="GMAIL_SIMULATION enabled — Gmail draft not actually created",
                    created_at=datetime.now(timezone.utc),
                )
            )
            db.flush()
            return {"simulated": True, "draft_id": draft.gmail_draft_id}
        raise GmailError("Gmail is not connected. Connect Gmail before creating a draft.")

    token = access_token(account)
    raw = _build_raw(account.email_address or "me", draft.recipient_email, draft.subject, draft.body)
    try:
        with httpx.Client(timeout=45) as client:
            resp = client.post(
                f"{GMAIL_API}/drafts",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"message": {"raw": raw}},
            )
    except httpx.HTTPError as exc:
        raise GmailError(f"Network error while creating Gmail draft: {exc}") from exc

    if resp.status_code >= 400:
        draft.send_error = resp.text[:800]
        db.add(
            EmailLog(
                draft_id=draft.id,
                user_id=user.id,
                action="save_gmail_draft",
                status="error",
                detail=resp.text[:800],
                created_at=datetime.now(timezone.utc),
            )
        )
        db.flush()
        raise GmailError(f"Gmail draft API error {resp.status_code}")

    payload = resp.json()
    draft.gmail_draft_id = str(payload.get("id") or "")
    draft.send_error = ""
    db.add(
        EmailLog(
            draft_id=draft.id,
            user_id=user.id,
            action="save_gmail_draft",
            status="ok",
            detail="Gmail draft created; nothing was sent",
            provider_response={"draft_id": draft.gmail_draft_id},
            created_at=datetime.now(timezone.utc),
        )
    )
    db.flush()
    return {"simulated": False, "draft_id": draft.gmail_draft_id}


def check_replies(db: Session, user: User) -> dict[str, Any]:
    """Look for replies in threads we started. Requires gmail.readonly scope."""
    account = user.gmail_account
    if account is None:
        return {"ok": False, "reason": "gmail not connected", "replies": 0}
    token = access_token(account)
    drafts = [
        d
        for d in db.query(EmailDraft)
        .filter(
            EmailDraft.user_id == user.id,
            EmailDraft.status == "sent",
            EmailDraft.gmail_thread_id != "",
            EmailDraft.gmail_thread_id.notlike("simulated%"),
            EmailDraft.replied_at.is_(None),
        )
        .limit(30)
        .all()
    ]
    found = 0
    with httpx.Client(timeout=30) as client:
        for draft in drafts:
            resp = client.get(
                f"{GMAIL_API}/threads/{draft.gmail_thread_id}",
                headers={"Authorization": f"Bearer {token}"},
                params={"format": "metadata"},
            )
            if resp.status_code >= 400:
                continue
            messages = resp.json().get("messages", [])
            if len(messages) > 1:
                draft.replied_at = datetime.now(timezone.utc)
                draft.reply_excerpt = f"Thread now has {len(messages)} messages"
                found += 1
    account.last_sync_at = datetime.now(timezone.utc)
    db.flush()
    return {"ok": True, "replies": found, "checked": len(drafts)}


def status_for(user: User) -> dict[str, Any]:
    account = user.gmail_account
    return {
        "configured": settings.gmail_oauth_configured,
        "connected": account is not None and account.send_enabled,
        "email_address": account.email_address if account else "",
        "connected_at": iso_or_none(account.connected_at) if account else None,
        "scopes": account.scopes if account else "",
        "simulation_available": settings.gmail_simulation,
        "last_sync_at": iso_or_none(account.last_sync_at) if account else None,
    }
