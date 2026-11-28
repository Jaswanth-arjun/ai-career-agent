"""Fresher-aware job relevance rules.

Scores still come from the hybrid model; this module decides whether a role is
actually relevant to a 2027 computer-science undergraduate looking for a
software internship or entry-level role. It never invents experience or
graduation eligibility: every recommendation cites the text it came from.
"""
from __future__ import annotations

import re
from typing import Any

from app.models import Job

SENIOR_RE = re.compile(
    r"\b(senior|sr\.?|staff|principal|distinguished|lead|leader|manager|director|"
    r"head\s+of|vp|vice\s+president|chief|architect|fellow)\b",
    re.IGNORECASE,
)
STRONG_SENIOR_RE = re.compile(
    r"\b(staff|principal|distinguished|director|head\s+of|vp|vice\s+president|chief|architect)\b",
    re.IGNORECASE,
)
ENTRY_RE = re.compile(
    r"\b(intern|internship|trainee|apprentice|graduate|new\s+grad|junior|jr\.?|"
    r"associate|entry[\s-]?level|fresher)\b",
    re.IGNORECASE,
)
INTERN_RE = re.compile(r"\b(intern|internship|trainee|apprentice)\b", re.IGNORECASE)
NON_TECH_RE = re.compile(
    r"\b(sales|account\s+executive|account\s+manager|business\s+development|marketing|"
    r"growth|customer\s+success|customer\s+support|customer\s+experience|support\s+engineer|"
    r"recruit\w*|talent|human\s+resources|people\s+ops|finance|accounting|controller|"
    r"legal|counsel|operations|supply\s+chain|procurement|content\s+writer|copywriter|editor|"
    r"product\s+designer|ux\s+designer|graphic\s+designer|brand\s+designer|"
    r"office\s+assistant|administrative|executive\s+assistant|complaints?|"
    r"risk\s+analyst|compliance|clearing\s+risk|"
    r"project\s+manager|program\s+manager|product\s+manager|"
    r"partnerships|community\s+manager|office\s+manager|"
    r"it\s+support|helpdesk|help\s+desk)\b",
    re.IGNORECASE,
)
SALES_RE = re.compile(r"\b(sales|account\s+executive|business\s+development|partnerships)\b", re.IGNORECASE)
TECH_RE = re.compile(
    r"\b(software|developer|engineer|engineering|backend|back[\s-]?end|frontend|front[\s-]?end|"
    r"full[\s-]?stack|java|python|javascript|typescript|react|spring|api|microservice|"
    r"data\s+engineer|machine\s+learning|artificial\s+intelligence|ai|ml|llm|"
    r"cloud|devops|sre|qa|quality\s+assurance|test\s+automation|mobile|android|ios|"
    r"database|sql|computer\s+science|web\s+development|programmer|sde|swe)\b",
    re.IGNORECASE,
)
EXPERIENCE_RE = re.compile(
    r"(?:at\s+least|minimum|min\.?|over)?\s*(\d{1,2})\s*(?:\+|\s*to\s*|\s*-\s*)?\s*(\d{1,2})?\s*(?:years?|yrs?)",
    re.IGNORECASE,
)
FRESHER_TEXT_RE = re.compile(
    r"\b(fresher|fresh\s+graduate|entry[\s-]?level|new\s+grad|recent\s+graduate|"
    r"final\s+year|pre[\s-]?final|student|internship)\b",
    re.IGNORECASE,
)

ROLE_FAMILIES: list[tuple[str, re.Pattern[str]]] = [
    ("ai_ml", re.compile(r"\b(ai|ml|machine\s+learning|deep\s+learning|llm|nlp|data\s+scientist|research\s+engineer)\b", re.I)),
    ("backend", re.compile(r"\b(backend|back[\s-]?end|java|spring|python|django|flask|fastapi|node|api|microservice)\b", re.I)),
    ("frontend", re.compile(r"\b(frontend|front[\s-]?end|react|vue|angular|ui\s+engineer|web\s+developer)\b", re.I)),
    ("fullstack", re.compile(r"\b(full[\s-]?stack|fullstack)\b", re.I)),
    ("data", re.compile(r"\b(data\s+engineer|analytics|etl|data\s+pipeline|sql)\b", re.I)),
    ("devops", re.compile(r"\b(devops|sre|cloud|infrastructure|platform\s+engineer)\b", re.I)),
    ("qa", re.compile(r"\b(qa|quality\s+assurance|test\s+automation|sdet)\b", re.I)),
    ("mobile", re.compile(r"\b(mobile|android|ios|flutter|react\s+native)\b", re.I)),
]


def _text(job: Job) -> str:
    return f"{job.job_title or ''}\n{job.job_description or ''}"


def parse_required_years(job: Job) -> float | None:
    """Return the minimum stated years, or None when the posting is silent."""
    declared = (job.experience_required or "").strip()
    if re.search(r"\bintern", declared, re.I):
        return 0.0
    for source in (declared, (job.job_description or "")[:8000]):
        match = EXPERIENCE_RE.search(source)
        if match:
            try:
                return float(match.group(1))
            except (TypeError, ValueError):
                continue
    if FRESHER_TEXT_RE.search(f"{job.job_title or ''} {(job.job_description or '')[:3000]}"):
        return 0.0
    return None


def _role_family(job: Job) -> str:
    title = job.job_title or ""
    for family, pattern in ROLE_FAMILIES:
        if pattern.search(title):
            return family
    # Only fall back to the description when the title is inconclusive.
    for family, pattern in ROLE_FAMILIES:
        if pattern.search((job.job_description or "")[:4000]):
            return family
    return "other"


def _seniority(job: Job, required_years: float | None) -> str:
    title = job.job_title or ""
    if INTERN_RE.search(title):
        return "intern"
    if re.search(r"\b(graduate|new\s+grad|junior|jr\.?|associate|entry[\s-]?level|fresher|trainee)\b", title, re.I):
        return "entry"
    if STRONG_SENIOR_RE.search(title):
        return "principal_or_leadership"
    if SENIOR_RE.search(title):
        return "senior"
    if required_years is not None and required_years >= 5:
        return "senior"
    if required_years is not None and required_years >= 2:
        return "mid"
    return "unknown"


def _graduation_eligibility(job: Job, graduation_year: int | None, required_years: float | None) -> bool | None:
    if required_years is not None and required_years >= 3:
        return False
    text = _text(job)
    years = set(re.findall(r"\b(20\d{2})\b", text[:5000]))
    if graduation_year and str(graduation_year) in years:
        return True
    if graduation_year:
        earlier = {y for y in years if y.isdigit() and int(y) < graduation_year}
        if earlier and not years & {str(graduation_year), str(graduation_year - 1)}:
            return False
    if re.search(r"\b(final\s+year|pre[\s-]?final|student)\b", text[:3000], re.I):
        return True
    if re.search(r"\b(2025|2024)\s+(batch|passout|graduates?)\b", text[:3000], re.I):
        return False
    return None


def analyze_job(
    job: Job,
    graduation_year: int | None,
    years_experience: float,
    preferred_locations: list[str],
) -> dict[str, Any]:
    title = job.job_title or ""
    text = _text(job)
    required_years = parse_required_years(job)
    role_family = _role_family(job)
    seniority = _seniority(job, required_years)
    internship = bool(INTERN_RE.search(title)) or "intern" in (job.employment_type or "").lower()
    entry_signal = bool(ENTRY_RE.search(title)) or bool(FRESHER_TEXT_RE.search(text[:3000]))
    technical = bool(TECH_RE.search(title)) or (
        bool(TECH_RE.search(text[:4000])) and role_family != "other"
    )
    clear_software_title = bool(
        re.match(
            r"^(software|backend|back[\s-]?end|frontend|front[\s-]?end|full[\s-]?stack|"
            r"java|python|react|data|ml|ai|cloud|devops|qa|sde|swe)\b",
            title.strip(),
            re.I,
        )
    )
    non_technical = bool(NON_TECH_RE.search(title)) and not clear_software_title
    if non_technical:
        technical = False

    graduation_eligible = _graduation_eligibility(job, graduation_year, required_years)
    fresher_friendly = bool(
        internship
        or entry_signal
        or (required_years is not None and required_years <= 1)
        or graduation_eligible is True
    )
    if seniority in {"senior", "principal_or_leadership"}:
        fresher_friendly = False

    rejection: list[str] = []
    reasons: list[str] = []

    if seniority in {"senior", "principal_or_leadership"} and not INTERN_RE.search(title):
        rejection.append(f"Seniority is {seniority.replace('_', ' ')}; this is not an entry-level role.")
    if non_technical:
        rejection.append("The role is sales/marketing/operations/non-technical, not software development.")
    if required_years is not None and required_years >= 3:
        rejection.append(f"Posting asks for {required_years:g}+ years of experience; candidate has {years_experience:.1f}.")
    if graduation_eligible is False:
        rejection.append("Graduation/eligibility text excludes the 2027 batch.")
    if not technical and not rejection:
        rejection.append("No software-development responsibilities were detected in the posting.")

    if internship:
        reasons.append("Title/employment type is an internship.")
    if entry_signal and not internship:
        reasons.append("Posting contains entry-level/graduate/new-grad language.")
    if required_years is not None and required_years <= 1:
        reasons.append(f"Experience requirement is {required_years:g} year(s) or less.")
    if required_years is None:
        reasons.append("The posting does not state a years-of-experience requirement; treat as unverified.")
    if technical:
        reasons.append(f"Technical role family detected: {role_family.replace('_', ' ')}.")
    if graduation_eligible is True:
        reasons.append("Posting text is compatible with the 2027 graduation year/student status.")
    if job.status == "verified_active":
        reasons.append("A live vacancy was verified at the source.")
    else:
        reasons.append("No verified live vacancy; this is a public announcement only.")

    if rejection:
        status = "rejected"
    elif seniority == "mid" or (required_years is not None and 2 <= required_years < 3):
        status = "caution"
    elif fresher_friendly and technical:
        status = "recommended"
    elif technical and required_years is None:
        status = "caution"
    else:
        status = "caution"

    if status == "recommended":
        reasons.append("Recommendation: fresher-friendly software role.")
    elif status == "caution":
        reasons.append("Caution: relevance is plausible but the posting is not explicitly fresher-friendly.")
    else:
        reasons.append("Rejected for the current fresher profile.")

    return {
        "recommendation_status": status,
        "seniority_level": seniority,
        "role_family": role_family,
        "required_experience_years": required_years,
        "is_technical": technical,
        "is_fresher_friendly": fresher_friendly,
        "graduation_eligible": graduation_eligible,
        "employment_category": "internship" if internship else ("full_time" if "full" in (job.employment_type or "").lower() else "unknown"),
        "rejection_reasons": rejection,
        "recommendation_reasons": reasons,
    }


def apply_relevance_penalty(score: float, analysis: dict[str, Any]) -> float:
    """Heavily penalise rejected roles without touching the underlying score model."""
    if analysis["recommendation_status"] == "rejected":
        return round(min(score, 20.0), 1)
    if analysis["recommendation_status"] == "caution":
        return round(score * 0.8, 1)
    return score


def job_quality_tier(score: float, recommendation_status: str) -> str:
    if recommendation_status == "rejected":
        return "not_relevant"
    if score >= 65:
        return "excellent"
    if score >= 50:
        return "strong"
    if score >= 35:
        return "moderate"
    return "weak"
