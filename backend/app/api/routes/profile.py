from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.security import decrypt_secret, encrypt_secret
from app.db.session import get_db
from app.models import CandidateSkill, User
from app.schemas.requests import (
    LinkedInRequest,
    LinkedInScanRequest,
    LinkedInTextRequest,
    ManualProfileRequest,
    PreferencesRequest,
    ProfileUpdate,
    SkillsReplaceRequest,
)
from app.services import audit
from app.services.linkedin import (
    build_manual_profile,
    fetch_profile_text,
    normalize_linkedin_url,
    normalize_session_cookie,
    parse_linkedin_export,
    parse_linkedin_pdf,
    parse_linkedin_text,
    probe_public_profile,
)
from app.services.matching import recalculate_for_user
from app.services.profile import (
    apply_parsed_data,
    compute_completeness,
    get_or_create_profile,
    get_or_create_settings,
    rebuild_profile_analysis,
    refresh_embedding,
)
from app.services.resume_parser import extract_text, parse_resume_text
from app.services.serializers import profile_out, settings_out
from app.services.text import canonical_skill, normalize_skill, skill_category

router = APIRouter(prefix="/profile", tags=["profile"])

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")


def _validate_upload(file: UploadFile, data: bytes) -> None:
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb}MB limit")
    if len(data) < 200:
        raise HTTPException(status_code=400, detail="File looks empty or unreadable")
    name = (file.filename or "").lower()
    if not name.endswith(ALLOWED_EXTENSIONS):
        raise HTTPException(status_code=400, detail="Only PDF, DOCX, TXT or MD files are accepted")


def _maybe_recalculate(db: Session, user: User) -> dict:
    try:
        return recalculate_for_user(db, user, company_limit=120)
    except Exception:  # pragma: no cover - matching must never block a profile save
        db.rollback()
        return {"ok": False, "reason": "matching skipped"}


@router.get("")
def read_profile(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    settings_row = get_or_create_settings(db, user)
    db.commit()
    return {"profile": profile_out(profile), "settings": settings_out(settings_row)}


@router.put("")
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, user)
    data = payload.model_dump(exclude_unset=True)
    overrides = dict(profile.manual_overrides or {})
    for key, value in data.items():
        if value is None:
            continue
        setattr(profile, key, value)
        overrides[key] = True
    profile.manual_overrides = overrides
    if payload.full_name:
        user.full_name = payload.full_name
    if payload.preferred_roles is not None or payload.preferred_locations is not None or payload.employment_types is not None:
        prefs = get_or_create_settings(db, user)
        if payload.preferred_roles is not None:
            prefs.preferred_roles = payload.preferred_roles
        if payload.preferred_locations is not None:
            prefs.preferred_locations = payload.preferred_locations
        if payload.employment_types is not None:
            prefs.employment_types = payload.employment_types
    sources = list(profile.data_sources or [])
    if "manual" not in sources:
        sources.append("manual")
    profile.data_sources = sources
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(db, user.id, "profile.update", "profile", profile.id, meta={"fields": list(data.keys())})
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    return {"profile": profile_out(profile), "message": "Profile updated"}


@router.post("/linkedin")
def ingest_linkedin(
    payload: LinkedInRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    normalized = normalize_linkedin_url(payload.linkedin_url)
    if not normalized:
        raise HTTPException(status_code=400, detail="That does not look like a LinkedIn profile URL (/in/... or /pub/...)")
    profile = get_or_create_profile(db, user)
    profile.linkedin_url = normalized
    profile.linkedin_source = "url_only"
    sources = list(profile.data_sources or [])
    if "linkedin_url" not in sources:
        sources.append("linkedin_url")
    profile.data_sources = sources
    profile.profile_completeness = compute_completeness(profile)

    probe = probe_public_profile(normalized)
    profile.linkedin_raw = {"probe": probe}
    audit.log_event(db, user.id, "profile.linkedin_url", "profile", profile.id, meta={"accessible": probe["accessible"]})
    db.commit()

    return {
        "linkedin_url": normalized,
        "accessible": probe["accessible"],
        "status_code": probe["status_code"],
        "message": (
            "Public profile reachable. Press Scan profile to read it and store the details."
            if probe["accessible"]
            else "URL saved. LinkedIn answers anonymous visits with HTTP 999, so press Scan profile "
            "to read the page with your own signed-in session (li_at cookie, stored encrypted)."
        ),
        "next_step": "linkedin_profile_scan",
        "requires_document": not probe["accessible"],
        "options": ["linkedin_profile_scan", "linkedin_data_export_zip", "paste_profile_text", "linkedin_pdf"],
        "profile": profile_out(profile),
    }


@router.post("/linkedin/scan")
def scan_linkedin(
    payload: LinkedInScanRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Scan the profile URL itself and store what it contains.

    LinkedIn serves member profiles only to a signed-in session, so the user's
    own ``li_at`` cookie is used when supplied. It is encrypted at rest and the
    fetched page is parsed exactly like pasted profile text.
    """
    profile = get_or_create_profile(db, user)
    normalized = normalize_linkedin_url(payload.linkedin_url or profile.linkedin_url or "")
    if not normalized:
        raise HTTPException(status_code=400, detail="Add your LinkedIn profile URL first (/in/... or /pub/...)")

    profile.linkedin_url = normalized
    raw = dict(profile.linkedin_raw or {})
    supplied = normalize_session_cookie(payload.session_cookie)
    if supplied:
        raw["session"] = {
            "cookie_encrypted": encrypt_secret(supplied),
            "connected_at": datetime.now(timezone.utc).isoformat(),
        }
    session_cookie = decrypt_secret((raw.get("session") or {}).get("cookie_encrypted")) or ""

    fetch = fetch_profile_text(normalized, session_cookie)
    if not fetch["ok"]:
        raw["last_scan"] = {
            "ok": False,
            "reason": fetch["reason"],
            "status_code": fetch["status_code"],
            "attempted_at": datetime.now(timezone.utc).isoformat(),
        }
        profile.linkedin_raw = raw
        profile.profile_completeness = compute_completeness(profile)
        audit.log_event(
            db,
            user.id,
            "profile.linkedin_scan_blocked",
            "profile",
            profile.id,
            meta={"status_code": fetch["status_code"], "used_session": fetch["used_session"]},
        )
        db.commit()
        raise HTTPException(
            status_code=409,
            detail={
                "message": fetch["reason"],
                "requires_session": bool(fetch.get("requires_session")) or not session_cookie,
                "session_expired": bool(session_cookie),
                "status_code": fetch["status_code"],
            },
        )

    try:
        parsed, mode, model = parse_linkedin_text(fetch["text"], normalized)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    apply_parsed_data(db, profile, parsed, "linkedin_scan", mode)
    profile.linkedin_source = "profile_scan"
    raw["last_scan"] = {
        "ok": True,
        "scanned_at": datetime.now(timezone.utc).isoformat(),
        "characters": len(fetch["text"]),
        "ai_mode": mode,
        "model": model,
    }
    profile.linkedin_raw = raw
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(
        db,
        user.id,
        "profile.linkedin_scan",
        "profile",
        profile.id,
        meta={"characters": len(fetch["text"]), "ai_mode": mode},
    )
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    matches = _maybe_recalculate(db, user)
    counts = {
        "experiences": len(parsed.get("experiences") or []),
        "education": len(parsed.get("education") or []),
        "skills": len(parsed.get("skills") or []),
        "certifications": len(parsed.get("certifications") or []),
        "projects": len(parsed.get("projects") or []),
    }
    return {
        "profile": profile_out(profile),
        "ai_mode": mode,
        "model": model,
        "characters_extracted": len(fetch["text"]),
        "counts": counts,
        "match_stats": matches,
        "message": (
            f"LinkedIn profile scanned: {counts['experiences']} roles, {counts['education']} education entries, "
            f"{counts['skills']} skills stored."
        ),
    }


@router.delete("/linkedin/session")
def forget_linkedin_session(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Remove the stored LinkedIn session cookie."""
    profile = get_or_create_profile(db, user)
    raw = dict(profile.linkedin_raw or {})
    raw.pop("session", None)
    profile.linkedin_raw = raw
    audit.log_event(db, user.id, "profile.linkedin_session_removed", "profile", profile.id)
    db.commit()
    return {"ok": True, "linkedin_session_connected": False, "message": "LinkedIn session cookie removed"}


@router.post("/linkedin/upload")
async def upload_linkedin_pdf(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    _validate_upload(file, data)
    try:
        parsed, mode, model = parse_linkedin_pdf(file.filename or "linkedin.pdf", data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse the document: {exc}") from exc
    profile = get_or_create_profile(db, user)
    apply_parsed_data(db, profile, parsed, "linkedin_pdf", mode)
    if parsed.get("linkedin_url") and not profile.linkedin_url:
        profile.linkedin_url = normalize_linkedin_url(parsed["linkedin_url"]) or parsed["linkedin_url"]
    profile.linkedin_source = "pdf_upload"
    profile.resume_filename = profile.resume_filename or (file.filename or "")
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(db, user.id, "profile.linkedin_pdf", "profile", profile.id, meta={"ai_mode": mode})
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    matches = _maybe_recalculate(db, user)
    return {
        "profile": profile_out(profile),
        "ai_mode": mode,
        "model": model,
        "match_stats": matches,
        "message": "LinkedIn export parsed into your profile",
    }


@router.post("/linkedin/export")
async def upload_linkedin_export(
    file: UploadFile = File(...),
    linkedin_url: str | None = Form(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Import LinkedIn's official data export ZIP (Settings -> Data privacy)."""
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb}MB limit")
    if len(data) < 100:
        raise HTTPException(status_code=400, detail="File looks empty or unreadable")
    if not (file.filename or "").lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Upload the LinkedIn data export .zip file")
    try:
        parsed, mode, model = parse_linkedin_export(file.filename or "linkedin-export.zip", data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if linkedin_url:
        normalized = normalize_linkedin_url(linkedin_url)
        if normalized:
            parsed["linkedin_url"] = normalized

    profile = get_or_create_profile(db, user)
    apply_parsed_data(db, profile, parsed, "linkedin_export", mode)
    if parsed.get("linkedin_url") and not profile.linkedin_url:
        profile.linkedin_url = parsed["linkedin_url"]
    profile.linkedin_source = "data_export"
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(
        db,
        user.id,
        "profile.linkedin_export",
        "profile",
        profile.id,
        meta={"roles": len(parsed.get("experiences") or []), "skills": len(parsed.get("skills") or [])},
    )
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    matches = _maybe_recalculate(db, user)
    return {
        "profile": profile_out(profile),
        "ai_mode": mode,
        "model": model,
        "counts": {
            "experiences": len(parsed.get("experiences") or []),
            "education": len(parsed.get("education") or []),
            "skills": len(parsed.get("skills") or []),
            "certifications": len(parsed.get("certifications") or []),
            "languages": len(parsed.get("languages") or []),
            "achievements": len(parsed.get("achievements") or []),
            "publications": len(parsed.get("publications") or []),
        },
        "match_stats": matches,
        "message": "LinkedIn data export parsed into your profile",
    }


@router.post("/linkedin/text")
def import_linkedin_text(
    payload: LinkedInTextRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Parse profile text the user copied from their own signed-in LinkedIn session."""
    try:
        parsed, mode, model = parse_linkedin_text(payload.text, payload.linkedin_url or "")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    profile = get_or_create_profile(db, user)
    apply_parsed_data(db, profile, parsed, "linkedin_text", mode)
    if parsed.get("linkedin_url") and not profile.linkedin_url:
        profile.linkedin_url = parsed["linkedin_url"]
    profile.linkedin_source = "pasted_text"
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(
        db,
        user.id,
        "profile.linkedin_text",
        "profile",
        profile.id,
        meta={"chars": len(payload.text), "ai_mode": mode},
    )
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    matches = _maybe_recalculate(db, user)
    return {
        "profile": profile_out(profile),
        "ai_mode": mode,
        "model": model,
        "match_stats": matches,
        "message": "LinkedIn profile text parsed into your profile",
    }


@router.post("/resume")
async def upload_resume(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    _validate_upload(file, data)
    try:
        text = extract_text(file.filename or "resume.pdf", data)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read the file: {exc}") from exc
    if len(text.strip()) < 60:
        raise HTTPException(
            status_code=422,
            detail="No readable text found. If this is a scanned PDF, upload a DOCX or paste your details manually.",
        )
    github_hint = ""
    if user.github_account:
        github_hint = f"GitHub account connected: {user.github_account.login}"
    parsed, mode, model = parse_resume_text(text, github_hint)

    profile = get_or_create_profile(db, user)
    apply_parsed_data(db, profile, parsed, "resume", mode)
    profile.resume_filename = (file.filename or "")[:300]
    profile.resume_text = text[:40000]
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(db, user.id, "profile.resume_upload", "profile", profile.id, meta={"ai_mode": mode, "chars": len(text)})
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    matches = _maybe_recalculate(db, user)
    return {
        "profile": profile_out(profile),
        "ai_mode": mode,
        "model": model,
        "characters_extracted": len(text),
        "match_stats": matches,
        "message": "Resume parsed. Review the extracted details and correct anything that looks wrong.",
    }


@router.post("/manual")
def ingest_manual(
    payload: ManualProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parsed = build_manual_profile(payload.model_dump())
    profile = get_or_create_profile(db, user)
    apply_parsed_data(db, profile, parsed, "manual", "heuristic")
    profile.profile_completeness = compute_completeness(profile)
    if payload.preferred_roles or payload.preferred_locations or payload.employment_types:
        prefs = get_or_create_settings(db, user)
        prefs.preferred_roles = payload.preferred_roles or prefs.preferred_roles
        prefs.preferred_locations = payload.preferred_locations or prefs.preferred_locations
        prefs.employment_types = payload.employment_types or prefs.employment_types
    audit.log_event(db, user.id, "profile.manual", "profile", profile.id)
    db.commit()
    refresh_embedding(db, profile)
    rebuild_profile_analysis(db, profile, force_llm=False)
    db.commit()
    db.refresh(profile)
    _maybe_recalculate(db, user)
    return {"profile": profile_out(profile), "message": "Profile saved from manual input"}


@router.get("/analysis")
def profile_analysis(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    if not profile.analysis:
        rebuild_profile_analysis(db, profile, force_llm=False)
        db.commit()
    return {
        "analysis": profile.analysis,
        "profile_completeness": profile.profile_completeness,
        "skills_count": len(profile.skills),
        "sources": profile.data_sources or [],
        "ai_mode": profile.ai_mode,
    }


@router.post("/analysis/rebuild")
def rebuild_analysis(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, user)
    analysis = rebuild_profile_analysis(db, profile, force_llm=True)
    refresh_embedding(db, profile)
    db.commit()
    return {"analysis": analysis, "ai_mode": analysis.get("ai_mode", "heuristic")}


@router.put("/skills")
def replace_skills(
    payload: SkillsReplaceRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, user)
    for existing in list(profile.skills):
        db.delete(existing)
    db.flush()
    seen: set[str] = set()
    for item in payload.skills:
        name = canonical_skill(item.name.strip())
        key = normalize_skill(name)
        if not key or key in seen:
            continue
        seen.add(key)
        db.add(
            CandidateSkill(
                profile_id=profile.id,
                name=name,
                name_normalized=key,
                category=item.category or skill_category(name),
                proficiency=item.proficiency,
                evidence_sources=["manual"],
                verified=False,
                confidence=0.9,
            )
        )
    sources = list(profile.data_sources or [])
    if "manual" not in sources:
        sources.append("manual")
    profile.data_sources = sources
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(db, user.id, "profile.skills_replace", "profile", profile.id, meta={"count": len(seen)})
    db.commit()
    refresh_embedding(db, profile)
    db.commit()
    db.refresh(profile)
    _maybe_recalculate(db, user)
    return {"profile": profile_out(profile), "count": len(seen)}


@router.post("/preferences")
def update_preferences(
    payload: PreferencesRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, user)
    prefs = get_or_create_settings(db, user)
    profile.preferred_roles = payload.preferred_roles
    profile.preferred_locations = payload.preferred_locations
    profile.employment_types = payload.employment_types
    if payload.career_goal is not None:
        profile.career_goal = payload.career_goal
    prefs.preferred_roles = payload.preferred_roles
    prefs.preferred_locations = payload.preferred_locations
    prefs.employment_types = payload.employment_types
    prefs.min_match_score = payload.min_match_score
    prefs.remote_only = payload.remote_only
    profile.profile_completeness = compute_completeness(profile)
    audit.log_event(db, user.id, "profile.preferences", "profile", profile.id)
    db.commit()
    refresh_embedding(db, profile)
    db.commit()
    stats = _maybe_recalculate(db, user)
    return {
        "profile": profile_out(profile),
        "settings": settings_out(prefs),
        "match_stats": stats,
        "message": "Preferences saved and matches recalculated",
    }


@router.post("/onboarding/complete")
def complete_onboarding(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = get_or_create_profile(db, user)
    profile.profile_completeness = compute_completeness(profile)
    user.onboarding_completed = True
    user.onboarding_step = 8
    audit.log_event(db, user.id, "profile.onboarding_complete", "user", user.id)
    db.commit()
    stats = _maybe_recalculate(db, user)
    return {"ok": True, "profile_completeness": profile.profile_completeness, "match_stats": stats}


@router.delete("")
def delete_profile_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """GDPR-style erasure of the candidate profile and derived intelligence."""
    profile = user.profile
    if profile:
        db.delete(profile)
    if user.github_account:
        db.delete(user.github_account)
    if user.gmail_account:
        db.delete(user.gmail_account)
    audit.log_event(db, user.id, "profile.delete", "user", user.id)
    db.commit()
    return {"ok": True, "message": "Profile, GitHub connection and Gmail connection deleted"}
