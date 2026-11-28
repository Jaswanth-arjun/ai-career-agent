"""LinkedIn ingestion.

We do **not** scrape LinkedIn. Automated access to profile pages violates their
terms and is blocked server-side anyway. Instead we:

1. Validate and normalise the profile URL.
2. Probe it once, unauthenticated, to report honestly whether public access exists.
3. Accept the official "Save to PDF" export (or a resume) for extraction.

The result always states which path was used, so the UI can show the user exactly
where each field came from.
"""
from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.config import settings
from app.services.resume_parser import extract_text, parse_resume_text
from app.services.text import domain_from_url

LINKEDIN_RE = re.compile(r"^https?://([a-z]{2,3}\.)?linkedin\.com/(in|pub)/([A-Za-z0-9\-_%]+)", re.IGNORECASE)


def normalize_linkedin_url(url: str) -> str | None:
    if not url:
        return None
    candidate = url.strip()
    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate
    if "linkedin.com" not in candidate.lower():
        return None
    m = LINKEDIN_RE.match(candidate)
    if not m:
        return None
    slug = m.group(3)
    prefix = "pub" if m.group(2) == "pub" else "in"
    return f"https://www.linkedin.com/{prefix}/{slug}"


def linkedin_slug(url: str) -> str:
    normalized = normalize_linkedin_url(url) or ""
    parts = normalized.rstrip("/").split("/")
    return parts[-1] if parts else ""


def probe_public_profile(url: str) -> dict[str, Any]:
    """Single unauthenticated GET. No retries, no header spoofing, no auth bypass."""
    result: dict[str, Any] = {
        "url": url,
        "accessible": False,
        "status_code": None,
        "reason": "",
        "requires_document": True,
    }
    if not settings.enable_live_discovery:
        result["reason"] = "live discovery disabled in configuration"
        return result
    try:
        with httpx.Client(
            timeout=min(settings.http_timeout_seconds, 15),
            follow_redirects=False,
            headers={"User-Agent": settings.discovery_user_agent},
        ) as client:
            resp = client.get(url)
        result["status_code"] = resp.status_code
        if resp.status_code == 200 and "linkedin.com/authwall" not in str(resp.url):
            result["accessible"] = True
            result["requires_document"] = False
            result["reason"] = "public profile HTML reachable"
        elif resp.status_code in (999, 403, 429):
            result["reason"] = (
                "LinkedIn returned an access-control response. Automated profile access is not permitted; "
                "upload your LinkedIn PDF export or resume instead."
            )
        elif resp.status_code in (301, 302, 303, 307, 308):
            result["reason"] = "LinkedIn redirected to a sign-in wall; profile is not publicly accessible."
        else:
            result["reason"] = f"LinkedIn responded with HTTP {resp.status_code}."
    except Exception as exc:
        result["reason"] = f"Profile could not be reached: {str(exc)[:200]}"
    return result


def extract_public_fields(html: str) -> dict[str, Any]:
    """Extract only the OpenGraph fields a public page exposes (no scraping loop)."""
    from app.services.ai.guard import sanitize_external

    fields: dict[str, Any] = {}
    if not html:
        return fields
    title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html, re.I)
    desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if title:
        fields["og_title"] = sanitize_external(title.group(1), 300)
    if desc:
        fields["og_description"] = sanitize_external(desc.group(1), 1000)
    return fields


def parse_linkedin_pdf(filename: str, data: bytes) -> tuple[dict[str, Any], str, str]:
    """LinkedIn's own PDF export is a structured document; parse it like a resume."""
    text = extract_text(filename, data)
    if not text.strip():
        raise ValueError("Could not read any text from the uploaded file")
    data_out, mode, model = parse_resume_text(text, github_hint="Source: LinkedIn profile export")
    data_out["source"] = "linkedin_pdf"
    return data_out, mode, model


def build_manual_profile(payload: dict[str, Any]) -> dict[str, Any]:
    """Manual entry fallback: trust the user's own input, mark it as such."""
    from app.services.text import canonical_skill, extract_skills, skill_category

    skills = payload.get("skills") or []
    if isinstance(skills, str):
        skills = [s.strip() for s in re.split(r"[,;|]", skills) if s.strip()]
    normalised = []
    for s in skills:
        if isinstance(s, dict):
            name = canonical_skill(str(s.get("name") or ""))
        else:
            name = canonical_skill(str(s))
        if name:
            normalised.append({"name": name, "category": skill_category(name), "evidence": "manual"})
    if not normalised:
        normalised = [
            {"name": s, "category": skill_category(s), "evidence": "manual"}
            for s in extract_skills(" ".join(str(v) for v in payload.values()))
        ]
    return {
        "full_name": payload.get("full_name", ""),
        "headline": payload.get("headline", ""),
        "email": payload.get("email", ""),
        "phone": payload.get("phone", ""),
        "location": payload.get("location", ""),
        "summary": payload.get("summary", "") or payload.get("about", ""),
        "graduation_year": payload.get("graduation_year"),
        "years_experience": payload.get("years_experience") or 0,
        "skills": normalised,
        "education": payload.get("education") or [],
        "experiences": payload.get("experiences") or [],
        "projects": payload.get("projects") or [],
        "certifications": payload.get("certifications") or [],
        "achievements": payload.get("achievements") or [],
        "publications": payload.get("publications") or [],
        "languages": payload.get("languages") or [],
        "career_interests": payload.get("professional_interests") or [],
        "preferred_roles": payload.get("preferred_roles") or [],
        "preferred_locations": payload.get("preferred_locations") or [],
        "linkedin_url": payload.get("linkedin_url", ""),
        "github_url": payload.get("github_url", ""),
        "portfolio_url": payload.get("portfolio_url", ""),
        "source": "manual",
    }
