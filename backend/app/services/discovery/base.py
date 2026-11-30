"""Discovery primitives: normalised records, HTTP helper, and idempotent upserts."""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Job, StartupCompany, StartupSource
from app.services.ai.guard import sanitize_external
from app.services.text import (
    canonical_skill,
    content_hash,
    detect_employment_type,
    domain_from_url,
    extract_skills,
    is_remote,
    normalize_whitespace,
    slugify,
    strip_html,
    truncate,
)

logger = logging.getLogger(__name__)

VERIFICATION_RANK = {
    "verification_required": 0,
    "unverified": 1,
    "verified_source": 2,
    "verified_public_page": 3,
    "verified_live": 4,
}


@dataclass
class DiscoveredCompany:
    name: str
    website: str = ""
    description: str = ""
    industry: str = ""
    location: str = ""
    logo_url: str = ""
    company_stage: str = ""
    technologies: list[str] = field(default_factory=list)
    careers_url: str = ""
    ats_type: str = ""
    ats_token: str = ""
    source: str = "manual"
    source_url: str = ""
    verified: bool = False
    verification_status: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class DiscoveredJob:
    external_id: str
    title: str
    company_name: str
    description: str = ""
    location: str = ""
    employment_type: str = ""
    department: str = ""
    application_url: str = ""
    posted_at: datetime | None = None
    remote: bool = False
    source: str = "manual"
    source_url: str = ""
    status: str = "verified_active"
    verification_method: str = "api_response"
    company_website: str = ""
    company_logo: str = ""
    company_ats_type: str = ""
    company_ats_token: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class SourceResult:
    source: str
    ok: bool
    companies: list[DiscoveredCompany] = field(default_factory=list)
    jobs: list[DiscoveredJob] = field(default_factory=list)
    error: str = ""
    skipped: bool = False
    note: str = ""
    duration_ms: int = 0

    def summary(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "ok": self.ok,
            "skipped": self.skipped,
            "companies": len(self.companies),
            "jobs": len(self.jobs),
            "error": self.error,
            "note": self.note,
            "duration_ms": self.duration_ms,
        }


def http_get_json(
    url: str,
    params: dict | None = None,
    timeout: int | None = None,
    retries: int = 2,
    headers: dict | None = None,
) -> Any:
    """Polite GET with retry/backoff. Never sends credentials to unknown hosts."""
    last_error = ""
    for attempt in range(retries + 1):
        try:
            with httpx.Client(
                timeout=timeout or settings.http_timeout_seconds,
                follow_redirects=True,
                headers={
                    "User-Agent": settings.discovery_user_agent,
                    "Accept": "application/json",
                    **(headers or {}),
                },
            ) as client:
                resp = client.get(url, params=params)
            if resp.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                last_error = "rate limited (429)"
                continue
            if resp.status_code >= 500:
                time.sleep(1.0 * (attempt + 1))
                last_error = f"server error {resp.status_code}"
                continue
            if resp.status_code >= 400:
                raise httpx.HTTPStatusError(f"HTTP {resp.status_code}", request=resp.request, response=resp)
            return resp.json()
        except httpx.HTTPStatusError:
            raise
        except Exception as exc:
            last_error = str(exc)[:200]
            time.sleep(0.6 * (attempt + 1))
    raise RuntimeError(f"GET {url} failed after retries: {last_error}")


class HttpGetError(RuntimeError):
    """A failed page fetch that preserves the HTTP status when one exists."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


def http_get_text(
    url: str,
    timeout: int | None = None,
    headers: dict | None = None,
    with_status: bool = False,
):
    """Return (text, final_url), plus the status code when ``with_status``.

    Callers that only need the page keep the original two-tuple contract.
    Failures raise :class:`HttpGetError`, which carries ``status_code`` so
    callers can record exactly why a page could not be read.
    """
    with httpx.Client(
        timeout=timeout or settings.http_timeout_seconds,
        follow_redirects=True,
        headers={
            "User-Agent": settings.discovery_user_agent,
            "Accept": "text/html,application/xhtml+xml,application/atom+xml,application/rss+xml",
            **(headers or {}),
        },
    ) as client:
        resp = client.get(url)
    if resp.status_code >= 400:
        raise HttpGetError(f"HTTP {resp.status_code} for {url}", resp.status_code)
    ctype = resp.headers.get("content-type", "").lower()
    if not any(token in ctype for token in ("html", "text", "xml", "atom", "rss")):
        raise HttpGetError(f"Unsupported content type {ctype}", resp.status_code)
    # Prefer UTF-8 regardless of what the server declares: pages that omit a
    # charset are frequently UTF-8, and httpx would otherwise fall back to
    # latin-1 and produce mojibake in extracted names. If the bytes are not
    # valid UTF-8, try the server's declared charset, then Windows-1252 (the
    # common real-world encoding for curly quotes), and only then replace.
    raw = resp.content
    body = ""
    for encoding in ("utf-8", resp.charset_encoding, resp.encoding, "cp1252"):
        if not encoding:
            continue
        try:
            body = raw.decode(encoding)
            break
        except (LookupError, UnicodeDecodeError):
            continue
    if not body:
        body = raw.decode("utf-8", errors="replace")
    text = body[:1_500_000]
    if with_status:
        return text, str(resp.url), resp.status_code
    return text, str(resp.url)


def clean_description(html: str, limit: int = 12000) -> str:
    text = strip_html(html or "")
    return truncate(normalize_whitespace(text), limit)


def parse_iso(value: Any) -> datetime | None:
    if not value:
        return None
    if isinstance(value, (int, float)):
        try:
            ts = float(value)
            if ts > 1e12:
                ts /= 1000
            return datetime.fromtimestamp(ts, tz=timezone.utc)
        except (ValueError, OSError):
            return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("Z", "+00:00")
    for fmt in (None, "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%a, %d %b %Y %H:%M:%S %z"):
        try:
            dt = datetime.fromisoformat(text) if fmt is None else datetime.strptime(text, fmt)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def company_key(name: str, website: str = "") -> str:
    domain = domain_from_url(website)
    if domain:
        return domain
    return slugify(name)


def find_existing_startup(db: Session, name: str, website: str = "") -> StartupCompany | None:
    if website:
        domain = domain_from_url(website)
        if domain:
            found = db.execute(
                select(StartupCompany).where(StartupCompany.domain == domain)
            ).scalar_one_or_none()
            if found:
                return found
    slug = slugify(name)
    return db.execute(select(StartupCompany).where(StartupCompany.slug == slug)).scalar_one_or_none()


def upsert_startup(db: Session, data: DiscoveredCompany, research: bool = False) -> tuple[StartupCompany, bool]:
    """Idempotent company upsert. Returns (company, created)."""
    name = sanitize_external(data.name, 300).strip()
    if not name:
        raise ValueError("company name required")
    existing = find_existing_startup(db, name, data.website)
    created = False
    company = existing
    if company is None:
        company = StartupCompany(
            slug=slugify(name),
            name=name,
            source_urls=[],
            technologies=[],
            funding_information=[],
            recent_launches=[],
            growth_signals=[],
            hiring_signals=[],
        )
        db.add(company)
        created = True

    if not company.name or len(name) > len(company.name):
        company.name = name
    if data.website and not company.website:
        company.website = data.website[:600]
        company.domain = domain_from_url(data.website)[:240]
    if data.description and len(data.description) > len(company.description or ""):
        company.description = sanitize_external(data.description, 4000)
    if data.industry and not company.industry:
        company.industry = sanitize_external(data.industry, 160)
    if data.location and not company.location:
        company.location = sanitize_external(data.location, 240)
    if data.logo_url and not company.logo_url:
        company.logo_url = data.logo_url[:800]
    if data.company_stage and not company.company_stage:
        company.company_stage = data.company_stage[:80]
    if data.careers_url and not company.careers_url:
        company.careers_url = data.careers_url[:800]
    if data.ats_type:
        company.ats_type = data.ats_type[:40]
        company.ats_token = data.ats_token[:200]
    if data.technologies:
        merged = list(dict.fromkeys([*(company.technologies or []), *data.technologies]))[:30]
        company.technologies = merged

    sources = list(company.source_urls or [])
    if data.source_url and data.source_url not in sources:
        sources.append(data.source_url)
    company.source_urls = sources[-20:]
    if not company.discovery_source or company.discovery_source == "manual":
        company.discovery_source = data.source[:80]
    proposed_status = data.verification_status or ("verified_live" if data.verified else "")
    if proposed_status and VERIFICATION_RANK.get(proposed_status, 0) > VERIFICATION_RANK.get(
        company.verification_status or "unverified", 0
    ):
        company.verification_status = proposed_status
    elif not company.verification_status:
        company.verification_status = "unverified"
    company.last_seen_at = datetime.now(timezone.utc)
    if created:
        company.content_hash = content_hash(company.name, company.website, company.description)

    # Assign an id before recording the source row.
    db.flush()

    if data.source_url:
        exists = db.execute(
            select(StartupSource).where(
                StartupSource.startup_id == company.id,
                StartupSource.url == data.source_url[:1000],
            )
        ).scalar_one_or_none() if not created else None
        if exists is None and company.id:
            db.add(
                StartupSource(
                    startup_id=company.id,
                    source_type=data.source[:60],
                    url=data.source_url[:1000],
                    title=f"{data.source} listing",
                    retrieved_at=datetime.now(timezone.utc),
                    verified=data.verified,
                    content_hash=content_hash(data.source_url, data.description),
                    raw_excerpt=truncate(data.description, 800),
                )
            )
    db.flush()
    return company, created


def upsert_job(db: Session, data: DiscoveredJob, startup: StartupCompany | None) -> tuple[Job, bool]:
    """Idempotent job upsert keyed on (source, external_id) + content hash."""
    external_id = str(data.external_id or content_hash(data.company_name, data.title, data.location))[:240]
    existing = db.execute(
        select(Job).where(Job.source == data.source[:60], Job.external_id == external_id)
    ).scalar_one_or_none()
    created = False
    now = datetime.now(timezone.utc)
    description = sanitize_external(clean_description(data.description, 15000), 15000)
    skills = extract_skills(f"{data.title} {description}")
    job = existing
    if job is None:
        job = Job(
            external_id=external_id,
            source=data.source[:60],
            required_skills=[],
            preferred_skills=[],
        )
        db.add(job)
        created = True
    job.startup_id = startup.id if startup else job.startup_id
    job.job_title = sanitize_external(data.title, 400)[:400] or "Untitled role"
    job.company_name = sanitize_external(data.company_name or (startup.name if startup else ""), 300)[:300]
    if description and (created or len(description) > len(job.job_description or "")):
        job.job_description = description
    job.department = sanitize_external(data.department, 200)[:200]
    job.required_skills = skills[:30]
    job.experience_required = _extract_experience(description)
    job.employment_type = (data.employment_type or detect_employment_type(description))[:80]
    job.location = sanitize_external(data.location, 300)[:300]
    job.is_remote = bool(data.remote or is_remote(f"{data.location} {description[:600]}"))
    job.graduation_eligibility = _extract_graduation(description)
    job.application_url = (data.application_url or data.source_url)[:1000]
    job.posted_at = data.posted_at or job.posted_at
    job.last_verified_at = now
    job.status = data.status
    job.verification_method = data.verification_method
    job.source_url = data.source_url[:1000]
    job.content_hash = content_hash(job.job_title, job.company_name, job.location, description)
    job.raw_data = data.raw if isinstance(data.raw, dict) else None
    job.is_active = data.status in {"verified_active", "hiring_announcement"}
    job.seen_count = (job.seen_count or 1) + (0 if created else 1)
    db.flush()
    return job, created


_EXP_RE = re.compile(
    r"(\d+)\s*(?:\+|to\s*\d+)?\s*(?:-\s*\d+\s*)?(?:years?|yrs?)(?:\s+of)?(?:\s+experience)?",
    re.IGNORECASE,
)


def _extract_experience(text: str) -> str:
    if not text:
        return ""
    m = _EXP_RE.search(text)
    if m:
        return f"{m.group(1)}+ years"
    if re.search(r"\b(fresher|entry[- ]level|new grad|graduate)\b", text, re.IGNORECASE):
        return "0-1 years (entry level)"
    if re.search(r"\bintern(ship)?\b", text, re.IGNORECASE):
        return "Internship"
    return ""


def _extract_graduation(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"(graduat\w+[^.\n]{0,80}(20\d{2}))", text, re.IGNORECASE)
    if m:
        return m.group(1)[:200]
    if re.search(r"\b(b\.?tech|b\.?e\.?|bachelor|final year|pre[- ]final)\b", text, re.IGNORECASE):
        return "Open to students / recent graduates"
    return ""


def infer_industry(text: str) -> str:
    lowered = (text or "").lower()
    mapping = [
        ("artificial intelligence", ["ai", "machine learning", "llm", "agent"]),
        ("fintech", ["fintech", "payments", "banking", "finance"]),
        ("healthtech", ["health", "medical", "clinical", "patient"]),
        ("developer tools", ["developer", "devtool", "sdk", "api platform", "observability"]),
        ("e-commerce", ["ecommerce", "e-commerce", "retail", "shop"]),
        ("edtech", ["education", "learning", "student", "course"]),
        ("logistics", ["logistics", "supply chain", "shipping", "freight"]),
        ("cybersecurity", ["security", "cyber", "threat"]),
        ("hr tech", ["hiring", "recruit", "talent", "payroll"]),
        ("data infrastructure", ["data warehouse", "analytics", "etl", "pipeline"]),
        ("productivity", ["productivity", "workspace", "collaboration", "notes"]),
        ("climate", ["climate", "carbon", "energy", "sustainability"]),
    ]
    for industry, keywords in mapping:
        if any(k in lowered for k in keywords):
            return industry
    return "technology"


def guess_ats(website: str) -> tuple[str, str]:
    domain = domain_from_url(website)
    if not domain:
        return "", ""
    if "greenhouse.io" in domain:
        return "greenhouse", domain.split(".")[0]
    if "lever.co" in domain:
        return "lever", domain.split(".")[0]
    if "ashbyhq.com" in domain:
        return "ashby", domain.split(".")[0]
    return "", ""


def tech_stack_from_text(text: str) -> list[str]:
    return [canonical_skill(s) for s in extract_skills(text)][:20]
