"""Candidate profile assembly: merge resume, LinkedIn and GitHub into one record."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CandidateProfile, CandidateSkill, Certification, Education, Experience, User, UserSettings
from app.services.ai.provider import embed_text, get_provider
from app.services.ai.prompts import CANDIDATE_SYSTEM
from app.services.resume_parser import parse_date_iso
from app.services.text import canonical_skill, extract_skills, normalize_skill, skill_category, truncate

logger = logging.getLogger(__name__)

SOURCE_PRIORITY = {
    "manual": 4,
    "linkedin_export": 3,
    "linkedin_text": 3,
    "linkedin_pdf": 3,
    # A scan reads the live profile page, so it carries the same weight as an
    # export and outranks a resume's thinner summary of the same history.
    "linkedin_scan": 3,
    "resume": 2,
    "github": 1,
    "": 0,
}


def get_or_create_settings(db: Session, user: User) -> UserSettings:
    if user.settings:
        return user.settings
    stmt = select(UserSettings).where(UserSettings.user_id == user.id)
    settings_row = db.execute(stmt).scalar_one_or_none()
    if settings_row:
        return settings_row
    settings_row = UserSettings(user_id=user.id, preferred_locations=[], preferred_roles=[], employment_types=[])
    db.add(settings_row)
    db.flush()
    return settings_row


def get_or_create_profile(db: Session, user: User) -> CandidateProfile:
    if user.profile:
        return user.profile
    stmt = select(CandidateProfile).where(CandidateProfile.user_id == user.id)
    profile = db.execute(stmt).scalar_one_or_none()
    if profile:
        return profile
    profile = CandidateProfile(
        user_id=user.id,
        full_name=user.full_name or "",
        preferred_roles=[],
        preferred_locations=[],
        employment_types=[],
        data_sources=[],
    )
    db.add(profile)
    db.flush()
    return profile


def _merge_scalar(profile: CandidateProfile, attr: str, value: Any, source: str) -> None:
    if value in (None, "", [], {}):
        return
    current = getattr(profile, attr, None)
    overrides = profile.manual_overrides or {}
    if attr in overrides and source != "manual":
        return
    if current in (None, "", [], {}):
        setattr(profile, attr, value)
        return
    # higher-priority source wins
    existing_sources = profile.data_sources or []
    existing_source = existing_sources[-1] if existing_sources else ""
    if SOURCE_PRIORITY.get(source, 0) >= SOURCE_PRIORITY.get(existing_source, 0):
        setattr(profile, attr, value)


def apply_parsed_data(
    db: Session,
    profile: CandidateProfile,
    data: dict[str, Any],
    source: str,
    ai_mode: str,
) -> CandidateProfile:
    """Write parsed candidate data into the profile, deduplicating nested records."""
    for attr in ("full_name", "headline", "summary", "location", "linkedin_url", "portfolio_url", "public_email", "phone"):
        key = "email" if attr == "public_email" else attr
        value = data.get(key)
        if value:
            _merge_scalar(profile, attr, str(value)[:2000], source)

    if data.get("summary") and not profile.about:
        profile.about = truncate(str(data["summary"]), 4000)

    gy = data.get("graduation_year")
    if gy and not profile.graduation_year:
        try:
            profile.graduation_year = int(gy)
        except (TypeError, ValueError):
            pass

    try:
        yoe = float(data.get("years_experience") or 0)
        if yoe > profile.years_experience:
            profile.years_experience = round(min(yoe, 50), 1)
    except (TypeError, ValueError):
        pass

    for key in ("career_interests", "preferred_roles", "preferred_locations"):
        values = data.get(key) or []
        if values and not getattr(profile, {"career_interests": "professional_interests"}.get(key, key), None):
            target = {"career_interests": "professional_interests"}.get(key, key)
            setattr(profile, target, [str(v)[:120] for v in values][:20])

    if data.get("achievements") and not profile.achievements:
        profile.achievements = [str(a)[:400] for a in data["achievements"]][:20]
    if data.get("publications") and not profile.publications:
        profile.publications = [str(p)[:400] for p in data["publications"]][:20]
    if data.get("languages") and not profile.languages:
        profile.languages = [str(lg)[:80] for lg in data["languages"]][:20]

    _upsert_skills(db, profile, data.get("skills") or [], source)
    _upsert_education(db, profile, data.get("education") or [], source)
    _upsert_experiences(db, profile, data.get("experiences") or [], source)
    _upsert_certifications(db, profile, data.get("certifications") or [], source)

    sources = list(profile.data_sources or [])
    if source not in sources:
        sources.append(source)
    profile.data_sources = sources
    profile.ai_mode = ai_mode if ai_mode == "llm" else profile.ai_mode or "heuristic"
    profile.profile_completeness = compute_completeness(profile)
    db.flush()
    return profile


def _upsert_skills(db: Session, profile: CandidateProfile, skills: list, source: str) -> None:
    existing = {s.name_normalized: s for s in profile.skills}
    for item in skills:
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict):
            continue
        name = canonical_skill(str(item.get("name") or "").strip())
        if not name or len(name) > 80:
            continue
        key = normalize_skill(name)
        if not key:
            continue
        if key in existing:
            skill = existing[key]
            evidence = list(skill.evidence_sources or [])
            if source not in evidence:
                evidence.append(source)
            skill.evidence_sources = evidence
            if source == "github":
                skill.verified = True
                skill.confidence = max(skill.confidence, 0.85)
            continue
        skill = CandidateSkill(
            profile_id=profile.id,
            name=name,
            name_normalized=key,
            category=str(item.get("category") or skill_category(name))[:60],
            proficiency="working",
            evidence_sources=[source],
            verified=source == "github",
            confidence=0.9 if source == "github" else 0.7 if source == "manual" else 0.6,
        )
        profile.skills.append(skill)
        existing[key] = skill
    db.flush()


def _upsert_education(db: Session, profile: CandidateProfile, rows: list, source: str) -> None:
    existing = {(e.institution or "").lower() for e in profile.education}
    for row in rows:
        if not isinstance(row, dict):
            continue
        institution = str(row.get("institution") or "")[:300]
        if not institution or institution.lower() in existing:
            continue
        start_year = row.get("start_year")
        end_year = row.get("end_year")
        profile.education.append(
            Education(
                profile_id=profile.id,
                institution=institution,
                degree=str(row.get("degree") or "")[:200],
                field_of_study=str(row.get("field_of_study") or "")[:200],
                start_year=int(start_year) if str(start_year).isdigit() else None,
                end_year=int(end_year) if str(end_year).isdigit() else None,
                grade=str(row.get("grade") or "")[:60],
                location=str(row.get("location") or "")[:200],
                source=source,
            )
        )
        existing.add(institution.lower())
    db.flush()


def _upsert_experiences(db: Session, profile: CandidateProfile, rows: list, source: str) -> None:
    existing = {(e.company.lower(), e.title.lower()): e for e in profile.experiences}
    for row in rows:
        if not isinstance(row, dict):
            continue
        company = str(row.get("company") or "")[:300]
        title = str(row.get("title") or "")[:300]
        if not title:
            continue
        known = existing.get((company.lower(), title.lower()))
        if known is not None:
            # Keep the user's record, but fill detail a richer source brought.
            description = str(row.get("description") or "")[:8000]
            if description and not known.description:
                known.description = description
            if not known.highlights and known.description:
                known.highlights = [h[:500] for h in (row.get("highlights") or [])][:10]
            if not known.technologies:
                known.technologies = [str(t)[:60] for t in (row.get("technologies") or [])][:25]
            if not known.location and row.get("location"):
                known.location = str(row["location"])[:200]
            continue
        highlights = row.get("highlights") or []
        if isinstance(highlights, str):
            highlights = [highlights]
        profile.experiences.append(
            Experience(
                profile_id=profile.id,
                company=company,
                title=title,
                employment_type=str(row.get("employment_type") or "internship")[:60],
                location=str(row.get("location") or "")[:200],
                start_date=parse_date_iso(str(row.get("start_date") or "")),
                end_date=parse_date_iso(str(row.get("end_date") or "")),
                is_current=bool(row.get("is_current")),
                description=str(row.get("description") or "")[:8000],
                highlights=[str(h)[:500] for h in highlights][:10],
                technologies=[str(t)[:60] for t in (row.get("technologies") or [])][:25],
                source=source,
            )
        )
        existing[(company.lower(), title.lower())] = profile.experiences[-1]
    db.flush()


def _upsert_certifications(db: Session, profile: CandidateProfile, rows: list, source: str) -> None:
    existing = {(c.name or "").lower() for c in profile.certifications}
    for row in rows:
        if not isinstance(row, dict):
            continue
        name = str(row.get("name") or "")[:300]
        if not name or name.lower() in existing:
            continue
        profile.certifications.append(
            Certification(
                profile_id=profile.id,
                name=name,
                issuer=str(row.get("issuer") or "")[:300],
                issue_date=parse_date_iso(str(row.get("issue_date") or "")),
                credential_url=str(row.get("credential_url") or "")[:600],
                source=source,
            )
        )
        existing.add(name.lower())
    db.flush()


def compute_completeness(profile: CandidateProfile) -> int:
    checks = [
        bool(profile.full_name),
        bool(profile.headline or profile.summary),
        bool(profile.location),
        bool(profile.linkedin_url),
        bool(profile.graduation_year),
        len(profile.skills) >= 5,
        bool(profile.education),
        bool(profile.experiences),
        bool(profile.preferred_roles),
        bool(profile.preferred_locations),
        bool(profile.employment_types),
    ]
    return int(round(100 * sum(1 for c in checks if c) / len(checks)))


def profile_text(profile: CandidateProfile, include_projects: bool = True) -> str:
    """Compact, factual candidate description for prompts and matching."""
    parts: list[str] = []
    if profile.full_name:
        parts.append(f"Name: {profile.full_name}")
    if profile.headline:
        parts.append(f"Headline: {profile.headline}")
    if profile.location:
        parts.append(f"Location: {profile.location}")
    if profile.graduation_year:
        parts.append(f"Graduation year: {profile.graduation_year}")
    parts.append(f"Years of experience: {profile.years_experience:.1f}")
    if profile.summary:
        parts.append(f"Summary: {truncate(profile.summary, 900)}")
    if profile.education:
        edu = "; ".join(
            f"{e.degree} {e.field_of_study} at {e.institution} ({e.start_year or '?'}-{e.end_year or '?'})".strip()
            for e in profile.education[:3]
        )
        parts.append(f"Education: {edu}")
    if profile.experiences:
        exp = "; ".join(
            f"{e.title} at {e.company} ({e.employment_type})" for e in profile.experiences[:6]
        )
        parts.append(f"Experience: {exp}")
    if profile.skills:
        parts.append("Skills: " + ", ".join(s.name for s in profile.skills[:50]))
    if profile.preferred_roles:
        parts.append("Preferred roles: " + ", ".join(profile.preferred_roles))
    if profile.preferred_locations:
        parts.append("Preferred locations: " + ", ".join(profile.preferred_locations))
    if profile.employment_types:
        parts.append("Employment preference: " + ", ".join(profile.employment_types))
    if include_projects and profile.user and profile.user.github_account:
        projects = []
        for repo in profile.user.github_account.repositories:
            if repo.is_excluded:
                continue
            intel = repo.intelligence
            if intel and intel.quality_score >= 20:
                tech = ", ".join(intel.technologies or [])
                projects.append(f"{intel.project_name} ({tech}): {truncate(intel.description, 200)} [{repo.html_url}]")
        if projects:
            parts.append("Projects: " + " | ".join(projects[:8]))
    return "\n".join(parts)


def refresh_embedding(db: Session, profile: CandidateProfile) -> str:
    text = profile_text(profile)
    vector, mode = embed_text(text)
    if vector:
        profile.embedding = vector
        profile.embedding_updated_at = datetime.now(timezone.utc)
        db.flush()
    return mode


def rebuild_profile_analysis(db: Session, profile: CandidateProfile, force_llm: bool = True) -> dict[str, Any]:
    """Rule-based analysis always; LLM enrichment when available."""
    skills = [s.name for s in profile.skills]
    categories: dict[str, int] = {}
    for s in profile.skills:
        categories[s.category] = categories.get(s.category, 0) + 1
    strongest = sorted(categories.items(), key=lambda kv: kv[1], reverse=True)[:4]

    repos = []
    if profile.user and profile.user.github_account:
        repos = [r for r in profile.user.github_account.repositories if not r.is_excluded]
    verified_projects = [r for r in repos if not r.is_fork and (r.intelligence is not None)]
    contributions = [r for r in repos if r.is_fork and r.intelligence is not None]

    analysis: dict[str, Any] = {
        "skills_count": len(skills),
        "skill_categories": categories,
        "top_categories": [c for c, _ in strongest],
        "projects_analyzed": len(verified_projects),
        "original_projects": len([r for r in repos if not r.is_fork]),
        "forked_projects": len([r for r in repos if r.is_fork]),
        "verified_contributions": len(contributions),
        "suggested_roles": _suggest_roles(profile, skills),
        "strengths": _strengths(profile, strongest),
        "gaps": _gaps(profile),
        "profile_completeness": compute_completeness(profile),
        "data_sources": profile.data_sources or [],
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ai_mode": "heuristic",
    }

    if force_llm:
        provider = get_provider()
        result = provider.structured(
            system=CANDIDATE_SYSTEM,
            user=(
                "Given this candidate profile, return JSON with keys: "
                "headline (max 12 words), summary (3 sentences, factual), "
                "suggested_roles (array of 5 role titles), strengths (array), gaps (array). "
                "Use only the supplied facts.\n\n" + profile_text(profile)
            ),
            fallback=lambda: {},
            temperature=0.3,
        )
        if result.is_llm and result.data:
            analysis["ai_mode"] = "llm"
            analysis["llm_summary"] = truncate(str(result.data.get("summary") or ""), 1200)
            analysis["llm_headline"] = str(result.data.get("headline") or "")[:300]
            if isinstance(result.data.get("suggested_roles"), list):
                analysis["suggested_roles"] = [str(r)[:120] for r in result.data["suggested_roles"]][:8]
            if isinstance(result.data.get("strengths"), list):
                analysis["strengths"] = [str(s)[:300] for s in result.data["strengths"]][:8]
            if isinstance(result.data.get("gaps"), list):
                analysis["gaps"] = [str(g)[:300] for g in result.data["gaps"]][:8]
            if analysis.get("llm_headline") and not profile.headline:
                profile.headline = analysis["llm_headline"]

    profile.analysis = analysis
    db.flush()
    return analysis


def _suggest_roles(profile: CandidateProfile, skills: list[str]) -> list[str]:
    joined = " ".join(skills).lower()
    roles: list[str] = []
    if any(k in joined for k in ("react", "javascript", "html", "css", "tailwind")):
        roles.append("Frontend Developer")
    if any(k in joined for k in ("spring boot", "node.js", "fastapi", "django", "flask", "rest api")):
        roles.append("Backend Developer")
    if "react" in joined and any(k in joined for k in ("spring boot", "node.js", "fastapi")):
        roles.append("Full Stack Developer")
    if any(k in joined for k in ("machine learning", "deep learning", "llm", "nlp", "pytorch", "tensorflow", "rag")):
        roles.append("AI/ML Engineer")
    if any(k in joined for k in ("pandas", "sql", "power bi", "tableau", "data analysis")):
        roles.append("Data Analyst")
    if any(k in joined for k in ("docker", "kubernetes", "aws", "ci/cd", "terraform")):
        roles.append("DevOps Engineer")
    if any(k in joined for k in ("flutter", "android", "react native", "ios")):
        roles.append("Mobile Developer")
    if not roles:
        roles = ["Software Engineer", "Junior Developer", "Technology Intern"]
    if profile.seniority in {"student", "intern", ""} and "Intern" not in roles[-1]:
        roles.append("Software Engineering Intern")
    return roles[:8]


def _strengths(profile: CandidateProfile, strongest: list[tuple[str, int]]) -> list[str]:
    out: list[str] = []
    if strongest:
        out.append(
            "Broadest skill coverage in "
            + ", ".join(f"{cat} ({count})" for cat, count in strongest)
        )
    if profile.experiences:
        out.append(f"{len(profile.experiences)} internship/work experience entries on record")
    if profile.user and profile.user.github_account:
        repos = [r for r in profile.user.github_account.repositories if not r.is_excluded]
        original = [r for r in repos if not r.is_fork]
        if original:
            out.append(f"{len(original)} original public repositories with verifiable code")
    if profile.graduation_year:
        out.append(f"Graduating {profile.graduation_year}")
    return out


def _gaps(profile: CandidateProfile) -> list[str]:
    gaps: list[str] = []
    if not profile.experiences:
        gaps.append("No work experience captured yet")
    if len(profile.skills) < 8:
        gaps.append("Skill list is thin; add more from projects or resume")
    if not profile.resume_text:
        gaps.append("No resume uploaded")
    if not (profile.user and profile.user.github_account):
        gaps.append("GitHub not connected; project evidence is missing")
    if not profile.preferred_roles:
        gaps.append("Preferred roles not selected")
    return gaps


def detect_skills_from_github(db: Session, profile: CandidateProfile) -> list[str]:
    """Add verified skills inferred from repository languages/dependencies."""
    from app.services.text import extract_skills

    account = profile.user.github_account if profile.user else None
    if not account:
        return []
    found: set[str] = set()
    for repo in account.repositories:
        if repo.is_excluded:
            continue
        for lang in (repo.languages or {}).keys():
            found.add(lang)
        for dep in repo.dependencies or []:
            found.add(str(dep))
        if repo.description:
            found.update(extract_skills(repo.description))
    skills = [{"name": s, "category": skill_category(s)} for s in sorted(found)]
    _upsert_skills(db, profile, skills, "github")
    sources = list(profile.data_sources or [])
    if found and "github" not in sources:
        sources.append("github")
        profile.data_sources = sources
    return sorted(found)
