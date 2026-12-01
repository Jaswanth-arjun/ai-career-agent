"""Hybrid candidate↔startup / candidate↔job matching.

Score = weighted sum of interpretable sub-scores (rule-based + lexical-semantic
embeddings) optionally refined by an LLM explanation. Scores are fit indicators,
never probabilities of being hired.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    CandidateJobMatch,
    CandidateProfile,
    CandidateStartupMatch,
    DismissedMatch,
    Job,
    StartupCompany,
    User,
)
from app.services.ai.prompts import MATCH_SCHEMA, MATCH_SYSTEM, match_prompt
from app.services.ai.provider import embed_text, get_provider
from app.services.job_relevance import analyze_job, apply_relevance_penalty, job_quality_tier
from app.services.text import (
    canonical_skill,
    cosine,
    extract_skills,
    jaccard,
    keyword_overlap_score,
    location_match,
    normalize_whitespace,
    truncate,
)

logger = logging.getLogger(__name__)

WEIGHTS_VERSION = "v1"

DEFAULT_JOB_WEIGHTS = {
    "skills": 0.25,
    "projects": 0.20,
    "experience": 0.20,
    "role": 0.15,
    "semantic": 0.10,
    "location": 0.10,
}

DEFAULT_FIT_WEIGHTS = {
    "skills": 0.25,
    "projects": 0.25,
    "product": 0.20,
    "contribution": 0.15,
    "experience": 0.10,
    "location": 0.05,
}

LABELS = {
    "skills": "Technical skills",
    "projects": "Project relevance",
    "experience": "Experience & eligibility",
    "role": "Role compatibility",
    "semantic": "Semantic description similarity",
    "location": "Location compatibility",
    "product": "Startup product relevance",
    "contribution": "Potential contribution",
}

QUALITY_RANK = {
    "not_relevant": 0,
    "weak": 1,
    "moderate": 2,
    "strong": 3,
    "excellent": 4,
}

FAMILY_EVIDENCE = {
    "mobile": ("ios", "swift", "android", "kotlin", "flutter", "react native"),
    "ai_ml": ("ai", "ml", "machine learning", "deep learning", "llm", "pytorch", "tensorflow", "openai", "nlp"),
    "frontend": ("react", "javascript", "typescript", "html", "css", "vue", "angular"),
    "backend": ("java", "spring", "python", "fastapi", "django", "flask", "node.js", "rest api", "api"),
    "fullstack": ("react", "java", "python", "spring", "node.js", "fastapi"),
    "data": ("sql", "pandas", "numpy", "postgresql", "mysql", "analytics"),
    "devops": ("docker", "kubernetes", "aws", "azure", "gcp", "terraform"),
    "qa": ("pytest", "selenium", "playwright", "cypress"),
}


def _job_location_eligible(preferred: list[str], job: Job) -> bool:
    location = (job.location or "").lower()
    if any(pref and pref.lower() in location for pref in preferred):
        return True
    if job.is_remote:
        if any(term in location for term in ("worldwide", "anywhere", "global", "remote - india", "india remote")):
            return True
        if not location:
            return True
        restricted = (
            "usa", "u.s.", "united states", "canada", "latam", "emea", "europe", "uk",
            "germany", "berlin", "munich", "london", "australia", "singapore", "japan",
            "new york", "san francisco", "seattle", "austin", "boston",
        )
        if "remote" in location and not any(term in location for term in restricted):
            return True
    return False


def _role_family_supported(snapshot: CandidateSnapshot, role_family: str, matched: list[str], projects: list[dict]) -> bool:
    aliases = FAMILY_EVIDENCE.get(role_family)
    if not aliases:
        return True
    skills = set(snapshot.skills) | {m.lower() for m in matched}
    if any(alias in skills for alias in aliases):
        return True
    project_families: set[str] = set()
    for project in snapshot.projects:
        project_families |= skill_families(project.technologies)
    for ref in projects:
        project_families |= set(ref.get("shared_families") or [])
    return role_family in project_families


STACK_FAMILIES: dict[str, tuple[str, ...]] = {
    "frontend": ("react", "reactjs", "next.js", "nextjs", "vue", "angular", "svelte", "tailwind", "html", "css", "javascript", "typescript"),
    "java_backend": ("java", "spring", "spring boot", "spring-boot", "hibernate", "jpa", "maven", "gradle"),
    "python_backend": ("python", "fastapi", "django", "flask", "uvicorn", "sqlalchemy", "pydantic"),
    "node_backend": ("node.js", "nodejs", "express", "nestjs", "nest.js"),
    "data": ("sql", "postgresql", "postgres", "mysql", "sqlite", "supabase", "mongodb", "redis", "pandas", "numpy"),
    "ai": ("openai", "openai api", "llm", "rag", "langchain", "machine learning", "deep learning", "nlp", "pytorch", "tensorflow", "transformers"),
    "infra": ("docker", "kubernetes", "aws", "azure", "gcp", "google cloud", "ci/cd", "terraform", "linux"),
    "mobile": ("flutter", "android", "ios", "react native"),
    "qa": ("pytest", "selenium", "playwright", "cypress", "test automation"),
}


def skill_families(technologies: list[str]) -> set[str]:
    joined = " ".join(str(t).lower() for t in technologies or [])
    families: set[str] = set()
    for family, aliases in STACK_FAMILIES.items():
        if any(alias in joined for alias in aliases):
            families.add(family)
    return families


@dataclass
class ProjectRef:
    name: str
    url: str
    technologies: list[str]
    description: str
    embedding: list[float] | None = None
    quality: float = 0.0
    business_relevance: str = ""
    ownership: str = "owner"


@dataclass
class CandidateSnapshot:
    profile_id: str
    user_id: str
    skills: set[str] = field(default_factory=set)
    skill_names: list[str] = field(default_factory=list)
    categories: dict[str, int] = field(default_factory=dict)
    projects: list[ProjectRef] = field(default_factory=list)
    embedding: list[float] | None = None
    years_experience: float = 0.0
    graduation_year: int | None = None
    seniority: str = "student"
    preferred_roles: list[str] = field(default_factory=list)
    preferred_locations: list[str] = field(default_factory=list)
    employment_types: list[str] = field(default_factory=list)
    summary_text: str = ""


def build_snapshot(profile: CandidateProfile) -> CandidateSnapshot:
    skills = {canonical_skill(s.name).lower() for s in profile.skills}
    categories: dict[str, int] = {}
    for s in profile.skills:
        categories[s.category] = categories.get(s.category, 0) + 1

    projects: list[ProjectRef] = []
    account = profile.user.github_account if profile.user else None
    if account:
        for repo in account.repositories:
            if repo.is_excluded:
                continue
            intel = repo.intelligence
            if intel is None:
                continue
            projects.append(
                ProjectRef(
                    name=intel.project_name or repo.name,
                    url=repo.html_url,
                    technologies=[str(t) for t in (intel.technologies or [])],
                    description=intel.description or repo.description or "",
                    embedding=intel.embedding,
                    quality=float(intel.quality_score or 0),
                    business_relevance=intel.business_relevance or "",
                    ownership=intel.ownership_type or repo.ownership_type,
                )
            )
    projects.sort(key=lambda p: (p.quality, len(p.technologies)), reverse=True)

    summary_parts = [profile.summary or "", profile.about or "", " ".join(s.name for s in profile.skills)]
    for exp in profile.experiences[:6]:
        summary_parts.append(f"{exp.title} {exp.company} {exp.description[:400]}")
    return CandidateSnapshot(
        profile_id=profile.id,
        user_id=profile.user_id,
        skills=skills,
        skill_names=[s.name for s in profile.skills],
        categories=categories,
        projects=projects[:12],
        embedding=profile.embedding,
        years_experience=float(profile.years_experience or 0),
        graduation_year=profile.graduation_year,
        seniority=profile.seniority or "student",
        preferred_roles=list(profile.preferred_roles or []),
        preferred_locations=list(profile.preferred_locations or []),
        employment_types=list(profile.employment_types or []),
        summary_text=normalize_whitespace(" ".join(summary_parts))[:6000],
    )


def _weights(base: dict[str, float], override: dict | None) -> dict[str, float]:
    if not override:
        return base
    merged = {**base}
    for k, v in override.items():
        if k in merged:
            try:
                merged[k] = max(0.0, float(v))
            except (TypeError, ValueError):
                continue
    total = sum(merged.values()) or 1.0
    return {k: v / total for k, v in merged.items()}


def _skill_match(snapshot: CandidateSnapshot, required: list[str], preferred: list[str], fallback_text: str) -> tuple[float, list[str], list[str]]:
    req = [canonical_skill(s) for s in (required or []) if str(s).strip()]
    if not req:
        req = extract_skills(fallback_text)[:15]
    pref = [canonical_skill(s) for s in (preferred or []) if str(s).strip()]
    req_set = {r.lower() for r in req}
    pref_set = {p.lower() for p in pref} - req_set

    matched = sorted({s for s in req if s.lower() in snapshot.skills})
    missing = sorted({s for s in req if s.lower() not in snapshot.skills})
    pref_matched = sorted({s for s in pref if s.lower() in snapshot.skills})

    if not req_set:
        base = 0.45
    else:
        base = len(matched) / len(req_set)
    pref_score = (len(pref_matched) / len(pref_set)) if pref_set else 0.0
    score = min(1.0, 0.82 * base + 0.18 * pref_score)
    if matched and base >= 0.6:
        score = min(1.0, score + 0.05)
    return round(score, 4), matched, missing


def _project_relevance(
    snapshot: CandidateSnapshot, target_text: str, target_skills: list[str], k: int = 3
) -> tuple[float, list[dict[str, Any]]]:
    if not snapshot.projects:
        return 0.0, []
    target_skills_set = {canonical_skill(s).lower() for s in target_skills if str(s).strip()}
    target_families = skill_families(target_skills) | skill_families(target_text.split()[:60])
    scored: list[tuple[float, ProjectRef, list[str], list[str]]] = []
    for project in snapshot.projects:
        sim = cosine(project.embedding, _embed_cached(target_text)) if project.embedding else 0.0
        proj_skills = {canonical_skill(t).lower() for t in project.technologies}
        overlap = len(proj_skills & target_skills_set) / max(1, len(target_skills_set)) if target_skills_set else 0.0
        proj_families = skill_families(project.technologies)
        family_overlap = len(proj_families & target_families) / max(1, len(target_families)) if target_families else 0.0
        text_overlap = keyword_overlap_score(
            " ".join([project.description, " ".join(project.technologies)]), target_text, max_terms=25
        )
        quality_norm = min(1.0, project.quality / 100.0)
        score = 0.38 * sim + 0.22 * overlap + 0.18 * family_overlap + 0.12 * text_overlap + 0.10 * quality_norm
        scored.append((score, project, sorted(proj_skills & target_skills_set), sorted(proj_families & target_families)))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:k]
    best = top[0][0] if top else 0.0
    second = top[1][0] if len(top) > 1 else 0.0
    blended = min(1.0, 0.72 * best + 0.28 * second) if top else 0.0
    refs = [
        {
            "name": p.name,
            "url": p.url,
            "technologies": p.technologies[:8],
            "shared_technologies": shared,
            "shared_families": families,
            "why": (
                f"Built with {', '.join(shared[:4])}, which this role/company also uses."
                if shared
                else (
                    f"Uses the same stack area ({', '.join(f.replace('_', ' ') for f in families[:3])})."
                    if families
                    else truncate(p.description, 160) or "Repository analysed from GitHub evidence."
                )
            ),
            "ownership": p.ownership,
        }
        for _, p, shared, families in top
        if _ > 0.05
    ]
    return round(float(blended), 4), refs


EMAIL_PROJECT_WEIGHTS = {
    "embedding": 0.16,
    "skills": 0.34,
    "families": 0.24,
    "text": 0.14,
    "quality": 0.12,
}


def _plain_project_reason(project: ProjectRef, shared: list[str], families: list[str]) -> str:
    """One simple sentence a human would actually write about the project."""
    if shared:
        return f"I built it with {', '.join(shared[:3])}, the same tools your team uses."
    if families:
        area = ", ".join(f.replace("_", " ") for f in families[:2])
        return f"It is the same kind of work ({area})."
    return truncate(project.description, 140) or "A project I built and shipped myself."


def rank_projects_for_target(
    profile: CandidateProfile,
    target_text: str,
    target_skills: list[str] | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Rank the candidate's current projects against one company or one job.

    The stored ``relevant_projects`` on a match can be stale, so outreach ranks
    again from the live repository set. Most of the weight sits on specific
    technology overlap, so a draft cites the project that really matches this
    company or posting instead of whichever project has the highest quality score.
    """
    snapshot = build_snapshot(profile)
    if not snapshot.projects:
        return []
    skills = [str(s) for s in (target_skills or []) if str(s).strip()]
    if not skills:
        skills = extract_skills(target_text)[:12]
    target_skills_set = {canonical_skill(s).lower() for s in skills}
    target_families = skill_families(skills) | skill_families(target_text.split()[:60])
    target_vec = _embed_cached(target_text)

    scored: list[tuple[float, ProjectRef, list[str], list[str]]] = []
    for project in snapshot.projects:
        proj_skills = {canonical_skill(t).lower() for t in project.technologies}
        shared = sorted(proj_skills & target_skills_set)
        families = sorted(skill_families(project.technologies) & target_families)
        similarity = cosine(project.embedding, target_vec) if project.embedding else 0.0
        overlap = len(shared) / len(target_skills_set) if target_skills_set else 0.0
        family_overlap = len(families) / len(target_families) if target_families else 0.0
        text_overlap = keyword_overlap_score(
            " ".join([project.description, " ".join(project.technologies)]), target_text, max_terms=25
        )
        quality = min(1.0, project.quality / 100.0)
        score = (
            EMAIL_PROJECT_WEIGHTS["embedding"] * similarity
            + EMAIL_PROJECT_WEIGHTS["skills"] * overlap
            + EMAIL_PROJECT_WEIGHTS["families"] * family_overlap
            + EMAIL_PROJECT_WEIGHTS["text"] * text_overlap
            + EMAIL_PROJECT_WEIGHTS["quality"] * quality
        )
        if not shared:
            # A high-quality project that shares nothing with this company must
            # not win on quality alone.
            score *= 0.55
        if not shared and not families:
            score *= 0.5
        scored.append((round(score, 4), project, shared, families))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "name": project.name,
            "url": project.url,
            "technologies": project.technologies[:8],
            "shared_technologies": shared,
            "shared_families": families,
            "relevance": score,
            "why": _plain_project_reason(project, shared, families),
            "ownership": project.ownership,
        }
        for score, project, shared, families in scored[: max(1, limit)]
    ]


_EMBED_CACHE: dict[str, list[float] | None] = {}


def _embed_cached(text: str) -> list[float] | None:
    key = str(hash(text[:4000]))
    if key in _EMBED_CACHE:
        return _EMBED_CACHE[key]
    vec, _ = embed_text(text[:4000])
    if len(_EMBED_CACHE) > 800:
        _EMBED_CACHE.clear()
    _EMBED_CACHE[key] = vec
    return vec


def _experience_score(snapshot: CandidateSnapshot, experience_required: str, text: str) -> tuple[float, str]:
    m = re.search(r"(\d+)", experience_required or "")
    required_years = int(m.group(1)) if m else None
    if required_years is None:
        if re.search(r"\bintern(ship)?\b", text[:800], re.IGNORECASE):
            required_years = 0
        elif re.search(r"\b(fresher|entry[- ]level|new grad|graduate)\b", text[:1500], re.IGNORECASE):
            required_years = 0
    if required_years is None:
        return 0.55, "Experience requirement not stated in the posting."

    gap = required_years - snapshot.years_experience
    if gap <= 0:
        score, note = 1.0, f"Posting asks for {required_years}+ years; profile shows {snapshot.years_experience:.1f}."
    elif gap <= 1:
        score, note = 0.75, f"Posting asks for {required_years}+ years; candidate has {snapshot.years_experience:.1f}."
    elif gap <= 2:
        score, note = 0.45, f"Posting asks for {required_years}+ years, above current experience."
    else:
        score, note = 0.2, f"Posting asks for {required_years}+ years, well above current experience."

    # Student eligibility signals
    if re.search(r"\b(final year|pre[- ]final|2026|2027|student)\b", text[:3000], re.IGNORECASE):
        if snapshot.graduation_year and snapshot.graduation_year >= 2026:
            score = min(1.0, score + 0.15)
            note += " Posting appears open to students."
    return round(min(1.0, score), 4), note


def _role_score(snapshot: CandidateSnapshot, title: str) -> tuple[float, str]:
    if not snapshot.preferred_roles:
        base = 0.55
    else:
        title_tokens = set(re.findall(r"[a-z]+", (title or "").lower())) - {"and", "or", "the", "of", "a"}
        best = 0.0
        for role in snapshot.preferred_roles:
            role_tokens = set(re.findall(r"[a-z]+", role.lower())) - {"and", "or", "the", "of", "a"}
            if not role_tokens:
                continue
            overlap = len(title_tokens & role_tokens) / len(role_tokens)
            best = max(best, overlap)
        base = min(1.0, 0.25 + 0.75 * best)
    lowered = (title or "").lower()
    if re.search(r"\bintern|trainee\b", lowered):
        if any("intern" in e for e in snapshot.employment_types) or snapshot.seniority in {"student", "intern"}:
            base = min(1.0, base + 0.2)
        else:
            base *= 0.6
    if re.search(r"\b(principal|staff|director|head of|vp)\b", lowered) and snapshot.years_experience < 4:
        base *= 0.35
    return round(min(1.0, base), 4), "Title compared with preferred roles and seniority."


def _employment_ok(snapshot: CandidateSnapshot, job: Job) -> bool:
    if not snapshot.employment_types:
        return True
    jt = (job.employment_type or "").lower()
    prefs = " ".join(snapshot.employment_types).lower()
    if "intern" in prefs and "intern" in jt:
        return True
    if "full" in prefs and ("full" in jt or not jt):
        return True
    if "part" in prefs and "part" in jt:
        return True
    if "remote" in prefs and job.is_remote:
        return True
    return False


def score_job(snapshot: CandidateSnapshot, job: Job, weights: dict[str, float] | None = None) -> dict[str, Any]:
    w = weights or DEFAULT_JOB_WEIGHTS
    text = f"{job.job_title} {job.job_description[:6000]}"
    relevance = analyze_job(
        job,
        graduation_year=snapshot.graduation_year,
        years_experience=snapshot.years_experience,
        preferred_locations=snapshot.preferred_locations,
    )
    skills_score, matched, missing = _skill_match(
        snapshot, job.required_skills or [], job.preferred_skills or [], text
    )
    target_skills = list(job.required_skills or []) or extract_skills(text)[:15]
    projects_score, project_refs = _project_relevance(snapshot, text, target_skills)
    experience_score, experience_note = _experience_score(snapshot, job.experience_required or "", text)
    role_score, role_note = _role_score(snapshot, job.job_title)
    semantic = cosine(snapshot.embedding, job.embedding) if job.embedding else keyword_overlap_score(snapshot.summary_text, text, 40)
    loc = location_match(snapshot.preferred_locations, job.location, job.is_remote)

    subscores = {
        "skills": round(float(skills_score), 4),
        "projects": round(float(projects_score), 4),
        "experience": round(float(experience_score), 4),
        "role": round(float(role_score), 4),
        "semantic": round(float(semantic), 4),
        "location": round(float(loc), 4),
    }
    total = sum(w.get(k, 0) * v for k, v in subscores.items())
    raw_score = round(float(max(0.0, min(1.0, total)) * 100), 1)
    location_eligible = _job_location_eligible(snapshot.preferred_locations, job)
    direct_project = any(
        ref.get("shared_technologies") or ref.get("shared_families") for ref in project_refs
    )
    if relevance["recommendation_status"] == "recommended":
        if not matched and not direct_project:
            relevance["recommendation_status"] = "caution"
            relevance["recommendation_reasons"].append(
                "Caution: no direct skill or verified-project evidence for this role."
            )
        if not _role_family_supported(snapshot, relevance["role_family"], matched, project_refs):
            relevance["recommendation_status"] = "caution"
            relevance["recommendation_reasons"].append(
                f"Caution: no direct {relevance['role_family']} skill or project evidence for this role."
            )
        if not location_eligible:
            relevance["recommendation_reasons"].append(
                "Location warning: not in the candidate's preferred locations; relocation/remote discussion required."
            )
    score = apply_relevance_penalty(raw_score, relevance)
    quality_tier = job_quality_tier(score, relevance["recommendation_status"])

    evidence = [
        f"{len(matched)} of {len(matched) + len(missing)} detected requirements matched",
        experience_note,
        role_note,
        f"Location compatibility {loc:.0%} for '{job.location or 'unspecified'}'",
    ]
    if job.last_verified_at:
        evidence.append(f"Vacancy verified at source on {job.last_verified_at:%d %b %Y}")
    evidence.extend(relevance["recommendation_reasons"][:6])

    confidence = 0.55
    if job.required_skills:
        confidence += 0.15
    if snapshot.projects:
        confidence += 0.15
    if job.job_description and len(job.job_description) > 400:
        confidence += 0.1
    if job.status != "verified_active":
        confidence -= 0.1
    if relevance["recommendation_status"] == "rejected":
        confidence -= 0.2

    explanation = _explain_job(
        job, subscores, matched, missing, project_refs, experience_note, loc, relevance
    )

    return {
        "score": score,
        "raw_score": raw_score,
        "subscores": subscores,
        "weights": w,
        "matched_skills": matched,
        "missing_skills": missing[:12],
        "relevant_projects": project_refs,
        "supporting_evidence": evidence,
        "explanation": explanation,
        "confidence": round(max(0.1, min(1.0, confidence)), 2),
        "has_vacancy": job.status == "verified_active",
        "eligibility_notes": experience_note,
        "employment_ok": _employment_ok(snapshot, job),
        "recommendation_status": relevance["recommendation_status"],
        "quality_tier": quality_tier,
        "rejection_reasons": relevance["rejection_reasons"],
        "recommendation_reasons": relevance["recommendation_reasons"],
        "seniority_level": relevance["seniority_level"],
        "role_family": relevance["role_family"],
        "required_experience_years": relevance["required_experience_years"],
        "is_technical": relevance["is_technical"],
        "is_fresher_friendly": relevance["is_fresher_friendly"],
        "graduation_eligible": relevance["graduation_eligible"],
        "location_eligible": location_eligible,
        "employment_category": relevance["employment_category"],
    }


def _explain_job(
    job: Job,
    subs: dict[str, float],
    matched: list[str],
    missing: list[str],
    projects: list[dict],
    exp_note: str,
    loc: float,
    relevance: dict[str, Any],
) -> str:
    lines = [f"Match breakdown for **{job.job_title}** at **{job.company_name}**:"]
    top = sorted(subs.items(), key=lambda kv: kv[1], reverse=True)[:3]
    lines.append("Strongest signals: " + ", ".join(f"{LABELS.get(k, k)} ({v:.0%})" for k, v in top) + ".")
    if matched:
        lines.append("Matching skills: " + ", ".join(matched[:8]) + ".")
    if missing:
        lines.append("Gaps to address: " + ", ".join(missing[:6]) + ".")
    if projects:
        p = projects[0]
        lines.append(f"Most relevant project: **{p['name']}** — {p['why']}")
    lines.append(exp_note)
    lines.append(
        f"Seniority: {relevance['seniority_level']} · role family: {relevance['role_family']} · "
        f"experience: {relevance['required_experience_years'] if relevance['required_experience_years'] is not None else 'not stated'} · "
        f"fresher-friendly: {'yes' if relevance['is_fresher_friendly'] else 'not established'}."
    )
    if job.status == "verified_active":
        lines.append("A live vacancy was verified at the source when this match was calculated.")
    else:
        lines.append("No verified live vacancy — this is an inference based on a public announcement.")
    if relevance["recommendation_status"] == "rejected":
        lines.append("Rejected: " + "; ".join(relevance["rejection_reasons"]))
    elif relevance["recommendation_status"] == "caution":
        lines.append("Caution: " + "; ".join(relevance["recommendation_reasons"][:4]))
    else:
        lines.append("Recommended: " + "; ".join(relevance["recommendation_reasons"][:4]))
    lines.append(f"Location fit {loc:.0%}.")
    return "\n\n".join(lines)


def _fit_quality(
    score: float,
    company: StartupCompany,
    techs: list[str],
    matched: list[str],
    projects: list[dict],
    contributions: list[str],
) -> tuple[str, list[str], list[str]]:
    product_text = (company.product or company.description or "").strip()
    has_product = len(product_text) >= 40
    has_tech = bool(company.technologies or techs)
    has_skill = bool(matched)
    has_project = any(p.get("shared_families") or p.get("shared_technologies") for p in projects)
    has_contribution = bool(contributions) and not contributions[0].startswith("No project evidence")

    reasons: list[str] = []
    gaps: list[str] = []
    if has_product:
        reasons.append("The company's actual product/description is recorded.")
    else:
        gaps.append("No substantive product/description evidence was captured.")
    if has_tech:
        reasons.append("Technical stack/activity evidence is present.")
    else:
        gaps.append("No technical stack or engineering activity evidence.")
    if has_skill:
        reasons.append("Candidate skills overlap with the company's stack.")
    else:
        gaps.append("No direct candidate skill overlap.")
    if has_project:
        reasons.append("A verified GitHub project shares a stack family with the company.")
    else:
        gaps.append("No verified project with a direct stack overlap.")
    if has_contribution:
        reasons.append("A concrete contribution area was derived from the project evidence.")
    else:
        gaps.append("No concrete contribution area could be supported.")

    if not has_product or score < 20 or (not has_skill and not has_project):
        tier = "not_relevant"
    elif score >= 65 and has_skill and has_project:
        tier = "excellent"
    elif score >= 50 and (has_skill or has_project) and (has_tech or has_product):
        tier = "strong"
    elif score >= 35 and (has_skill or has_project or has_tech):
        tier = "moderate"
    else:
        tier = "weak"

    if tier == "not_relevant":
        reasons.append("Not recommended: evidence is insufficient or irrelevant.")
    return tier, reasons, gaps


def score_startup(
    snapshot: CandidateSnapshot,
    company: StartupCompany,
    active_jobs: list[Job],
    weights: dict[str, float] | None = None,
) -> dict[str, Any]:
    w = weights or DEFAULT_FIT_WEIGHTS
    techs = [str(t) for t in (company.technologies or [])]
    description = " ".join(
        filter(None, [company.name, company.description, company.product, company.target_market, " ".join(techs)])
    )
    if not techs:
        techs = extract_skills(description)[:15]

    skills_score, matched, missing = _skill_match(snapshot, techs, [], description)
    projects_score, project_refs = _project_relevance(snapshot, description, techs)
    product_score = max(
        keyword_overlap_score(snapshot.summary_text, description, 35),
        jaccard(snapshot.skills, {t.lower() for t in techs}) if techs else 0.0,
    )
    product_score = min(1.0, product_score * 1.6)

    contribution = _contribution_score(snapshot, project_refs, techs, company)
    experience_score = _startup_experience_score(snapshot, company)
    loc = location_match(snapshot.preferred_locations, company.location, True)

    subscores = {
        "skills": round(float(skills_score), 4),
        "projects": round(float(projects_score), 4),
        "product": round(float(product_score), 4),
        "contribution": round(float(contribution), 4),
        "experience": round(float(experience_score), 4),
        "location": round(float(loc), 4),
    }
    total = sum(w.get(k, 0) * v for k, v in subscores.items())
    score = round(float(max(0.0, min(1.0, total)) * 100), 1)

    potential_role = _infer_role(snapshot, company, techs)
    contributions = _contribution_bullets(snapshot, company, techs, project_refs)
    evidence: list[str] = []
    if techs:
        evidence.append("Company stack evidenced by: " + ", ".join(techs[:6]))
    if company.source_urls:
        evidence.append(f"Researched from {len(company.source_urls)} public source(s)")
    if active_jobs:
        evidence.append(f"{len(active_jobs)} verified active opening(s) at this company")
    else:
        evidence.append("No verified vacancy published — outreach would be speculative")

    confidence = 0.45
    if techs:
        confidence += 0.15
    if company.description:
        confidence += 0.1
    if snapshot.projects:
        confidence += 0.15
    if company.verification_status.startswith("verified"):
        confidence += 0.1

    explanation = _explain_fit(company, subscores, matched, project_refs, contributions, active_jobs)
    quality_tier, quality_reasons, evidence_gaps = _fit_quality(
        score, company, techs, matched, project_refs, contributions
    )

    return {
        "score": score,
        "subscores": subscores,
        "weights": w,
        "relevant_skills": matched[:10],
        "skill_gaps": missing[:8],
        "relevant_projects": project_refs,
        "potential_contributions": contributions,
        "supporting_evidence": evidence,
        "explanation": explanation,
        "potential_role": potential_role,
        "confidence": round(max(0.1, min(1.0, confidence)), 2),
        "has_active_job": bool(active_jobs),
        "active_job_count": len(active_jobs),
        "opportunity_type": "job_match" if active_jobs else "potential_fit",
        "quality_tier": quality_tier,
        "quality_reasons": quality_reasons,
        "evidence_gaps": evidence_gaps,
    }


def _startup_experience_score(snapshot: CandidateSnapshot, company: StartupCompany) -> float:
    stage = (company.company_stage or "").lower()
    if snapshot.years_experience < 1:
        if "yc" in stage or "seed" in stage or "pre" in stage or not stage:
            return 0.85
        return 0.6
    if snapshot.years_experience < 3:
        return 0.8
    return 0.7


def _contribution_score(snapshot: CandidateSnapshot, projects: list[dict], techs: list[str], company: StartupCompany) -> float:
    if not snapshot.projects:
        return 0.15
    company_families = skill_families(techs + [company.description or "", company.product or ""])
    overlap = 0
    family_overlap = 0
    for p in snapshot.projects:
        if {t.lower() for t in p.technologies} & {t.lower() for t in techs}:
            overlap += 1
        if skill_families(p.technologies) & company_families:
            family_overlap += 1
    base = overlap / max(1, len(snapshot.projects))
    family_base = family_overlap / max(1, len(snapshot.projects))
    product_bonus = 0.15 if "ai" in company_families and any(
        "ai" in skill_families(p.technologies) for p in snapshot.projects
    ) else 0.0
    return round(min(1.0, 0.35 * base + 0.45 * family_base + 0.2 * (1 if projects else 0) + product_bonus), 4)


def _infer_role(snapshot: CandidateSnapshot, company: StartupCompany, techs: list[str]) -> str:
    joined = " ".join(techs).lower()
    if any(k in joined for k in ("llm", "openai", "rag", "ai agents", "machine learning")):
        return "AI/LLM Engineering Intern"
    if any(k in joined for k in ("react", "next.js", "typescript")) and any(
        k in joined for k in ("node.js", "fastapi", "spring boot", "postgresql")
    ):
        return "Full Stack Engineering Intern"
    if any(k in joined for k in ("react", "vue", "frontend")):
        return "Frontend Engineering Intern"
    if any(k in joined for k in ("spring boot", "node.js", "fastapi", "django", "go", "java")):
        return "Backend Engineering Intern"
    if any(k in joined for k in ("pandas", "sql", "data")):
        return "Data Engineering Intern"
    if snapshot.preferred_roles:
        return snapshot.preferred_roles[0]
    return "Software Engineering Intern"


FAMILY_CONTRIBUTION = {
    "frontend": "frontend UI work (React/Next.js/Tailwind) and the API contracts behind it",
    "java_backend": "Spring Boot/Java service work, APIs and integrations",
    "python_backend": "Python/FastAPI API endpoints, data plumbing and background jobs",
    "node_backend": "Node.js/Express API work and integrations",
    "data": "SQL/PostgreSQL data modelling, queries and reporting",
    "ai": "LLM/agent integration, prompt handling and AI-assisted workflows",
    "infra": "Docker/CI deployment and operational tooling",
    "mobile": "mobile client work and API integration",
    "qa": "automated tests and quality tooling",
}


def _contribution_bullets(snapshot: CandidateSnapshot, company: StartupCompany, techs: list[str], projects: list[dict]) -> list[str]:
    bullets: list[str] = []
    company_families = skill_families(techs + [company.description or "", company.product or ""])
    for p in projects[:3]:
        shared_families = p.get("shared_families") or sorted(
            skill_families(p.get("technologies") or []) & company_families
        )
        shared = p.get("shared_technologies") or []
        if shared:
            bullets.append(
                f"{p['name']} uses {', '.join(shared[:3])} — the same stack area as {company.name}'s product."
            )
        elif shared_families:
            areas = ", ".join(FAMILY_CONTRIBUTION.get(f, f) for f in shared_families[:2])
            bullets.append(
                f"{p['name']} gives direct evidence for {areas} at {company.name}."
            )
    if "ai" in company_families and snapshot.projects:
        ai_projects = [p for p in snapshot.projects if "ai" in skill_families(p.technologies)]
        if ai_projects:
            bullets.append(f"AI project experience ({ai_projects[0].name}) could support AI-facing product work.")
    if not bullets and snapshot.projects:
        bullets.append(
            f"{snapshot.projects[0].name} demonstrates end-to-end delivery that could transfer to a small team."
        )
    if not bullets:
        bullets.append("No project evidence available yet — connect GitHub to strengthen this assessment.")
    return list(dict.fromkeys(bullets))[:4]


def _explain_fit(
    company: StartupCompany,
    subs: dict[str, float],
    matched: list[str],
    projects: list[dict],
    contributions: list[str],
    active_jobs: list[Job],
) -> str:
    top = sorted(subs.items(), key=lambda kv: kv[1], reverse=True)[:3]
    lines = [f"Why {company.name} fits:"]
    lines.append("Strongest signals: " + ", ".join(f"{LABELS.get(k, k)} ({v:.0%})" for k, v in top) + ".")
    if company.product or company.description:
        lines.append(f"Product: {truncate(company.product or company.description, 240)}")
    if matched:
        lines.append("Relevant candidate skills: " + ", ".join(matched[:8]) + ".")
    if projects:
        p = projects[0]
        lines.append(f"Evidence project: **{p['name']}** — {p['why']}")
    for c in contributions[:2]:
        lines.append(f"Possible contribution: {c}")
    if active_jobs:
        lines.append(f"A verified opening exists: {active_jobs[0].job_title}.")
    else:
        lines.append(
            "No advertised vacancy was found. This is a potential-fit assessment only — the company is not described as hiring."
        )
    return "\n\n".join(lines)


# --------------------------------------------------------------------------- #
# Persistence
# --------------------------------------------------------------------------- #
def _user_weights(user: User) -> tuple[dict[str, float], dict[str, float]]:
    st = user.settings
    job_w = _weights(DEFAULT_JOB_WEIGHTS, st.weights_job if st else None)
    fit_w = _weights(DEFAULT_FIT_WEIGHTS, st.weights_fit if st else None)
    return job_w, fit_w


def recalculate_for_user(db: Session, user: User, company_limit: int = 250, use_llm: bool = False) -> dict[str, Any]:
    profile = user.profile
    if profile is None or not profile.skills:
        return {"ok": False, "reason": "profile incomplete", "startup_matches": 0, "job_matches": 0}

    snapshot = build_snapshot(profile)
    job_w, fit_w = _user_weights(user)
    min_score = (user.settings.min_match_score if user.settings else 50) or 0

    dismissed = {
        d.startup_id for d in db.execute(select(DismissedMatch).where(DismissedMatch.user_id == user.id)).scalars()
    }

    companies = list(
        db.execute(
            select(StartupCompany)
            .where(StartupCompany.is_active.is_(True))
            .order_by(StartupCompany.last_researched_at.desc().nullslast(), StartupCompany.created_at.desc())
            .limit(company_limit)
        ).scalars()
    )

    existing_startup_matches = {
        m.startup_id: m
        for m in db.execute(
            select(CandidateStartupMatch).where(CandidateStartupMatch.user_id == user.id)
        ).scalars()
    }
    existing_job_matches = {
        m.job_id: m
        for m in db.execute(select(CandidateJobMatch).where(CandidateJobMatch.user_id == user.id)).scalars()
    }

    now = datetime.now(timezone.utc)
    stats: dict[str, Any] = {
        "ok": True,
        "companies_considered": len(companies),
        "startup_matches": 0,
        "job_matches": 0,
        "recommended_jobs": 0,
        "caution_jobs": 0,
        "rejected_jobs": 0,
        "new_strong": 0,
        "notified": 0,
        "llm_used": 0,
        "startup_tiers": {},
        "job_tiers": {},
    }
    notify_queue: list[dict[str, Any]] = []

    for company in companies:
        if company.id in dismissed:
            continue
        active_jobs = [
            j for j in company.jobs if j.is_active and j.status in {"verified_active", "hiring_announcement"}
        ]
        fit = score_startup(snapshot, company, active_jobs, fit_w)

        match = existing_startup_matches.get(company.id)
        is_new = match is None
        if match is None:
            match = CandidateStartupMatch(user_id=user.id, startup_id=company.id)
            db.add(match)

        previous_score = match.score or 0.0
        match.score = fit["score"]
        match.subscores = fit["subscores"]
        match.opportunity_type = fit["opportunity_type"]
        match.potential_role = fit["potential_role"]
        match.relevant_skills = fit["relevant_skills"]
        match.relevant_projects = fit["relevant_projects"]
        match.potential_contributions = fit["potential_contributions"]
        match.supporting_evidence = fit["supporting_evidence"]
        match.explanation = fit["explanation"]
        match.skill_gaps = fit["skill_gaps"]
        match.has_active_job = fit["has_active_job"]
        match.active_job_count = fit["active_job_count"]
        match.confidence = fit["confidence"]
        match.quality_tier = fit["quality_tier"]
        match.quality_reasons = fit["quality_reasons"]
        match.evidence_gaps = fit["evidence_gaps"]
        match.weights_version = WEIGHTS_VERSION
        match.calculated_at = now
        match.ai_mode = "heuristic"
        if match.status in (None, ""):
            match.status = "new"
        match.is_new = is_new or fit["score"] >= previous_score + 5
        db.flush()
        stats["startup_matches"] += 1
        stats["startup_tiers"][fit["quality_tier"]] = stats["startup_tiers"].get(fit["quality_tier"], 0) + 1
        if match.is_new and match.score >= max(min_score, 65) and fit["quality_tier"] in {"excellent", "strong"}:
            stats["new_strong"] += 1
            notify_queue.append(
                {
                    "type": "high_match",
                    "title": f"Strong fit: {company.name} ({match.score:.0f}%)",
                    "body": fit["explanation"][:400],
                    "link": f"/startups/{company.id}",
                    "meta": {"startup_id": company.id, "score": match.score, "quality": fit["quality_tier"]},
                }
            )

        for job in active_jobs:
            jm = score_job(snapshot, job, job_w)
            match_row = existing_job_matches.get(job.id)
            if match_row is None:
                match_row = CandidateJobMatch(user_id=user.id, job_id=job.id)
                db.add(match_row)
            prev = match_row.score or 0.0
            match_row.startup_id = company.id
            match_row.score = jm["score"]
            match_row.subscores = jm["subscores"]
            match_row.matched_skills = jm["matched_skills"]
            match_row.missing_skills = jm["missing_skills"]
            match_row.relevant_projects = jm["relevant_projects"]
            match_row.explanation = jm["explanation"]
            match_row.eligibility_notes = jm["eligibility_notes"]
            match_row.has_vacancy = jm["has_vacancy"]
            match_row.confidence = jm["confidence"]
            match_row.recommendation_status = jm["recommendation_status"]
            match_row.quality_tier = jm["quality_tier"]
            match_row.rejection_reasons = jm["rejection_reasons"]
            match_row.recommendation_reasons = jm["recommendation_reasons"]
            match_row.seniority_level = jm["seniority_level"]
            match_row.role_family = jm["role_family"]
            match_row.required_experience_years = jm["required_experience_years"]
            match_row.is_technical = jm["is_technical"]
            match_row.is_fresher_friendly = jm["is_fresher_friendly"]
            match_row.graduation_eligible = jm["graduation_eligible"]
            match_row.location_eligible = jm["location_eligible"]
            match_row.employment_category = jm["employment_category"]
            match_row.calculated_at = now
            match_row.ai_mode = "heuristic"
            if match_row.status in (None, ""):
                match_row.status = "new"
            db.flush()
            stats["job_matches"] += 1
            stats["job_tiers"][jm["quality_tier"]] = stats["job_tiers"].get(jm["quality_tier"], 0) + 1
            if jm["recommendation_status"] == "recommended":
                stats["recommended_jobs"] += 1
            elif jm["recommendation_status"] == "caution":
                stats["caution_jobs"] += 1
            else:
                stats["rejected_jobs"] += 1
            if (
                jm["recommendation_status"] == "recommended"
                and jm["score"] >= max(min_score, 60)
                and (prev == 0 or jm["score"] >= prev + 5)
            ):
                notify_queue.append(
                    {
                        "type": "new_job",
                        "title": f"Fresher-friendly match: {job.job_title} at {company.name}",
                        "body": f"{jm['score']:.0f}% fit · {job.location or 'location unspecified'}",
                        "link": f"/jobs?highlight={job.id}",
                        "meta": {"job_id": job.id, "score": jm["score"], "quality": jm["quality_tier"]},
                    }
                )

    if use_llm:
        stats["llm_used"] = _enrich_top_matches_with_llm(db, user, snapshot, job_w, fit_w)

    db.flush()
    from app.services.notifications import push_notifications

    stats["notified"] = push_notifications(db, user, notify_queue)
    return stats


def _enrich_top_matches_with_llm(
    db: Session,
    user: User,
    snapshot: CandidateSnapshot,
    job_w: dict[str, float],
    fit_w: dict[str, float],
    limit: int = 5,
) -> int:
    provider = get_provider()
    if not provider.name == "openai":
        return 0
    used = 0
    top = list(
        db.execute(
            select(CandidateStartupMatch)
            .where(CandidateStartupMatch.user_id == user.id)
            .order_by(CandidateStartupMatch.score.desc())
            .limit(limit)
        ).scalars()
    )
    candidate_text = truncate(snapshot.summary_text, 2500)
    for match in top:
        company = match.startup
        if company is None:
            continue
        startup_text = truncate(
            f"{company.name}. {company.description} {company.product} Stack: {', '.join(company.technologies or [])}",
            2000,
        )
        jobs = [j for j in company.jobs if j.is_active]
        job_text = truncate(jobs[0].job_description, 1500) if jobs else None
        result = provider.structured(
            system=MATCH_SYSTEM,
            user=match_prompt(candidate_text, startup_text, job_text, bool(jobs)),
            fallback=lambda: {},
            temperature=0.25,
        )
        if not result.is_llm or not result.data:
            continue
        data = result.data
        if data.get("explanation"):
            match.explanation = truncate(str(data["explanation"]), 3000)
        if isinstance(data.get("potential_contributions"), list) and data["potential_contributions"]:
            match.potential_contributions = [str(c)[:300] for c in data["potential_contributions"]][:6]
        if data.get("potential_role"):
            match.potential_role = str(data["potential_role"])[:300]
        if isinstance(data.get("skill_gaps"), list):
            match.skill_gaps = [str(g)[:120] for g in data["skill_gaps"]][:8]
        match.ai_mode = "llm"
        used += 1
    db.flush()
    return used


def rescore_startup_match(db: Session, user: User, match: CandidateStartupMatch) -> CandidateStartupMatch:
    profile = user.profile
    if profile is None:
        return match
    snapshot = build_snapshot(profile)
    _, fit_w = _user_weights(user)
    active_jobs = [j for j in match.startup.jobs if j.is_active]
    fit = score_startup(snapshot, match.startup, active_jobs, fit_w)
    match.score = fit["score"]
    match.subscores = fit["subscores"]
    match.explanation = fit["explanation"]
    match.quality_tier = fit["quality_tier"]
    match.quality_reasons = fit["quality_reasons"]
    match.evidence_gaps = fit["evidence_gaps"]
    match.calculated_at = datetime.now(timezone.utc)
    db.flush()
    return match
