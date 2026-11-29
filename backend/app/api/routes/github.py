from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import create_oauth_state, encrypt_secret, verify_oauth_state
from app.core.timeutils import iso_or_none
from app.db.session import get_db
from app.models import GitHubAccount, User
from app.services import audit
from app.services.github_service import (
    GitHubClient,
    GitHubError,
    analyze_all_repositories,
    build_authorize_url,
    connect_account,
    exchange_code,
    sync_repositories,
)
from app.services.matching import recalculate_for_user
from app.services.profile import (
    compute_completeness,
    detect_skills_from_github,
    get_or_create_profile,
    rebuild_profile_analysis,
    refresh_embedding,
)
from app.services.serializers import github_out, repo_out

router = APIRouter(prefix="/github", tags=["github"])


@router.get("/status")
def github_status(user: User = Depends(get_current_user)):
    account = user.github_account
    return {
        "oauth_configured": settings.github_oauth_configured,
        "connected": account is not None,
        "login": account.login if account else "",
        "public_mode": bool(account and not account.access_token_encrypted),
        "last_synced_at": iso_or_none(account.last_synced_at) if account else None,
        "sync_status": account.sync_status if account else "never",
        "repositories": len(account.repositories) if account else 0,
        "instructions": (
            "Set GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET to enable the OAuth button. "
            "Without them you can still connect a public username (read-only public data)."
        )
        if not settings.github_oauth_configured
        else "",
    }


@router.get("/connect")
def github_connect(
    redirect: bool = Query(default=False),
    user: User = Depends(get_current_user),
):
    if not settings.github_oauth_configured:
        raise HTTPException(
            status_code=503,
            detail=(
                "GitHub OAuth is not configured. Set GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET and "
                "GITHUB_REDIRECT_URI, or use 'connect by username' for public repositories."
            ),
        )
    state = create_oauth_state(user.id, "github")
    url = build_authorize_url(state)
    if redirect:
        return RedirectResponse(url)
    return {"auth_url": url, "state": state}


@router.get("/callback")
def github_callback(
    code: str = Query(default=""),
    state: str = Query(default=""),
    error: str = Query(default=""),
    db: Session = Depends(get_db),
):
    frontend = settings.frontend_url.rstrip("/")
    if error:
        return RedirectResponse(f"{frontend}/github?error={error}")
    user_id = verify_oauth_state(state, "github")
    if not user_id:
        return RedirectResponse(f"{frontend}/github?error=invalid_state")
    user = db.get(User, user_id)
    if user is None:
        return RedirectResponse(f"{frontend}/github?error=unknown_user")
    try:
        tokens = exchange_code(code)
    except GitHubError as exc:
        return RedirectResponse(f"{frontend}/github?error={str(exc)[:120]}")

    encrypted = encrypt_secret(tokens.get("access_token"))
    tokens["_encrypted"] = encrypted
    account = connect_account(db, user, tokens)
    profile = get_or_create_profile(db, user)
    try:
        sync_repositories(db, account)
        analyze_all_repositories(db, account, profile)
        detect_skills_from_github(db, profile)
        profile.profile_completeness = compute_completeness(profile)
        refresh_embedding(db, profile)
        rebuild_profile_analysis(db, profile, force_llm=False)
        audit.log_event(db, user.id, "github.oauth_connect", "github_account", account.id)
        db.commit()
        try:
            recalculate_for_user(db, user, company_limit=120)
            db.commit()
        except Exception:
            db.rollback()
    except GitHubError as exc:
        db.commit()
        return RedirectResponse(f"{frontend}/github?error={str(exc)[:120]}")
    return RedirectResponse(f"{frontend}/github?connected=1")


@router.post("/public")
def connect_public(
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Connect a public GitHub username (no OAuth). Read-only public data only."""
    login = str(payload.get("username") or "").strip().lstrip("@")
    if not login or len(login) > 80:
        raise HTTPException(status_code=400, detail="A GitHub username is required")
    try:
        with GitHubClient(None) as client:
            gh_user = client.get(f"/users/{login}")
            if not isinstance(gh_user, dict):
                raise HTTPException(status_code=404, detail=f"GitHub user '{login}' not found")
            account = user.github_account or GitHubAccount(user_id=user.id, login=login)
            account.login = str(gh_user.get("login") or login)
            account.github_user_id = str(gh_user.get("id") or "")
            account.avatar_url = str(gh_user.get("avatar_url") or "")[:600]
            account.profile_url = str(gh_user.get("html_url") or "")[:600]
            account.bio = str(gh_user.get("bio") or "")[:1000]
            account.company = str(gh_user.get("company") or "")[:200]
            account.location = str(gh_user.get("location") or "")[:200]
            account.public_repos = int(gh_user.get("public_repos") or 0)
            account.followers = int(gh_user.get("followers") or 0)
            account.connected_at = datetime.now(timezone.utc)
            account.scopes = "public (no token)"
            account.sync_status = "connected"
            db.add(account)
            db.flush()
            # Keep the interactive request bounded: a user with many repositories
            # used to wait 60s+ here (and the browser gave up with a 500).
            deadline = time.monotonic() + max(5, settings.github_public_sync_seconds)
            stats = sync_repositories(db, account, deadline=deadline)
            profile = get_or_create_profile(db, user)
            if time.monotonic() < deadline:
                analysis = analyze_all_repositories(db, account, profile)
            else:
                stats["truncated"] = True
                analysis = {
                    "ok": True,
                    "deferred": True,
                    "reason": "public GitHub sync time budget reached",
                }
            detect_skills_from_github(db, profile)
            profile.profile_completeness = compute_completeness(profile)
            refresh_embedding(db, profile)
            rebuild_profile_analysis(db, profile, force_llm=False)
            audit.log_event(db, user.id, "github.public_connect", "github_account", account.id, meta={"login": account.login})
            db.commit()
    except GitHubError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001 - best-effort import must not 500
        db.rollback()
        raise HTTPException(
            status_code=502,
            detail=f"GitHub import failed: {str(exc)[:200]}",
        ) from exc

    try:
        recalculate_for_user(db, user, company_limit=120)
        db.commit()
    except Exception:
        db.rollback()
    db.refresh(user)
    return {
        "account": github_out(user.github_account),
        "sync": stats,
        "analysis": analysis,
        "message": f"Connected {account.login} (public repositories, no OAuth token stored)",
    }


@router.get("/repositories")
def list_repositories(user: User = Depends(get_current_user)):
    return github_out(user.github_account)


@router.get("/analysis")
def github_analysis(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = user.github_account
    if account is None:
        return {"connected": False, "projects": [], "summary": {}}
    profile = get_or_create_profile(db, user)
    repos = list(account.repositories)
    analysed = [r for r in repos if r.intelligence is not None]
    skills = detect_skills_from_github(db, profile)
    db.commit()
    return {
        "connected": True,
        "account": {
            "login": account.login,
            "avatar_url": account.avatar_url,
            "profile_url": account.profile_url,
            "last_synced_at": iso_or_none(account.last_synced_at),
        },
        "summary": {
            "repositories": len(repos),
            "analyzed": len(analysed),
            "original": len([r for r in repos if not r.is_fork]),
            "forks": len([r for r in repos if r.is_fork]),
            "languages": sorted({r.language for r in repos if r.language}),
            "total_stars": sum(r.stars for r in repos),
            "verified_skills": skills,
            "analysis_note": (
                "Project descriptions are generated from repository metadata, README and dependency files. "
                "Forked repositories are labelled and their authorship is not claimed."
            ),
        },
        "projects": [
            {
                "repository": repo_out(r, include_intel=False),
                "intelligence": repo_out(r)["intelligence"],
            }
            for r in sorted(analysed, key=lambda r: (r.intelligence.quality_score if r.intelligence else 0), reverse=True)
        ],
    }


@router.post("/sync")
def sync_github(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = user.github_account
    if account is None:
        raise HTTPException(status_code=400, detail="GitHub is not connected")
    profile = get_or_create_profile(db, user)
    try:
        stats = sync_repositories(db, account)
        analysis = analyze_all_repositories(db, account, profile)
        detect_skills_from_github(db, profile)
        profile.profile_completeness = compute_completeness(profile)
        refresh_embedding(db, profile)
        rebuild_profile_analysis(db, profile, force_llm=False)
        audit.log_event(db, user.id, "github.sync", "github_account", account.id)
        db.commit()
    except GitHubError as exc:
        db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    try:
        matches = recalculate_for_user(db, user, company_limit=120)
        db.commit()
    except Exception:
        db.rollback()
        matches = {}
    db.refresh(user)
    return {"sync": stats, "analysis": analysis, "match_stats": matches, "github": github_out(user.github_account)}


@router.delete("/disconnect")
def disconnect_github(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = user.github_account
    if account is None:
        raise HTTPException(status_code=400, detail="GitHub is not connected")
    audit.log_event(db, user.id, "github.disconnect", "github_account", account.id)
    db.delete(account)
    db.commit()
    return {"ok": True, "message": "GitHub disconnected and repository data removed"}
