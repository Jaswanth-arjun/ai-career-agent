from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import create_oauth_state, encrypt_secret, verify_oauth_state
from app.core.timeutils import iso_or_none
from app.db.session import get_db
from app.models import GitHubAccount, Repository, User
from app.services import audit
from app.services.github_service import (
    GitHubClient,
    GitHubError,
    analyze_all_repositories,
    build_authorize_url,
    needs_detail,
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
        "repositories": len([r for r in account.repositories if not r.is_excluded]) if account else 0,
        "repositories_total": len(account.repositories) if account else 0,
        "repositories_excluded": len([r for r in account.repositories if r.is_excluded]) if account else 0,
        "detail_pending": (
            len([r for r in account.repositories if not r.is_excluded and needs_detail(r)])
            if account
            else 0
        ),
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


@router.post("/token")
def connect_with_token(
    payload: dict,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Import every repository on the account, private ones included.

    A public username can only ever list public repositories (a GitHub
    limitation, not ours), so the count the profile page shows - 55 - stays
    above the imported 43. A personal access token reads ``/user/repos`` as the
    owner and returns the complete list. The token is encrypted at rest and is
    never returned to the client.
    """
    token = str(payload.get("token") or "").strip()
    if (
        not token
        or len(token) < 20
        or len(token) > 400
        or any(ch.isspace() for ch in token)
    ):
        raise HTTPException(
            status_code=400,
            detail="Paste a GitHub personal access token (ghp_… or github_pat_…)",
        )
    try:
        account = connect_account(
            db,
            user,
            {
                "access_token": token,
                "_encrypted": encrypt_secret(token),
                "scope": "personal access token",
            },
        )
    except GitHubError as exc:
        db.rollback()
        raise HTTPException(
            status_code=400, detail=f"GitHub rejected this token: {str(exc)[:200]}"
        ) from exc

    profile = get_or_create_profile(db, user)
    try:
        # Interactive request: catalogue every repository, then gather evidence
        # for as many as the time budget allows (the rest wait for next sync).
        deadline = time.monotonic() + min(25, max(10, settings.github_public_sync_seconds))
        stats = sync_repositories(db, account, limit=15, deadline=deadline)
        db.commit()
        if time.monotonic() < deadline and not stats.get("detail_pending"):
            analysis = analyze_all_repositories(db, account, profile)
        else:
            stats["truncated"] = True
            analysis = {
                "ok": True,
                "deferred": True,
                "reason": "GitHub sync time budget reached; click Sync repositories to analyse remaining repos",
            }
        detect_skills_from_github(db, profile)
        profile.profile_completeness = compute_completeness(profile)
        refresh_embedding(db, profile)
        rebuild_profile_analysis(db, profile, force_llm=False)
        audit.log_event(
            db,
            user.id,
            "github.token_connect",
            "github_account",
            account.id,
            meta={"login": account.login, "repositories": stats.get("total", 0)},
        )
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
        "message": (
            f"Connected {account.login} — {stats.get('total', 0)} repositories imported "
            "(private repositories included)"
        ),
    }


@router.get("/repositories")
def list_repositories(user: User = Depends(get_current_user)):
    """Every synced repository, including ones the user removed from their portfolio."""
    data = github_out(user.github_account, include_excluded=True)
    # The catalogue list stays compact: evidence blobs are served per project.
    for repo in data["repositories"]:
        for key in ("readme_excerpt", "structure", "dependencies", "intelligence"):
            repo.pop(key, None)
    if data.get("account"):
        data["summary"] = _repo_summary(user.github_account)
    return data


@router.post("/repositories/{repository_id}/exclude")
def exclude_repository(
    repository_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a repository from the portfolio (it stays in the catalogue)."""
    return _set_repository_excluded(db, user, repository_id, True)


@router.post("/repositories/{repository_id}/include")
def include_repository(
    repository_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Restore a previously removed repository to the portfolio."""
    return _set_repository_excluded(db, user, repository_id, False)


class RepositorySelection(BaseModel):
    repository_ids: list[str]
    excluded: bool = True


@router.post("/repositories/bulk-exclude")
def bulk_exclude_repositories(
    payload: RepositorySelection,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove or restore several repositories at once from one selection."""
    account = user.github_account
    if account is None:
        raise HTTPException(status_code=400, detail="GitHub is not connected")
    if not payload.repository_ids:
        raise HTTPException(status_code=400, detail="Select at least one repository")
    repos = list(
        db.execute(
            select(Repository).where(
                Repository.github_account_id == account.id,
                Repository.id.in_(payload.repository_ids),
            )
        ).scalars()
    )
    if not repos:
        raise HTTPException(status_code=404, detail="No matching repositories found")
    changed = _apply_exclusion(db, user, repos, payload.excluded)
    noun = "repository" if changed == 1 else "repositories"
    return {
        "changed": changed,
        "summary": _repo_summary(account),
        "message": (
            f"{changed} {noun} removed from your portfolio evidence"
            if payload.excluded
            else f"{changed} {noun} restored to your portfolio evidence"
        ),
    }


def _repo_summary(account: GitHubAccount) -> dict[str, int]:
    repos = list(account.repositories)
    return {
        "total": len(repos),
        "included": len([r for r in repos if not r.is_excluded]),
        "excluded": len([r for r in repos if r.is_excluded]),
        "analyzed": len([r for r in repos if not r.is_excluded and r.intelligence is not None]),
    }


def _set_repository_excluded(
    db: Session, user: User, repository_id: str, excluded: bool
) -> dict:
    account = user.github_account
    if account is None:
        raise HTTPException(status_code=400, detail="GitHub is not connected")
    repo = db.execute(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.github_account_id == account.id,
        )
    ).scalar_one_or_none()
    if repo is None:
        raise HTTPException(status_code=404, detail="Repository not found")
    _apply_exclusion(db, user, [repo], excluded)
    return {
        "repository": repo_out(repo, include_intel=False),
        "summary": _repo_summary(account),
        "message": (
            f"{repo.name} removed from your portfolio evidence"
            if excluded
            else f"{repo.name} restored to your portfolio evidence"
        ),
    }


def _apply_exclusion(db: Session, user: User, repos: list[Repository], excluded: bool) -> int:
    """Store the portfolio choice first, then refresh derived data best-effort.

    The flag is committed on its own so a slow or failing profile/matching
    refresh can never undo a removal the user asked for.
    """
    changed = 0
    for repo in repos:
        if repo.is_excluded == excluded:
            continue
        repo.is_excluded = excluded
        repo.excluded_at = datetime.now(timezone.utc) if excluded else None
        audit.log_event(
            db,
            user.id,
            "github.repo_exclude" if excluded else "github.repo_include",
            "repository",
            repo.id,
            meta={"full_name": repo.full_name},
        )
        changed += 1
    if changed == 0:
        return 0
    db.commit()

    try:
        profile = get_or_create_profile(db, user)
        profile.profile_completeness = compute_completeness(profile)
        refresh_embedding(db, profile)
        rebuild_profile_analysis(db, profile, force_llm=False)
        db.commit()
    except Exception:  # noqa: BLE001 - derived data must not undo the choice
        db.rollback()
    try:
        recalculate_for_user(db, user, company_limit=60)
        db.commit()
    except Exception:  # noqa: BLE001 - matches are refreshed on the next run
        db.rollback()
    db.refresh(user)
    return changed


@router.get("/analysis")
def github_analysis(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    account = user.github_account
    if account is None:
        return {"connected": False, "projects": [], "summary": {}}
    profile = get_or_create_profile(db, user)
    all_repos = list(account.repositories)
    repos = [r for r in all_repos if not r.is_excluded]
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
            "repositories_total": len(all_repos),
            "excluded": len(all_repos) - len(repos),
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
