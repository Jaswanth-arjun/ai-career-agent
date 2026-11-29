"""Live discovery adapters.

Every adapter hits a public, documented endpoint. No credentials are required for
Greenhouse / Lever / Ashby public job boards, Hacker News (Algolia), Remotive,
Arbeitnow or the YC directory index. Each adapter reports failures explicitly
instead of returning fabricated data.
"""
from __future__ import annotations

import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.core.config import settings
from app.services.ai.guard import sanitize_external
from app.services.discovery.base import (
    DiscoveredCompany,
    DiscoveredJob,
    SourceResult,
    clean_description,
    http_get_json,
    http_get_text,
    infer_industry,
    parse_iso,
    tech_stack_from_text,
)
from app.services.text import content_hash, domain_from_url, normalize_whitespace, slugify, strip_html

logger = logging.getLogger(__name__)

GREENHOUSE_API = "https://boards-api.greenhouse.io/v1/boards"
LEVER_API = "https://api.lever.co/v0/postings"
ASHBY_API = "https://api.ashbyhq.com/posting-api/job-board"
HN_ALGOLIA = "https://hn.algolia.com/api/v1/search"
REMOTIVE_API = "https://remotive.com/api/remote-jobs"
ARBEITNOW_API = "https://www.arbeitnow.com/api/job-board-api"


# --------------------------------------------------------------------------- #
# Greenhouse
# --------------------------------------------------------------------------- #
def fetch_greenhouse(board: str, limit: int = 40) -> SourceResult:
    started = time.time()
    result = SourceResult(source=f"greenhouse:{board}", ok=False)
    try:
        meta = None
        try:
            meta = http_get_json(f"{GREENHOUSE_API}/{board}")
        except Exception:
            meta = None
        company_name = (meta or {}).get("name") or board.replace("-", " ").title()
        website = ""
        if meta and meta.get("content"):
            text = strip_html(html.unescape(meta["content"]))
            m = re.search(r"https?://[^\s\"'<>]+", text)
            if m:
                website = m.group(0).rstrip(".,)")
        data = http_get_json(f"{GREENHOUSE_API}/{board}/jobs", params={"content": "true"})
        jobs_raw = (data or {}).get("jobs", []) if isinstance(data, dict) else []
        if not jobs_raw:
            result.ok = True
            result.note = "board reachable but no open roles"
            result.duration_ms = int((time.time() - started) * 1000)
            return result

        company = DiscoveredCompany(
            name=company_name,
            website=website,
            description=sanitize_external((meta or {}).get("content") and strip_html(html.unescape(meta["content"])) or "", 1500),
            industry=infer_industry(company_name),
            source="greenhouse",
            source_url=f"https://boards.greenhouse.io/{board}",
            careers_url=f"https://boards.greenhouse.io/{board}",
            ats_type="greenhouse",
            ats_token=board,
            verified=True,
            logo_url=f"https://boards.greenhouse.io/{board}/logo",
        )
        result.companies.append(company)

        for item in jobs_raw[:limit]:
            location = (item.get("location") or {}).get("name", "")
            departments = ", ".join(d.get("name", "") for d in (item.get("departments") or []))
            raw_content = item.get("content") or ""
            description = clean_description(html.unescape(raw_content))
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"gh-{board}-{item.get('id')}",
                    title=str(item.get("title") or ""),
                    company_name=company_name,
                    description=description,
                    location=location,
                    department=departments,
                    employment_type="",
                    application_url=str(item.get("absolute_url") or ""),
                    posted_at=parse_iso(item.get("first_published") or item.get("updated_at")),
                    source="greenhouse",
                    source_url=str(item.get("absolute_url") or ""),
                    status="verified_active",
                    verification_method="ats_api",
                    company_website=website,
                    company_ats_type="greenhouse",
                    company_ats_token=board,
                    raw={"id": item.get("id"), "updated_at": item.get("updated_at"), "board": board},
                )
            )
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Lever
# --------------------------------------------------------------------------- #
def fetch_lever(company_token: str, limit: int = 40) -> SourceResult:
    started = time.time()
    result = SourceResult(source=f"lever:{company_token}", ok=False)
    try:
        data = http_get_json(f"{LEVER_API}/{company_token}", params={"mode": "json"})
        postings = data if isinstance(data, list) else (data or {}).get("postings", [])
        if not postings:
            result.ok = True
            result.note = "board reachable but no open roles"
            result.duration_ms = int((time.time() - started) * 1000)
            return result
        company_name = company_token.replace("-", " ").title()
        for item in postings[:3]:
            cats = item.get("categories") or {}
            if cats.get("team") and company_name.lower() in {"leverdemo"}:
                company_name = str(item.get("text") or company_name)
                break

        result.companies.append(
            DiscoveredCompany(
                name=company_name,
                industry=infer_industry(company_name),
                source="lever",
                source_url=f"https://jobs.lever.co/{company_token}",
                careers_url=f"https://jobs.lever.co/{company_token}",
                ats_type="lever",
                ats_token=company_token,
                verified=True,
            )
        )
        for item in postings[:limit]:
            cats = item.get("categories") or {}
            description = item.get("descriptionPlain") or clean_description(item.get("description") or "")
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"lever-{company_token}-{item.get('id')}",
                    title=str(item.get("text") or ""),
                    company_name=company_name,
                    description=description,
                    location=str(cats.get("location") or ""),
                    department=str(cats.get("team") or cats.get("department") or ""),
                    employment_type=str(cats.get("commitment") or ""),
                    application_url=str(item.get("hostedUrl") or ""),
                    posted_at=parse_iso(item.get("createdAt")),
                    remote=str(item.get("workplaceType") or "").lower() == "remote",
                    source="lever",
                    source_url=str(item.get("hostedUrl") or ""),
                    status="verified_active",
                    verification_method="ats_api",
                    company_ats_type="lever",
                    company_ats_token=company_token,
                    raw={"id": item.get("id"), "workplaceType": item.get("workplaceType")},
                )
            )
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Ashby
# --------------------------------------------------------------------------- #
def fetch_ashby(org: str, limit: int = 40) -> SourceResult:
    started = time.time()
    result = SourceResult(source=f"ashby:{org}", ok=False)
    try:
        data = http_get_json(f"{ASHBY_API}/{org}", params={"includeCompensation": "true"})
        jobs_raw = (data or {}).get("jobs", []) if isinstance(data, dict) else []
        if not jobs_raw:
            result.ok = True
            result.note = "board reachable but no open roles"
            result.duration_ms = int((time.time() - started) * 1000)
            return result
        company_name = org.replace("-", " ").title()
        first = jobs_raw[0]
        if first.get("organizationName"):
            company_name = str(first["organizationName"])
        result.companies.append(
            DiscoveredCompany(
                name=company_name,
                industry=infer_industry(company_name),
                source="ashby",
                source_url=f"https://jobs.ashbyhq.com/{org}",
                careers_url=f"https://jobs.ashbyhq.com/{org}",
                ats_type="ashby",
                ats_token=org,
                verified=True,
            )
        )
        for item in jobs_raw[:limit]:
            description = item.get("descriptionPlain") or clean_description(item.get("descriptionHtml") or "")
            address = ((item.get("address") or {}).get("postalAddress") or {})
            location = item.get("location") or ", ".join(
                filter(None, [address.get("addressLocality"), address.get("addressCountry")])
            )
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"ashby-{org}-{item.get('id')}",
                    title=str(item.get("title") or ""),
                    company_name=company_name,
                    description=description,
                    location=str(location or ""),
                    department=str(item.get("department") or item.get("team") or ""),
                    employment_type=str(item.get("employmentType") or ""),
                    application_url=str(item.get("jobUrl") or item.get("applyUrl") or ""),
                    posted_at=parse_iso(item.get("publishedAt")),
                    remote=bool(item.get("isRemote")),
                    source="ashby",
                    source_url=str(item.get("jobUrl") or ""),
                    status="verified_active",
                    verification_method="ats_api",
                    company_ats_type="ashby",
                    company_ats_token=org,
                    raw={"id": item.get("id")},
                )
            )
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Hacker News "Who is hiring" (public hiring announcements)
# --------------------------------------------------------------------------- #
_HN_COMPANY_RE = re.compile(r"^([A-Z][A-Za-z0-9&.\-'’ ]{1,60})\s*[|·—–-]")


def _plausible_company_name(name: str) -> bool:
    """Reject prose that happens to start with a capital and contain a pipe."""
    name = (name or "").strip(" -|·—–\t")
    if len(name) < 2 or len(name) > 60:
        return False
    if any(ch in name for ch in "?!;:,"):
        return False
    words = name.split()
    if len(words) > 6:
        return False
    lowered = name.lower()
    if re.search(r"\b(i|i'm|i've|we|we're|my|our|you|your)\b", lowered):
        return False
    if len(words) > 2 and re.search(
        r"\b(is|are|was|were|have|has|had|need|needs|looking|hiring|seeking|knowing)\b", lowered
    ):
        return False
    if re.search(r"\b(engineer|developer|designer|manager|scientist|analyst|intern|remote|onsite|hybrid)\b", lowered):
        return False
    if lowered in {"telehealth", "fintech", "healthtech", "edtech", "startup", "startups", "ai", "remote"}:
        return False
    return True


def fetch_hn_hiring(limit: int = 60) -> SourceResult:
    started = time.time()
    result = SourceResult(source="hn_who_is_hiring", ok=False)
    try:
        story = http_get_json(
            HN_ALGOLIA,
            params={"query": "Ask HN: Who is hiring?", "tags": "story", "hitsPerPage": 5},
        )
        hits = [h for h in (story or {}).get("hits", []) if "who is hiring" in (h.get("title") or "").lower()]
        if not hits:
            result.ok = True
            result.note = "no recent 'Who is hiring' thread found"
            result.duration_ms = int((time.time() - started) * 1000)
            return result
        latest = sorted(hits, key=lambda h: h.get("created_at_i", 0), reverse=True)[0]
        story_id = latest.get("objectID")
        thread_url = f"https://news.ycombinator.com/item?id={story_id}"
        comments = http_get_json(
            HN_ALGOLIA,
            params={"tags": f"comment,story_{story_id}", "hitsPerPage": 100},
        )
        created = parse_iso(latest.get("created_at"))
        for c in (comments or {}).get("hits", [])[:limit]:
            text = strip_html(c.get("comment_text") or "")
            if len(text) < 80:
                continue
            first_line = text.split("\n")[0].strip()
            m = _HN_COMPANY_RE.match(first_line)
            company = m.group(1).strip() if m else ""
            if not _plausible_company_name(company):
                head = re.split(r"\s+(?:is hiring|hiring|seeks|looking)\b", first_line, flags=re.I)[0]
                company = head.strip(" -|·")[:60]
            if not _plausible_company_name(company):
                continue
            role = ""
            parts = [p.strip() for p in re.split(r"[|·]", first_line)]
            if len(parts) > 1:
                role = parts[1][:120]
            location = ""
            loc_match = re.search(
                r"\b(remote|hybrid|onsite)\b[^|\n]{0,40}", text[:400], re.IGNORECASE
            )
            if loc_match:
                location = loc_match.group(0)[:100]
            slug = slugify(company)
            result.companies.append(
                DiscoveredCompany(
                    name=company,
                    industry=infer_industry(text[:600]),
                    description=text[:1200],
                    location=location,
                    source="hn_who_is_hiring",
                    source_url=thread_url,
                    verified=False,
                    raw={"hn_object_id": c.get("objectID"), "thread": thread_url},
                )
            )
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"hn-{c.get('objectID')}",
                    title=role or "Hiring (announcement)",
                    company_name=company,
                    description=text[:6000],
                    location=location,
                    application_url=f"https://news.ycombinator.com/item?id={c.get('objectID')}",
                    posted_at=created,
                    source="hn_who_is_hiring",
                    source_url=f"https://news.ycombinator.com/item?id={c.get('objectID')}",
                    status="hiring_announcement",
                    verification_method="public_announcement",
                    raw={"hn_object_id": c.get("objectID")},
                )
            )
        result.ok = True
        result.note = f"thread {thread_url}"
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Remotive
# --------------------------------------------------------------------------- #
def fetch_remotive(limit: int = 40, search: str = "") -> SourceResult:
    started = time.time()
    result = SourceResult(source="remotive", ok=False)
    try:
        params: dict[str, Any] = {"limit": min(limit * 2, 200)}
        if search:
            params["search"] = search
        data = http_get_json(REMOTIVE_API, params=params)
        jobs_raw = (data or {}).get("jobs", [])
        seen: set[str] = set()
        for item in jobs_raw:
            company = str(item.get("company_name") or "").strip()
            if not company:
                continue
            if company not in seen:
                seen.add(company)
                result.companies.append(
                    DiscoveredCompany(
                        name=company,
                        logo_url=str(item.get("company_logo") or "")[:800],
                        industry=str(item.get("category") or "")[:160] or infer_industry(company),
                        description=sanitize_external(clean_description(item.get("description") or ""), 1200),
                        source="remotive",
                        source_url=str(item.get("url") or ""),
                        verified=True,
                        raw={"remotive_company": company},
                    )
                )
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"remotive-{item.get('id')}",
                    title=str(item.get("title") or ""),
                    company_name=company,
                    description=clean_description(item.get("description") or ""),
                    location=str(item.get("candidate_required_location") or "Remote"),
                    employment_type=str(item.get("job_type") or "").replace("_", " "),
                    department=str(item.get("category") or ""),
                    application_url=str(item.get("url") or ""),
                    posted_at=parse_iso(item.get("publication_date")),
                    remote=True,
                    source="remotive",
                    source_url=str(item.get("url") or ""),
                    status="verified_active",
                    verification_method="aggregator_api",
                    company_logo=str(item.get("company_logo") or ""),
                    raw={"id": item.get("id"), "salary": item.get("salary")},
                )
            )
            if len(result.jobs) >= limit:
                break
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Arbeitnow
# --------------------------------------------------------------------------- #
def fetch_arbeitnow(limit: int = 40) -> SourceResult:
    started = time.time()
    result = SourceResult(source="arbeitnow", ok=False)
    try:
        data = http_get_json(ARBEITNOW_API, params={"page": 1})
        rows = (data or {}).get("data", [])
        seen: set[str] = set()
        for item in rows:
            company = str(item.get("company_name") or "").strip()
            if not company:
                continue
            if company not in seen:
                seen.add(company)
                result.companies.append(
                    DiscoveredCompany(
                        name=company,
                        industry=infer_industry(" ".join(item.get("tags") or [])),
                        description=sanitize_external(clean_description(item.get("description") or ""), 1000),
                        location=str(item.get("location") or ""),
                        source="arbeitnow",
                        source_url=str(item.get("url") or ""),
                        verified=True,
                    )
                )
            result.jobs.append(
                DiscoveredJob(
                    external_id=f"arbeitnow-{item.get('slug')}",
                    title=str(item.get("title") or ""),
                    company_name=company,
                    description=clean_description(item.get("description") or ""),
                    location=str(item.get("location") or ""),
                    department=", ".join((item.get("tags") or [])[:3]),
                    employment_type=", ".join((item.get("job_types") or [])[:2]),
                    application_url=str(item.get("url") or ""),
                    posted_at=parse_iso(item.get("created_at")),
                    remote=bool(item.get("remote")),
                    source="arbeitnow",
                    source_url=str(item.get("url") or ""),
                    status="verified_active",
                    verification_method="aggregator_api",
                    raw={"slug": item.get("slug")},
                )
            )
            if len(result.jobs) >= limit:
                break
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Y Combinator directory (public Algolia index used by ycombinator.com)
# --------------------------------------------------------------------------- #
def fetch_yc_directory(limit: int = 60, query: str = "") -> SourceResult:
    started = time.time()
    result = SourceResult(source="yc_directory", ok=False)
    if not settings.yc_algolia_app_id or not settings.yc_algolia_api_key:
        result.skipped = True
        result.note = "YC Algolia credentials not configured"
        return result
    try:
        import httpx

        url = f"https://{settings.yc_algolia_app_id}-dsn.algolia.net/1/indexes/{settings.yc_algolia_index}/query"
        payload = {
            "query": query,
            "hitsPerPage": min(limit, 100),
            "numericFilters": ["team_size>=1", "team_size<=200"],
        }
        with httpx.Client(timeout=settings.http_timeout_seconds) as client:
            resp = client.post(
                url,
                json=payload,
                headers={
                    "X-Algolia-Application-Id": settings.yc_algolia_app_id,
                    "X-Algolia-API-Key": settings.yc_algolia_api_key,
                    "Content-Type": "application/json",
                    "User-Agent": settings.discovery_user_agent,
                },
            )
        if resp.status_code >= 400:
            raise RuntimeError(f"Algolia HTTP {resp.status_code}: {resp.text[:200]}")
        hits = resp.json().get("hits", [])
        for hit in hits:
            name = str(hit.get("name") or "").strip()
            if not name:
                continue
            website = str(hit.get("website") or "")
            batch = str(hit.get("batch") or "")
            team_size = hit.get("team_size")
            result.companies.append(
                DiscoveredCompany(
                    name=name,
                    website=website,
                    description=sanitize_external(
                        str(hit.get("long_description") or hit.get("one_liner") or ""), 3000
                    ),
                    industry=str(hit.get("industry") or ""),
                    location=str(hit.get("location") or hit.get("all_locations") or ""),
                    logo_url=str(hit.get("small_logo_thumb_url") or hit.get("logo_url") or "")[:800],
                    company_stage=f"YC {batch}" if batch else "",
                    technologies=tech_stack_from_text(
                        " ".join([str(hit.get("one_liner") or ""), " ".join(hit.get("tags") or [])])
                    ),
                    source="yc_directory",
                    source_url=str(hit.get("url") or f"https://www.ycombinator.com/companies/{slugify(name)}"),
                    verified=False,
                    verification_status="verified_source",
                    raw={
                        "batch": batch,
                        "team_size": team_size,
                        "tags": hit.get("tags"),
                        "status": hit.get("status"),
                    },
                )
            )
            if len(result.companies) >= limit:
                break
        result.ok = True
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Company website research
# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Product Hunt — official GraphQL API when a token is configured, otherwise the
# public Atom feed. Products are startup signals, not verified companies.
# --------------------------------------------------------------------------- #
PRODUCT_HUNT_GRAPHQL = "https://api.producthunt.com/v2/api/graphql"
ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}


def _product_hunt_entries_from_feed(limit: int) -> list[dict[str, Any]]:
    text, _ = http_get_text(settings.product_hunt_feed_url)
    root = ET.fromstring(text)
    entries: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ATOM_NS)[:limit]:
        title = (entry.findtext("a:title", default="", namespaces=ATOM_NS) or "").strip()
        link_el = entry.find("a:link", ATOM_NS)
        product_url = link_el.get("href", "") if link_el is not None else ""
        content_html = entry.findtext("a:content", default="", namespaces=ATOM_NS) or ""
        tagline = clean_description(content_html, 500)
        # The feed's "Link" entry is a Product Hunt redirect to the product site.
        redirect = re.search(r'href="(https://www\.producthunt\.com/r/p/[^"]+)"', content_html)
        author = entry.findtext("a:author/a:name", default="", namespaces=ATOM_NS) or ""
        published = entry.findtext("a:published", default="", namespaces=ATOM_NS) or ""
        if not title or not product_url:
            continue
        entries.append(
            {
                "name": title,
                "tagline": tagline,
                "product_url": product_url,
                "website": "",
                "redirect_url": redirect.group(1) if redirect else "",
                "maker": author.strip(),
                "published": published,
                "source": "product_hunt_feed",
            }
        )
    return entries


def fetch_product_hunt(limit: int = 30) -> SourceResult:
    started = time.time()
    result = SourceResult(source="product_hunt", ok=False)
    try:
        records: list[dict[str, Any]] = []
        if settings.product_hunt_token:
            query = """
            query($first: Int!) {
              posts(first: $first, order: RANKING) {
                edges { node { name tagline url website createdAt
                  topics { edges { node { name } } } } }
              }
            }
            """
            with httpx.Client(timeout=settings.http_timeout_seconds) as client:
                resp = client.post(
                    PRODUCT_HUNT_GRAPHQL,
                    json={"query": query, "variables": {"first": limit}},
                    headers={
                        "Authorization": f"Bearer {settings.product_hunt_token}",
                        "Content-Type": "application/json",
                        "Accept": "application/json",
                        "User-Agent": settings.discovery_user_agent,
                    },
                )
            if resp.status_code >= 400:
                raise RuntimeError(f"Product Hunt API HTTP {resp.status_code}: {resp.text[:160]}")
            payload = resp.json()
            if payload.get("errors"):
                raise RuntimeError(f"Product Hunt API error: {str(payload['errors'])[:200]}")
            for edge in ((payload.get("data") or {}).get("posts") or {}).get("edges", [])[:limit]:
                node = edge.get("node") or {}
                topics = [
                    ((t.get("node") or {}).get("name") or "")
                    for t in ((node.get("topics") or {}).get("edges") or [])
                ]
                records.append(
                    {
                        "name": str(node.get("name") or "").strip(),
                        "tagline": str(node.get("tagline") or "").strip(),
                        "product_url": str(node.get("url") or ""),
                        "website": str(node.get("website") or ""),
                        "redirect_url": "",
                        "maker": "",
                        "published": str(node.get("createdAt") or ""),
                        "source": "product_hunt_api",
                        "topics": [t for t in topics if t],
                    }
                )
        else:
            records = _product_hunt_entries_from_feed(limit)

        for item in records:
            name = sanitize_external(item["name"], 200).strip()
            if not name:
                continue
            description = sanitize_external(item.get("tagline") or "", 1200)
            techs = tech_stack_from_text(" ".join([description, " ".join(item.get("topics") or [])]))
            result.companies.append(
                DiscoveredCompany(
                    name=name,
                    website=(item.get("website") or "")[:600],
                    description=description,
                    industry=infer_industry(description or name),
                    technologies=techs,
                    source="product_hunt",
                    source_url=(item.get("product_url") or "")[:1000],
                    verified=False,
                    verification_status="unverified",
                    raw=item,
                )
            )
        result.ok = True
        result.note = (
            "Product Hunt GraphQL API"
            if settings.product_hunt_token
            else "Product Hunt public Atom feed (products are discovery signals, not verified companies)"
        )
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# TechCrunch RSS — funding/launch signals only. Never treated as hiring proof.
# --------------------------------------------------------------------------- #
_TECHCRUNCH_FUNDING_RE = re.compile(
    r"^(?:exclusive[:\s]+)?(?P<name>[A-Z][A-Za-z0-9&.\-' ]{1,45}?)\s+"
    r"(?:raises|lands|secures|closes|nabs|picks up)\b",
    re.IGNORECASE,
)
_TECHCRUNCH_LAUNCH_RE = re.compile(
    r"^(?:exclusive[:\s]+)?(?P<name>[A-Z][A-Za-z0-9&.\-' ]{1,45}?)\s+"
    r"(?:launches|unveils|debuts|introduces)\b",
    re.IGNORECASE,
)
TECHCRUNCH_SKIP_NAMES = {
    "startup",
    "startups",
    "ai",
    "the",
    "this",
    "new",
    "techcrunch",
    "exclusive",
    "report",
}


def fetch_techcrunch(limit: int = 30) -> SourceResult:
    started = time.time()
    result = SourceResult(source="techcrunch", ok=False)
    try:
        text, _ = http_get_text(settings.techcrunch_feed_url)
        root = ET.fromstring(text)
        items = root.findall(".//item")[: max(limit * 3, limit)]
        seen: set[str] = set()
        for item in items:
            title = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            description = clean_description(item.findtext("description") or "", 1200)
            pub = item.findtext("pubDate") or ""
            categories = [c.text or "" for c in item.findall("category")]
            match = _TECHCRUNCH_FUNDING_RE.match(title) or _TECHCRUNCH_LAUNCH_RE.match(title)
            if not match:
                continue
            name = re.sub(r"\s+", " ", match.group("name")).strip(" ,.-")
            if not name or len(name) < 2 or name.lower() in TECHCRUNCH_SKIP_NAMES:
                continue
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            result.companies.append(
                DiscoveredCompany(
                    name=name[:200],
                    website="",
                    description=description,
                    industry=infer_industry(f"{title} {' '.join(categories)}"),
                    technologies=tech_stack_from_text(description),
                    source="techcrunch",
                    source_url=link[:1000],
                    verified=False,
                    verification_status="unverified",
                    raw={
                        "article_title": title,
                        "article_url": link,
                        "published_at": pub,
                        "categories": categories[:8],
                        "signal": "funding_or_launch",
                    },
                )
            )
            if len(result.companies) >= limit:
                break
        result.ok = True
        result.note = "TechCrunch RSS funding/launch signals; not evidence of hiring"
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# GitHub public search — startup organizations publishing code.
# --------------------------------------------------------------------------- #
def fetch_github_discovery(limit: int = 20) -> SourceResult:
    started = time.time()
    result = SourceResult(source="github", ok=False)
    try:
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if settings.github_api_token:
            headers["Authorization"] = f"Bearer {settings.github_api_token}"
        data = http_get_json(
            "https://api.github.com/search/repositories",
            params={
                "q": settings.github_discovery_query,
                "sort": "updated",
                "order": "desc",
                "per_page": min(max(limit, 1), 50),
            },
            headers=headers,
        )
        items = (data or {}).get("items", []) if isinstance(data, dict) else []
        seen: set[str] = set()
        for repo in items:
            owner = repo.get("owner") or {}
            login = str(owner.get("login") or "").strip()
            owner_type = str(owner.get("type") or "")
            if not login or login.lower() in seen:
                continue
            # Organizations are much more likely to be companies than personal repos.
            if owner_type != "Organization" and not repo.get("homepage"):
                continue
            seen.add(login.lower())
            homepage = str(repo.get("homepage") or "")
            website = homepage if homepage.startswith("http") else ""
            topics = [str(t) for t in (repo.get("topics") or [])]
            description = str(repo.get("description") or "")
            techs = list(
                dict.fromkeys(
                    [*( [str(repo.get("language"))] if repo.get("language") else [] ), *topics, *tech_stack_from_text(description)]
                )
            )[:20]
            result.companies.append(
                DiscoveredCompany(
                    name=login[:200],
                    website=website[:600],
                    description=sanitize_external(description, 1200),
                    industry=infer_industry(f"{description} {' '.join(topics)}"),
                    technologies=techs,
                    source="github",
                    source_url=str(repo.get("html_url") or "")[:1000],
                    verified=False,
                    verification_status="unverified",
                    raw={
                        "repo_full_name": repo.get("full_name"),
                        "owner_type": owner_type,
                        "stars": repo.get("stargazers_count"),
                        "topics": topics[:12],
                    },
                )
            )
            if len(result.companies) >= limit:
                break
        result.ok = True
        result.note = f"GitHub public search: {settings.github_discovery_query}"
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


# --------------------------------------------------------------------------- #
# Brave Search API — opt-in, requires BRAVE_SEARCH_API_KEY.
# --------------------------------------------------------------------------- #
SEARCH_SKIP_URL_HINTS = (
    "/careers",
    "/career/",
    "/jobs/",
    "/job/",
    "/internship",
    "/listing",
    "/salary",
    "/blog/",
)
SEARCH_SKIP_TITLE_HINTS = (
    "intern",
    "internship",
    "hiring",
    "jobs",
    "job opening",
    "careers",
    "salary",
    "guide",
    "how to",
    " vs ",
    "top ",
    "best ",
)
SEARCH_SKIP_DOMAINS = (
    "linkedin.com",
    "indeed.com",
    "glassdoor.com",
    "techcrunch.com",
    "ycombinator.com",
    "github.com",
    "producthunt.com",
    "wikipedia.org",
    "reddit.com",
    "medium.com",
    "forbes.com",
    "bloomberg.com",
    "crunchbase.com",
    "wellfound.com",
    "angel.co",
)


def fetch_search_api(limit: int = 15) -> SourceResult:
    started = time.time()
    result = SourceResult(source="search_api", ok=False)
    if not settings.brave_search_api_key:
        result.skipped = True
        result.note = "BRAVE_SEARCH_API_KEY is not configured"
        result.duration_ms = int((time.time() - started) * 1000)
        return result
    try:
        data = http_get_json(
            "https://api.search.brave.com/res/v1/web/search",
            params={"q": settings.search_api_query, "count": min(max(limit, 1), 20)},
            headers={
                "Accept": "application/json",
                "X-Subscription-Token": settings.brave_search_api_key,
            },
        )
        results = ((data or {}).get("web") or {}).get("results", [])
        for item in results[:limit]:
            url = str(item.get("url") or "")
            title = str(item.get("title") or "").strip()
            domain = domain_from_url(url)
            if not url or any(domain == d or domain.endswith("." + d) for d in SEARCH_SKIP_DOMAINS):
                continue
            # Search results are often job ads or articles, not company homepages.
            if any(hint in url.lower() for hint in SEARCH_SKIP_URL_HINTS):
                continue
            lowered_title = title.lower()
            if any(hint in lowered_title for hint in SEARCH_SKIP_TITLE_HINTS):
                continue
            name = re.split(r"\s+[|\-–—:]\s+", title)[0].strip()
            if not name or len(name.split()) > 5 or len(name) < 2:
                continue
            result.companies.append(
                DiscoveredCompany(
                    name=sanitize_external(name, 200),
                    website=url[:600],
                    description=sanitize_external(str(item.get("description") or ""), 1200),
                    industry=infer_industry(title),
                    source="search_api",
                    source_url=url[:1000],
                    verified=False,
                    verification_status="unverified",
                    raw={"title": title, "query": settings.search_api_query},
                )
            )
        result.ok = True
        result.note = f"Brave Search: {settings.search_api_query}"
        result.duration_ms = int((time.time() - started) * 1000)
    except Exception as exc:
        result.error = str(exc)[:300]
        result.duration_ms = int((time.time() - started) * 1000)
    return result


def research_website(url: str) -> dict[str, Any]:
    """Fetch a company's public homepage. Returns extracted text, no execution."""
    try:
        raw_html, final_url = http_get_text(url)
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300], "url": url}
    text = strip_html(raw_html)
    text = normalize_whitespace(text)
    title_m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw_html)
    title = sanitize_external(strip_html(title_m.group(1)), 300) if title_m else ""
    description = ""
    desc_m = re.search(
        r'(?is)<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', raw_html
    )
    if desc_m:
        description = sanitize_external(desc_m.group(1), 800)
    return {
        "ok": True,
        "url": final_url,
        "domain": domain_from_url(final_url),
        "title": title,
        "meta_description": description,
        "text": text[:20000],
        "text_hash": content_hash(text[:20000]),
        "links": [m[:1000] for m in re.findall(r'href=["\'](https?://[^"\']+)', raw_html, re.I)][:200],
    }
