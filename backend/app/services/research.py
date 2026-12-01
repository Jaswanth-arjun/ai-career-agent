"""Startup research: website enrichment, technology extraction, ATS discovery."""
from __future__ import annotations

import logging
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Job, StartupCompany, StartupSource, StartupTechnology
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import STARTUP_SCHEMA, STARTUP_SYSTEM, startup_prompt
from app.services.ai.provider import embed_text, get_provider
from app.services.discovery.base import (
    VERIFICATION_RANK,
    DiscoveredCompany,
    tech_stack_from_text,
    upsert_job,
    upsert_startup,
)
from app.services.discovery.sources import (
    fetch_ashby,
    fetch_greenhouse,
    fetch_lever,
    research_website,
)
from app.services.status import record_opening_check, refresh_hiring_status
from app.services.text import content_hash, domain_from_url, slugify

logger = logging.getLogger(__name__)

ATS_PATTERNS = [
    ("greenhouse", re.compile(r"(?:boards|job-boards)\.greenhouse\.io/(?:embed/job_board\?for=)?([a-z0-9\-_]+)", re.I)),
    ("greenhouse", re.compile(r"greenhouse\.io/embed/job_board\?for=([a-z0-9\-_]+)", re.I)),
    ("lever", re.compile(r"jobs\.lever\.co/([a-z0-9\-_]+)", re.I)),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([a-z0-9\-_]+)", re.I)),
    ("workable", re.compile(r"apply\.workable\.com/([a-z0-9\-_]+)", re.I)),
]

ATS_HOSTS = (
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "linkedin.com",
    "github.com",
    "twitter.com",
    "x.com",
    "facebook.com",
    "instagram.com",
    "youtube.com",
    "medium.com",
    "crunchbase.com",
    "wellfound.com",
    "angel.co",
    "glassdoor.com",
    "indeed.com",
    "producthunt.com",
    "techcrunch.com",
    "ycombinator.com",
    "google.com",
    "apple.com",
    "microsoft.com",
    "amazonaws.com",
    "cloudflare.com",
    "gravatar.com",
)

# Sources whose pages list *other* companies (job boards, launch sites, news).
# A page on one of these is never evidence that we reached the company's own
# site, so it must never mark a row as ``website_verified``.
LISTING_HOSTS = (
    "arbeitnow.com",
    "remotive.com",
    "remoteok.com",
    "weworkremotely.com",
    "himalayas.app",
    "jobicy.com",
    "workatastartup.com",
    "news.ycombinator.com",
    "ycombinator.com",
    "producthunt.com",
    "techcrunch.com",
    "crunchbase.com",
    "wellfound.com",
    "indeed.com",
    "glassdoor.com",
    # ATS vendors: their own sites are never the company being researched.
    "greenhouse.io",
    "greenhouse.com",
    "lever.co",
    "ashbyhq.com",
    "workable.com",
    "smartrecruiters.com",
    "recruitee.com",
    "teamtailor.com",
    "bamboohr.com",
    "jobvite.com",
    "icims.com",
    "breezy.hr",
    "applytojob.com",
)


ATS_BOARD_URL = {
    "greenhouse": "https://boards.greenhouse.io/{token}",
    "lever": "https://jobs.lever.co/{token}",
    "ashby": "https://jobs.ashbyhq.com/{token}",
    "workable": "https://apply.workable.com/{token}",
}


def _is_ats_domain(domain: str) -> bool:
    return any(domain == host or domain.endswith("." + host) for host in ATS_HOSTS)


def _is_listing_domain(domain: str) -> bool:
    """True for job boards / launch sites that list companies rather than be one."""
    return any(domain == host or domain.endswith("." + host) for host in LISTING_HOSTS)


ASSET_HOST_PREFIXES = (
    "cdn.", "static.", "assets.", "fonts.", "img.", "images.", "media.", "brand.",
    "logos.", "files.", "downloads.", "go.",
)
ASSET_HOSTS = (
    "googleapis.com",
    "gstatic.com",
    "cloudfront.net",
    "amazonaws.com",
    "ashbyprd.com",
    "typekit.net",
    "fontawesome.com",
    "hubspot.com",
    "hs-scripts.com",
)


def _is_asset_domain(domain: str) -> bool:
    """CDNs, font services and static hosts are never a company's website."""
    if not domain:
        return True
    if domain.startswith(ASSET_HOST_PREFIXES):
        return True
    return any(domain == host or domain.endswith("." + host) for host in ASSET_HOSTS)


def _domain_matches_company(company: StartupCompany, domain: str) -> bool:
    """True when the domain plausibly belongs to this company."""
    flat = (domain or "").replace("-", "").replace(".", "")
    if not flat:
        return False
    tokens = [t for t in _company_name_tokens(company.name) if len(t) > 3]
    ats_token = re.sub(r"[^a-z0-9]+", "", (company.ats_token or "").lower())
    if len(ats_token) > 3:
        tokens.append(ats_token)
    return any(token in flat for token in tokens)


def _company_website_from_links(
    links: list[str], current_domain: str = "", company: StartupCompany | None = None
) -> str:
    """Pick the most-linked external company domain from an ATS/product page."""
    counts: Counter[str] = Counter()
    for link in links or []:
        domain = domain_from_url(link)
        if not domain or _is_ats_domain(domain) or domain == current_domain:
            continue
        if "." not in domain or domain.replace(".", "").isdigit():
            continue
        if _is_listing_domain(domain) or _is_asset_domain(domain):
            continue
        if company is not None and not _domain_matches_company(company, domain):
            continue
        counts[domain] += 1
    if not counts:
        return ""
    domain, _ = counts.most_common(1)[0]
    return f"https://{domain}"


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


def _ats_board_url(company: StartupCompany) -> str:
    template = ATS_BOARD_URL.get(company.ats_type or "")
    if template and company.ats_token:
        return template.format(token=company.ats_token)
    return ""


def _company_name_tokens(name: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", (name or "").lower()) if len(t) > 2]


# Words that name a category rather than the brand, so "Cortea AI" is really
# just "cortea" and its site is cortea.ai rather than corteaai.com. Industry
# words (robotics, analytics) are deliberately absent: dropping them would let
# a guessed "acme.com" pass the content check for "Acme Robotics".
GENERIC_NAME_SUFFIXES = {
    "ai", "io", "co", "app", "dev", "tech", "hq", "labs", "lab", "gmbh",
    "inc", "llc", "ltd", "ag", "ug", "software", "systems", "studio",
    "studios", "group", "digital", "solutions", "ventures", "com", "net", "org",
}
# Suffixes that also decide the TLD the brand is likely to use (cortea.ai).
DOMAIN_SUFFIXES = {"ai", "io", "co", "app", "dev", "tech", "hq"}

TLD_ORDER = (".com", ".ai", ".io", ".co", ".dev", ".app", ".tech", ".de")
MAX_GUESS_CANDIDATES = 10


def _guess_candidates(company: StartupCompany) -> list[tuple[str, bool]]:
    """Ordered domains worth trying, each with whether it needs the full name.

    A domain made by dropping a category word ("Cortea AI" -> cortea.ai) is a
    weaker guess, so its page must show the whole company name; a domain that
    keeps every name word only needs one distinctive token.
    """
    name = (company.name or "").strip().lower()
    urls: list[str] = []
    # Some companies are named after their domain ("Lemon.io", "Raycast.com").
    dotted = re.sub(r"[^a-z0-9.-]+", "", name)
    if re.fullmatch(r"[a-z0-9-]+(\.[a-z]{2,10}){1,2}", dotted or ""):
        urls.append(f"https://{dotted}")

    words = [w for w in re.split(r"[^a-z0-9]+", name) if w]
    bases: list[tuple[str, str, bool]] = []  # (label, first TLD, needs full name)
    if words:
        trimmed = list(words)
        dropped = ""
        while True:
            base = "".join(trimmed)
            if len(base) >= 4:
                preferred = f".{dropped}" if dropped in DOMAIN_SUFFIXES else ""
                # A dropped category suffix ("Cortea AI") means the brand alone
                # is the domain, so that candidate goes first.
                if dropped in DOMAIN_SUFFIXES:
                    bases.insert(0, (base, preferred, True))
                else:
                    bases.append((base, preferred, bool(dropped)))
            if len(trimmed) > 1 and trimmed[-1] in GENERIC_NAME_SUFFIXES:
                dropped = trimmed[-1]
                trimmed = trimmed[:-1]
            else:
                break
    ats = re.sub(r"[^a-z0-9]+", "", (company.ats_token or "").lower())
    if len(ats) >= 4:
        bases.insert(0, (ats, "", False))

    detailed: dict[str, bool] = {url: False for url in urls}
    for base, preferred, needs_name in bases:
        expanded: list[str] = []
        if "." in base:
            expanded.append(f"https://{base}")
        else:
            order = ([preferred] if preferred else []) + [
                tld for tld in TLD_ORDER if tld != preferred
            ]
            expanded.extend(f"https://{base}{tld}" for tld in order)
            if len(words) > 1:
                expanded.append(f"https://{'-'.join(words)}.com")
        for url in expanded:
            # First rule wins: a domain also reachable from the full name keeps
            # the weaker evidence requirement it was added with.
            detailed.setdefault(url, needs_name)
    return list(detailed.items())[:MAX_GUESS_CANDIDATES]


def _guess_candidate_urls(company: StartupCompany) -> list[str]:
    """Just the ordered domains, without each candidate's evidence rule."""
    return [url for url, _ in _guess_candidates(company)]


def _guess_company_website(company: StartupCompany) -> str:
    """Try the obvious domains for a company name or ATS token.

    A guess is accepted only when the fetched page names the company, so a
    wrong guess can never silently become this company's website.
    """
    candidates = _guess_candidates(company)
    if not candidates:
        return ""
    # Short names like "25H" match almost any page, so a guess needs a token
    # distinctive enough (and long enough) to prove the site is this company.
    tokens = [t for t in _company_name_tokens(company.name) if len(t) >= 4]
    if not tokens:
        return ""
    name_phrase = re.sub(r"\s+", " ", (company.name or "").strip().lower())
    for candidate, needs_full_name in candidates:
        page = research_website(candidate)
        if not page.get("ok"):
            continue
        text = re.sub(r"\s+", " ", (page.get("text") or "").lower())
        # Parked domains answer 200 with a near-empty page; those prove nothing.
        if len(text) < 120:
            continue
        if needs_full_name and name_phrase not in text:
            continue
        if any(token_ in text for token_ in tokens):
            company.verification_notes = (
                f"Website resolved from domain guess {candidate} and confirmed by page content."
            )[:2000]
            return candidate
    return ""


def _listing_page_website(company: StartupCompany) -> str:
    """Follow the outbound company link on the job board that listed the company."""
    for candidate in (company.source_urls or [])[:3]:
        domain = domain_from_url(candidate)
        if not candidate or not _is_listing_domain(domain):
            continue
        page = research_website(candidate)
        if not page.get("ok"):
            continue
        inferred = _company_website_from_links(page.get("links", []), domain, company)
        if inferred:
            company.verification_notes = (
                f"Website resolved from the {domain} listing page {candidate}."
            )[:2000]
            return inferred
    return ""


def _brave_company_website(company: StartupCompany) -> str:
    """Resolve an official company website via Brave Search when configured."""
    if not settings.brave_search_api_key or not (company.name or "").strip():
        return ""
    tokens = [t for t in _company_name_tokens(company.name) if len(t) >= 3]
    if not tokens:
        return ""
    try:
        import httpx

        with httpx.Client(timeout=12, headers={"User-Agent": settings.discovery_user_agent}) as client:
            resp = client.get(
                "https://api.search.brave.com/res/v1/web/search",
                headers={
                    "Accept": "application/json",
                    "X-Subscription-Token": settings.brave_search_api_key,
                },
                params={"q": f'"{company.name}" official website', "count": 5},
            )
        if resp.status_code != 200:
            return ""
        results = ((resp.json() or {}).get("web") or {}).get("results") or []
    except Exception:
        return ""

    for item in results:
        raw_url = str(item.get("url") or "").strip()
        domain = domain_from_url(raw_url)
        if (
            not domain
            or _is_ats_domain(domain)
            or _is_listing_domain(domain)
            or _is_asset_domain(domain)
            or not _domain_matches_company(company, domain)
        ):
            continue
        root_url = f"https://{domain}"
        page = research_website(root_url)
        if not page.get("ok"):
            continue
        text = re.sub(r"\s+", " ", (page.get("text") or "").lower())
        if len(text) >= 120 and any(t in text for t in tokens):
            company.verification_notes = (
                f"Website resolved via Brave Search {root_url} and confirmed by page content."
            )[:2000]
            return root_url
    return ""


def resolve_company_website(company: StartupCompany) -> str:
    """Return the company's own site, resolving it when discovery only has a listing URL.

    Sets ``company.website``/``company.domain`` when a real site is found. Never
    invents a domain: a guess must be confirmed by the page naming the company.
    """
    url = (company.website or "").strip()
    current_domain = domain_from_url(url)
    if (
        url
        and not _is_ats_domain(current_domain)
        and not _is_listing_domain(current_domain)
        and not _is_asset_domain(current_domain)
    ):
        return url

    def _adopt(found: str) -> str:
        company.website = found[:600]
        company.domain = domain_from_url(found)[:240]
        return found

    board_url = _ats_board_url(company)
    if board_url:
        board_page = research_website(board_url)
        if board_page.get("ok"):
            inferred = _company_website_from_links(
                board_page.get("links", []), domain_from_url(board_url), company
            )
            if inferred:
                return _adopt(inferred)
            if not url:
                url = board_url

    if not url or _is_listing_domain(current_domain):
        inferred = _listing_page_website(company)
        if inferred:
            return _adopt(inferred)

    if not url:
        for candidate in company.source_urls or []:
            if candidate and not _is_listing_domain(domain_from_url(candidate)):
                url = candidate
                break

    if (
        not url
        or _is_ats_domain(domain_from_url(url))
        or _is_listing_domain(domain_from_url(url))
    ):
        guessed = _guess_company_website(company)
        if guessed:
            return _adopt(guessed)
        searched = _brave_company_website(company)
        if searched:
            return _adopt(searched)
    return url


def research_startup(db: Session, company: StartupCompany, force: bool = False) -> dict:
    """Enrich a company from its own public website. Cached by content hash."""
    now = datetime.now(timezone.utc)
    if not force and company.last_researched_at:
        age = now - company.last_researched_at
        if age < timedelta(hours=settings.startup_cache_hours) and company.verification_status != "unverified":
            return {"cached": True, "company_id": company.id, "age_hours": round(age.total_seconds() / 3600, 1)}

    # ATS board and job-board listing URLs are not company websites; resolve the
    # real site from their outbound links (or a content-confirmed guess) first.
    url = resolve_company_website(company)
    if not url:
        company.last_researched_at = now
        company.verification_notes = "No company website available; research limited to discovery metadata."
        record_opening_check(
            company,
            "company_website",
            "",
            "no_website",
            "No company website available to check for openings",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=True)
        db.flush()
        return {"ok": False, "reason": "no website", "company_id": company.id}

    page = research_website(url)
    if not page.get("ok"):
        company.research_attempts = (company.research_attempts or 0) + 1
        company.last_researched_at = now
        company.verification_notes = f"Website unreachable: {page.get('error', '')[:200]}"
        record_opening_check(
            company,
            "company_website",
            url,
            "error",
            f"Website unreachable: {page.get('error', '')[:200]}",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=True)
        db.flush()
        return {"ok": False, "reason": page.get("error"), "company_id": company.id}

    page_domain = page.get("domain") or domain_from_url(page.get("url", url))
    page_is_ats = _is_ats_domain(page_domain)
    if page_is_ats:
        inferred = _company_website_from_links(page.get("links", []), page_domain, company)
        if inferred:
            inferred_page = research_website(inferred)
            if inferred_page.get("ok"):
                page = inferred_page
                page_domain = page.get("domain") or domain_from_url(inferred_page.get("url", inferred))
                page_is_ats = _is_ats_domain(page_domain)
                url = inferred

    # Only a page on the company's own domain counts as verifying the website.
    # A fetched aggregator/listing page (arbeitnow, remotive, Product Hunt, YC)
    # used to satisfy this and mislabelled rows as verified at the company site.
    company.website_verified = bool(
        page.get("ok")
        and not page_is_ats
        and not _is_listing_domain(page_domain)
        and page_domain
    )
    if _is_listing_domain(page_domain):
        company.verification_notes = (
            f"Researched from a listing page ({page_domain}); company website not confirmed."
        )[:2000]
    # Never adopt an ATS or listing URL as the company's website: doing so made
    # research (and founder discovery) read the vendor's own site.
    page_is_usable_site = bool(
        page.get("url")
        and not page_is_ats
        and not _is_listing_domain(page_domain)
        and not _is_asset_domain(page_domain)
    )
    current_domain = domain_from_url(company.website or "")
    needs_site = bool(
        not company.website
        or _is_ats_domain(current_domain)
        or _is_listing_domain(current_domain)
    )
    if page_is_usable_site and needs_site:
        company.website = page["url"][:600]
        company.domain = page_domain[:240]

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
    careers_fetched = False
    if not ats_type and company.careers_url:
        try:
            careers_page = research_website(company.careers_url)
            if careers_page.get("ok"):
                careers_fetched = True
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
        record_opening_check(
            company,
            f"{ats_type}_board",
            company.careers_url,
            "page_checked",
            f"ATS detected: {ats_type}:{ats_token}",
        )
    elif careers_fetched:
        record_opening_check(
            company,
            "careers_page",
            company.careers_url,
            "unparsed",
            "Careers page fetched, but no supported ATS was detected",
        )
    else:
        record_opening_check(
            company,
            "careers_page",
            company.website or "",
            "no_openings",
            "Homepage checked; no careers page or supported ATS link was found",
        )
    record_opening_check(company, "company_homepage", page.get("url", url), "page_checked", "Homepage fetched")

    if (
        not company.website
        and page.get("url")
        and not page_is_ats
        and not _is_listing_domain(domain_from_url(page["url"]))
        and not _is_asset_domain(domain_from_url(page["url"]))
    ):
        company.website = page["url"][:600]
        company.domain = domain_from_url(page["url"])[:240]
    if not company.logo_url:
        company.logo_url = f"https://www.google.com/s2/favicons?domain={company.domain}&sz=128" if company.domain else ""

    proposed_status = (
        "verified_live"
        if company.website_verified
        else "verified_source"
        if page_is_ats
        else "verified_public_page"
    )
    if VERIFICATION_RANK.get(proposed_status, 0) > VERIFICATION_RANK.get(
        company.verification_status or "unverified", 0
    ):
        company.verification_status = proposed_status
    notes = ["Enriched from the company's public homepage."]
    if company.website_verified:
        notes.append("Company website fetched successfully.")
    elif page_is_ats:
        notes.append("Only an official job board was reachable; company website not independently validated.")
    notes.append("Structured extraction by LLM." if result.is_llm else "Structured extraction by deterministic rules.")
    company.verification_notes = " ".join(notes)[:2000]
    company.last_researched_at = now
    company.research_attempts = (company.research_attempts or 0) + 1
    company.content_hash = content_hash(company.name, company.description, company.product, " ".join(techs))
    company.raw_data = {"research": data, "page_title": page.get("title"), "text_hash": page.get("text_hash")}

    # ATS-backed companies are checked by fetch_company_jobs. Otherwise record
    # that we looked at the homepage/careers link and found no parsable vacancy.
    if company.ats_type and company.ats_token:
        # The ATS board is checked separately by fetch_company_jobs, which records
        # the authoritative active/no_openings outcome.
        refresh_hiring_status(db, company)
    elif company.careers_url:
        record_opening_check(
            company,
            "careers_page",
            company.careers_url,
            "unparsed",
            "Careers page linked from the site but no parsable vacancy data",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=True)
    else:
        record_opening_check(
            company,
            "company_website",
            page.get("url", url),
            "page_checked",
            "Homepage checked; no careers page or public vacancy listed",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=False)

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
        record_opening_check(
            company,
            "ats_board",
            company.careers_url or "",
            "unparsed",
            "No supported applicant tracking system detected",
        )
        db.flush()
        return {"ok": False, "reason": "no ATS detected", "created": 0}
    ats, token = company.ats_type, company.ats_token
    if ats == "greenhouse":
        result = fetch_greenhouse(token, limit=limit)
    elif ats == "lever":
        result = fetch_lever(token, limit=limit)
    elif ats == "ashby":
        result = fetch_ashby(token, limit=limit)
    else:
        record_opening_check(
            company,
            f"{ats}_board",
            _ats_board_url(company),
            "unparsed",
            f"Unsupported ATS '{ats}'",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=True)
        db.flush()
        return {"ok": False, "reason": f"unsupported ATS '{ats}'", "created": 0}

    if not result.ok:
        record_opening_check(
            company,
            f"{ats}_board",
            _ats_board_url(company),
            "error",
            f"Board fetch failed: {result.error[:200]}",
        )
        refresh_hiring_status(db, company, checked=True, unparsed_careers=True)
        db.flush()
        return {"ok": False, "reason": result.error, "created": 0}

    created = updated = 0
    for job in result.jobs:
        job.company_website = job.company_website or company.website
        _, is_new = upsert_job(db, job, company)
        created += int(is_new)
        updated += int(not is_new)

    # Anything previously active on this board but missing from the current
    # response is no longer a verified vacancy.
    returned_ids = {j.external_id for j in result.jobs}
    stale_stmt = select(Job).where(
        Job.startup_id == company.id,
        Job.source == ats,
        Job.is_active.is_(True),
        Job.status == "verified_active",
    )
    if returned_ids:
        stale_stmt = stale_stmt.where(Job.external_id.notin_(returned_ids))
    stale = list(db.execute(stale_stmt).scalars())
    for job in stale:
        job.is_active = False
        job.status = "historical"

    if result.jobs:
        company.last_researched_at = datetime.now(timezone.utc)
        if not company.careers_url and result.companies:
            company.careers_url = result.companies[0].careers_url
    record_opening_check(
        company,
        f"{ats}_board",
        _ats_board_url(company),
        "active_job" if result.jobs else "no_openings",
        f"{len(result.jobs)} active posting(s) returned by the official board"
        if result.jobs
        else "Official board reachable; no active postings returned",
    )
    refresh_hiring_status(db, company, checked=True)
    db.flush()
    return {
        "ok": True,
        "created": created,
        "updated": updated,
        "closed": len(stale),
        "source": result.source,
        "hiring_status": company.hiring_status,
    }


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
