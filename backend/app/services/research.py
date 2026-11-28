"""Startup research: website enrichment, technology extraction, ATS discovery."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import StartupCompany, StartupSource, StartupTechnology
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import STARTUP_SCHEMA, STARTUP_SYSTEM, startup_prompt
from app.services.ai.provider import embed_text, get_provider
from app.services.discovery.base import tech_stack_from_text, upsert_job, upsert_startup
from app.services.discovery.sources import (
    fetch_ashby,
    fetch_greenhouse,
    fetch_lever,
    research_website,
)
from app.services.text import content_hash, domain_from_url, slugify

logger = logging.getLogger(__name__)

ATS_PATTERNS = [
    ("greenhouse", re.compile(r"(?:boards|job-boards)\.greenhouse\.io/(?:embed/job_board\?for=)?([a-z0-9\-_]+)", re.I)),
    ("greenhouse", re.compile(r"greenhouse\.io/embed/job_board\?for=([a-z0-9\-_]+)", re.I)),
    ("lever", re.compile(r"jobs\.lever\.co/([a-z0-9\-_]+)", re.I)),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([a-z0-9\-_]+)", re.I)),
    ("workable", re.compile(r"apply\.workable\.com/([a-z0-9\-_]+)", re.I)),
]


def detect_ats(text: str) -> tuple[str, str]:
    for ats, pattern in ATS_PATTERNS:
        m = pattern.search(text or "")
        if m:
            return ats, m.group(1)
    return "", ""


def heuristic_startup_research(company: StartupCompany, page_text: str, title: str) -> dict:
    text = page_text or ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if 20 < len(s.strip()) < 400]
    description = ""
    for s in sentences[:6]:
        low = s.lower()
        if any(k in low for k in ("we build", "we help", "our platform", "we make", "is a", "provides", "enables")):
            description = s
            break
    if not description:
        description = sentences[0] if sentences else (company.description or "")

    industries = {
        "artificial intelligence": ["ai", "llm", "machine learning", "agent"],
        "developer tools": ["api", "sdk", "developer", "infrastructure"],
        "fintech": ["payment", "bank", "finance", "invoice"],
        "healthtech": ["health", "patient", "clinical"],
        "productivity": ["workflow", "collaboration", "workspace"],
        "e-commerce": ["commerce", "retail", "shopping", "checkout"],
        "security": ["security", "threat", "compliance"],
    }
    industry = company.industry
    if not industry:
        low = text.lower()
        for name, keys in industries.items():
            if sum(1 for k in keys if k in low) >= 2:
                industry = name
                break

    launches = []
    for m in re.finditer(r"(?:launch|announc|introduc)\w*[^.\n]{0,140}", text, re.I):
        snippet = m.group(0).strip()
        if 20 < len(snippet) < 200:
            launches.append(snippet)
        if len(launches) >= 4:
            break

    return {
        "company_name": company.name,
        "industry": industry or "technology",
        "description": description[:1500],
        "product": (company.product or description)[:1500],
        "target_market": "",
        "technologies": tech_stack_from_text(text),
        "company_stage": company.company_stage,
        "funding_information": [],
        "recent_launches": launches,
        "growth_signals": [],
        "hiring_signals": ["careers page linked from website"] if re.search(r"\b(careers|jobs|join us|we're hiring)\b", text, re.I) else [],
        "careers_url": "",
        "confidence": 0.4,
        "unverified": ["Fields inferred from homepage text without independent verification"],
        "page_title": title,
    }


def research_startup(db: Session, company: StartupCompany, force: bool = False) -> dict:
    """Enrich a company from its own public website. Cached by content hash."""
    now = datetime.now(timezone.utc)
    if not force and company.last_researched_at:
        age = now - company.last_researched_at
        if age < timedelta(hours=settings.startup_cache_hours) and company.verification_status != "unverified":
            return {"cached": True, "company_id": company.id, "age_hours": round(age.total_seconds() / 3600, 1)}

    url = company.website
    if not url and company.source_urls:
        for candidate in company.source_urls:
            if candidate and "ycombinator.com/companies" not in candidate and "news.ycombinator.com" not in candidate:
                url = candidate
                break
    if not url:
        company.last_researched_at = now
        company.verification_notes = "No company website available; research limited to discovery metadata."
        db.flush()
        return {"ok": False, "reason": "no website", "company_id": company.id}

    page = research_website(url)
    if not page.get("ok"):
        company.research_attempts = (company.research_attempts or 0) + 1
        company.last_researched_at = now
        company.verification_notes = f"Website unreachable: {page.get('error', '')[:200]}"
        db.flush()
        return {"ok": False, "reason": page.get("error"), "company_id": company.id}

    text = sanitize_external(page["text"], 10000)
    heuristic = heuristic_startup_research(company, text, page.get("title", ""))
    provider = get_provider()
    result = provider.structured(
        system=STARTUP_SYSTEM,
        user=startup_prompt(company.name, page.get("url", url), text, "company homepage"),
        fallback=lambda: heuristic,
        temperature=0.2,
    )
    data = result.data if result.is_llm and result.data else heuristic

    if data.get("industry"):
        company.industry = str(data["industry"])[:160]
    if data.get("description"):
        company.description = sanitize_external(str(data["description"]), 4000)
    if data.get("product"):
        company.product = sanitize_external(str(data["product"]), 4000)
    if data.get("target_market"):
        company.target_market = str(data["target_market"])[:300]
    if data.get("company_stage"):
        company.company_stage = str(data["company_stage"])[:80]
    if isinstance(data.get("funding_information"), list):
        company.funding_information = [str(f)[:300] for f in data["funding_information"]][:8]
    if isinstance(data.get("recent_launches"), list):
        company.recent_launches = [str(l)[:300] for l in data["recent_launches"]][:8]
    if isinstance(data.get("growth_signals"), list):
        company.growth_signals = [str(g)[:300] for g in data["growth_signals"]][:8]
    if isinstance(data.get("hiring_signals"), list):
        company.hiring_signals = [str(h)[:300] for h in data["hiring_signals"]][:8]
    careers_url = str(data.get("careers_url") or "")
    if careers_url.startswith("http") and not company.careers_url:
        company.careers_url = careers_url[:800]

    techs = [str(t)[:80] for t in (data.get("technologies") or []) if str(t).strip()][:25]
    if techs:
        company.technologies = list(dict.fromkeys([*(company.technologies or []), *techs]))[:30]

    # Detect ATS from the homepage and from the careers page.
    ats_type, ats_token = detect_ats(page.get("text", ""))
    if not ats_type and company.careers_url:
        try:
            careers_page = research_website(company.careers_url)
            if careers_page.get("ok"):
                ats_type, ats_token = detect_ats(careers_page.get("text", ""))
        except Exception:
            pass
    if ats_type and ats_token:
        company.ats_type = ats_type
        company.ats_token = ats_token
        if not company.careers_url:
            company.careers_url = {
                "greenhouse": f"https://boards.greenhouse.io/{ats_token}",
                "lever": f"https://jobs.lever.co/{ats_token}",
                "ashby": f"https://jobs.ashbyhq.com/{ats_token}",
                "workable": f"https://apply.workable.com/{ats_token}",
            }.get(ats_type, "")[:800]

    if not company.website and page.get("url"):
        company.website = page["url"][:600]
        company.domain = domain_from_url(page["url"])[:240]
    if not company.logo_url:
        company.logo_url = f"https://www.google.com/s2/favicons?domain={company.domain}&sz=128" if company.domain else ""

    company.verification_status = "verified_live" if result.is_llm else "verified_public_page"
    company.verification_notes = (
        "Enriched from the company's public homepage."
        + (" Structured extraction by LLM." if result.is_llm else " Structured extraction by deterministic rules.")
    )
    company.last_researched_at = now
    company.research_attempts = (company.research_attempts or 0) + 1
    company.content_hash = content_hash(company.name, company.description, company.product, " ".join(techs))
    company.raw_data = {"research": data, "page_title": page.get("title"), "text_hash": page.get("text_hash")}

    _sync_technology_rows(db, company, techs, page.get("url", url))
    _record_source(db, company, "website", page.get("url", url), page.get("title", ""), text)

    vector, _ = embed_text(
        " ".join([company.name, company.description or "", company.product or "", " ".join(company.technologies or [])])
    )
    company.embedding = vector
    db.flush()
    return {
        "ok": True,
        "company_id": company.id,
        "ai_mode": result.mode,
        "technologies": techs,
        "ats": f"{company.ats_type}:{company.ats_token}" if company.ats_type else "",
        "cached": False,
    }


def _sync_technology_rows(db: Session, company: StartupCompany, techs: list[str], evidence_url: str) -> None:
    if not techs:
        return
    existing = {t.name for t in company.technologies_rel}
    for tech in techs:
        if tech in existing:
            continue
        db.add(
            StartupTechnology(
                startup_id=company.id,
                name=tech[:120],
                category="inferred",
                evidence_url=(evidence_url or "")[:800],
                confidence=0.5,
            )
        )


def _record_source(db: Session, company: StartupCompany, source_type: str, url: str, title: str, text: str) -> None:
    if not url:
        return
    exists = db.execute(
        select(StartupSource).where(StartupSource.startup_id == company.id, StartupSource.url == url[:1000])
    ).scalar_one_or_none()
    if exists:
        exists.retrieved_at = datetime.now(timezone.utc)
        exists.content_hash = content_hash(text)
        exists.verified = True
        return
    db.add(
        StartupSource(
            startup_id=company.id,
            source_type=source_type[:60],
            url=url[:1000],
            title=(title or company.name)[:500],
            retrieved_at=datetime.now(timezone.utc),
            verified=True,
            content_hash=content_hash(text),
            raw_excerpt=sanitize_external(text, 800),
        )
    )


def fetch_company_jobs(db: Session, company: StartupCompany, limit: int = 30) -> dict:
    """Pull verified openings from the company's own ATS board."""
    if not company.ats_type or not company.ats_token:
        return {"ok": False, "reason": "no ATS detected", "created": 0}
    ats, token = company.ats_type, company.ats_token
    if ats == "greenhouse":
        result = fetch_greenhouse(token, limit=limit)
    elif ats == "lever":
        result = fetch_lever(token, limit=limit)
    elif ats == "ashby":
        result = fetch_ashby(token, limit=limit)
    else:
        return {"ok": False, "reason": f"unsupported ATS '{ats}'", "created": 0}

    if not result.ok:
        return {"ok": False, "reason": result.error, "created": 0}

    created = updated = 0
    for job in result.jobs:
        job.company_website = job.company_website or company.website
        _, is_new = upsert_job(db, job, company)
        created += int(is_new)
        updated += int(not is_new)
    if result.jobs:
        company.last_researched_at = datetime.now(timezone.utc)
        if not company.careers_url and result.companies:
            company.careers_url = result.companies[0].careers_url
    db.flush()
    return {"ok": True, "created": created, "updated": updated, "source": result.source}


def find_or_create_company_from_name(db: Session, name: str, website: str = "", source: str = "manual", source_url: str = ""):
    from app.services.discovery.base import DiscoveredCompany

    company, created = upsert_startup(
        db,
        DiscoveredCompany(
            name=name,
            website=website,
            source=source,
            source_url=source_url,
            verified=bool(website),
        ),
    )
    return company, created
