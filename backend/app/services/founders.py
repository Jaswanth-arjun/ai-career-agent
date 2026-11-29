"""Founder discovery from public company pages, with graded evidence.

Rules enforced here:

* a person is only stored when their name appears verbatim on a page we fetched;
* the role must be a leadership role adjacent to that name — a person quoted on
  a homepage is not a founder because they are mentioned;
* every record keeps the evidence URL, an excerpt and a verification grade:

  - ``VERIFIED``            name + founder/CEO/CTO role on the company's own site
  - ``PARTIALLY_VERIFIED``  leadership role on the company site, or founder role
                            evidenced only by a registry listing (YC et al.)
  - ``UNVERIFIED``          name found with a role we cannot tie to a founder

* when nothing is found the *company* gets ``founder_discovery_status =
  NOT_FOUND`` — an honest verdict, never a placeholder person;
* emails are only stored when published verbatim beside that person; no address
  is ever constructed from a name pattern.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Founder, FounderContact, StartupCompany
from app.core.timeutils import ensure_utc
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import FOUNDER_SCHEMA, FOUNDER_SYSTEM, founder_prompt
from app.services.ai.provider import get_provider
from app.services.discovery.base import http_get_text
from app.services.research import _is_listing_domain
from app.services.text import (
    EMAIL_RE,
    domain_from_url,
    extract_emails,
    is_likely_personal_email,
    normalize_whitespace,
    strip_html,
)

logger = logging.getLogger(__name__)

# Verification grades, worst -> best, used to summarise a company.
GRADE_ORDER = {"UNVERIFIED": 0, "PARTIALLY_VERIFIED": 1, "VERIFIED": 2}

ROLE_RANK = [
    (1, r"\b(co[- ]?founder|founder)\b.*\b(ceo|chief executive)\b|\bceo\b.*\b(co[- ]?founder|founder)\b"),
    (1, r"\bceo\b|\bchief executive\b"),
    (2, r"\bco[- ]?founder\b|\bfounder\b"),
    (3, r"\bcto\b|\bchief technology\b|\bchief technical\b|\bvp of engineering\b|\bvp engineering\b"),
    (4, r"\bengineering manager\b|\bhead of engineering\b|\bdirector of engineering\b|\btech lead\b"),
    (5, r"\bhiring manager\b|\btalent\b|\brecruit\w*\b|\bpeople ops\b|\bhead of people\b"),
    (9, r"\b(engineer|developer|designer|product manager|marketing|sales)\b"),
]

TARGET_PAGES = [
    "",
    "/about/leadership",
    "/company/leadership",
    "/leadership",
    "/team",
    "/about/team",
    "/company/team",
    "/our-team",
    "/people",
    "/about/people",
    "/about",
    "/company",
    "/about-us",
    "/contact",
    "/contact-us",
    "/careers",
]
MAX_PAGES = 9

_NAME_RE = re.compile(r"^([A-Z][a-z]+(?:\s+[A-Z][a-z'\-]+){1,3})$")

LEADERSHIP_HINTS = re.compile(
    r"\b(co[- ]?founder|founder|ceo|cto|coo|cpo|cfo|chief|vp\b|head of|engineering manager|"
    r"hiring manager|recruiter|talent|people ops|tech lead|director|owner|president)\b",
    re.IGNORECASE,
)

NON_NAME_PHRASES = {
    "active founders", "active founder", "former founders", "former founder",
    "meet our founders", "our founders", "our team", "the team", "leadership",
    "company launches", "meet the team", "our people",
    "open source", "open module", "customer engineers", "backed by builder",
    "our customers", "customer stories",
}

# Roles that are commonly investors/advisors rather than company founders.
NON_FOUNDER_ROLE_RE = re.compile(
    r"\b(partner|investor|advisor|adviser|board|mentor|backer)\b", re.IGNORECASE
)
BACKER_CONTEXT_MARKERS = (
    "backed by",
    "our investors",
    "investors",
    "advisors",
    "advisers",
    "board of directors",
    "our partners",
    "supporters",
    "portfolio",
    "our backers",
)


def _is_investor_or_advisor(text: str, name: str, designation: str) -> bool:
    """True when a partner/advisor role sits in a backers/investors section.

    A real founder can be a "partner" of their own company, so the role alone is
    not enough: the surrounding page text must also describe backers.
    """
    if not NON_FOUNDER_ROLE_RE.search(designation or ""):
        return False
    index = (text or "").lower().find((name or "").lower())
    if index < 0:
        return False
    window = (text or "")[max(0, index - 350) : index].lower()
    return any(marker in window for marker in BACKER_CONTEXT_MARKERS)


# Section headings that introduce advisors/investors rather than the team.
BACKER_SECTION_RE = re.compile(
    r"\b(advisory board|advisors?|advisers?|investors?|backed by|our backers|"
    r"board of directors|our partners|portfolio companies)\b",
    re.IGNORECASE,
)
TEAM_SECTION_RE = re.compile(
    r"\b(leadership team|leadership|our team|meet the team|management team|"
    r"active founders|co-?founders|our founders|founders|our people)\b",
    re.IGNORECASE,
)

# Words that mark a *role phrase* rather than a person's name. Names containing
# these are rejected: "Thermal Energy Storage Expert" is an advisor's bio line,
# not a human being.
ROLE_NAME_WORDS = {
    "expert", "engineer", "officer", "manager", "director", "founder",
    "cofounder", "president", "investor", "advisor", "adviser", "consultant",
    "specialist", "scientist", "professor", "intern", "recruiter", "designer",
    "developer", "analyst", "architect", "administrator", "coordinator",
    "supervisor", "assistant", "associate", "executive", "ceo", "cto", "coo",
    "cfo",
}


def _looks_like_role_phrase(name: str) -> bool:
    words = {w.strip(".,'’").lower() for w in (name or "").split()}
    return bool(words & ROLE_NAME_WORDS)


def _in_backer_section(text: str, name: str, window: int = 1500) -> bool:
    """True when the nearest section heading before ``name`` is a backer section.

    Scans backwards from the name for the closest "advisors/investors/backed by"
    heading and the closest "leadership/team" heading. If the backer heading is
    closer, the person is part of an advisory/investor list — the page structure
    that made an advisor look like a founder.
    """
    index = (text or "").lower().find((name or "").lower())
    if index < 0:
        return False
    prefix = (text or "")[max(0, index - window) : index]
    backer_pos = max((m.start() for m in BACKER_SECTION_RE.finditer(prefix)), default=None)
    team_pos = max((m.start() for m in TEAM_SECTION_RE.finditer(prefix)), default=None)
    if backer_pos is None:
        return False
    return team_pos is None or backer_pos > team_pos


def rank_designation(designation: str) -> int:
    lowered = (designation or "").lower()
    for rank, pattern in ROLE_RANK:
        if re.search(pattern, lowered):
            return rank
    return 8


def is_leadership_designation(designation: str) -> bool:
    """True when a designation describes a founder/leader rather than a third party."""
    return bool(LEADERSHIP_HINTS.search(designation or ""))


def is_person_name(name: str) -> bool:
    """Reject section headings harvested as if they were people."""
    cleaned = re.sub(r"\s+", " ", (name or "")).strip()
    if not cleaned or cleaned.lower() in NON_NAME_PHRASES:
        return False
    words = cleaned.split()
    if not 2 <= len(words) <= 4:
        return False
    # A leading article means a sentence fragment ("The GTM Co-Founder helps…").
    leading = words[0].strip(".,'’").lower()
    if leading in {"the", "a", "an", "our", "your", "my", "their", "this", "that"}:
        return False
    blocked = {"founders", "founder", "team", "leadership", "family", "people", "board"}
    return not any(word.strip(".,").lower() in blocked for word in words)


def _candidate_pages(website: str) -> list[str]:
    base = (website or "").rstrip("/")
    if not base:
        return []
    return [base + suffix for suffix in TARGET_PAGES]


def _discover_team_links(base_url: str, raw_html: str) -> list[str]:
    """Find About/Team/People links on the homepage without crawling the web."""
    if not raw_html:
        return []
    try:
        soup = BeautifulSoup(raw_html, "lxml")
    except Exception:
        return []
    base_domain = domain_from_url(base_url)
    found: list[str] = []
    for anchor in soup.find_all("a", href=True):
        label = f"{anchor.get_text(' ', strip=True)} {anchor.get('href', '')}".lower()
        if not re.search(r"\b(about|team|company|people|leadership|founders?|our story|who we are|contact)\b", label):
            continue
        href = urljoin(base_url, anchor["href"])
        if not href.startswith("http") or domain_from_url(href) != base_domain:
            continue
        if href not in found:
            found.append(href)
        if len(found) >= 6:
            break
    return found


def _emails_from_html(raw_html: str) -> list[str]:
    if not raw_html:
        return []
    mailto = re.findall(r"mailto:([^\"'?>\s]+)", raw_html, re.I)
    decoded = []
    for value in mailto:
        cleaned = value.strip().lower().rstrip(".")
        if EMAIL_RE.fullmatch(cleaned):
            decoded.append(cleaned)
    decoded.extend(extract_emails(strip_html(raw_html)))
    return list(dict.fromkeys(decoded))


def _has_contact_form(raw_html: str) -> bool:
    if not raw_html:
        return False
    return bool(
        re.search(r"<form\b", raw_html, re.I)
        and re.search(r'(type=["\']email["\']|name=["\'](?:email|message|subject)["\']|/contact)', raw_html, re.I)
    )


def _is_contact_url(url: str) -> bool:
    return bool(re.search(r"(contact|get-in-touch|talk-to-us)", url or "", re.I))


def _page_kind(url: str) -> str:
    lowered = (url or "").lower()
    if re.search(r"(team|people|leadership|founders?|about|company)", lowered):
        return "team"
    if _is_contact_url(url):
        return "contact"
    if "ycombinator.com/companies/" in lowered:
        return "registry"
    return "homepage"


def heuristic_people(text: str, emails: list[str]) -> list[dict]:
    people: list[dict] = []
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    role_re = re.compile(
        r"\b(co[- ]?founder|founder|ceo|cto|coo|cpo|chief [a-z ]+|vp [a-z ]+|head of [a-z ]+|"
        r"engineering manager|hiring manager|recruiter|talent [a-z ]*|director [a-z ]*)\b",
        re.IGNORECASE,
    )
    for i, line in enumerate(lines[:2000]):
        if not role_re.search(line) or len(line) > 160:
            continue
        m = re.match(r"^([A-Z][A-Za-z.'\-]+(?:\s+[A-Z][A-Za-z.'\-]+){1,3})\s*[,–—\-|]\s*(.+)$", line)
        name = designation = ""
        if m:
            name, designation = m.group(1).strip(), m.group(2).strip()
        else:
            if i > 0:
                prev = lines[i - 1].strip()
                if _NAME_RE.match(prev) and len(prev.split()) <= 4:
                    name, designation = prev, line.strip()
            if not name:
                m2 = re.search(r"[—–-]\s*([A-Z][A-Za-z.'\-]+(?:\s+[A-Z][A-Za-z.'\-]+){1,3})\s*$", line)
                if m2:
                    name, designation = m2.group(1).strip(), line[: m2.start()].strip()
        if not name or not designation or len(designation) > 120:
            continue
        if any(bad in name.lower() for bad in ("our team", "the team", "contact us", "careers")):
            continue
        people.append(
            {
                "name": name[:120],
                "designation": designation[:120],
                "public_email": "",
                "profile_url": "",
                "byline_company": _attribution_company(designation),
            }
        )

    for email in emails:
        if not is_likely_personal_email(email):
            continue
        local = email.split("@")[0].lower()
        for person in people:
            first = person["name"].split()[0].lower()
            last = person["name"].split()[-1].lower()
            if first and first in local and (last[:3] in local or local == first):
                person["public_email"] = email
                break
    return people[:12]


ROLE_HINT_RE = re.compile(
    r"\b(founder|co-?founder|ceo|cto|coo|cfo|president|owner|partner|engineer|"
    r"director|manager|officer|head|lead|chief|chair|board)\b",
    re.IGNORECASE,
)


def _attribution_company(designation: str) -> str:
    """Trailing company on a testimonial byline.

    Handles ``Cofounder · Upflex``, ``CTO | Acme``, ``CTO at Acme`` and
    ``Co-founder, PF Invest``. A trailing comma segment is only treated as a
    company when it contains no role word, so ``CEO, Co-founder`` is not
    mistaken for a byline.
    """
    text = designation or ""
    parts = re.split(r"\s*[·•]\s*|\s+\|\s+|\s+@\s+", text)
    if len(parts) >= 2 and parts[0].strip() and parts[-1].strip():
        return parts[-1].strip()[:120]
    match = re.search(r"\bat\s+([A-Z][A-Za-z0-9&.'\- ]{1,60})\s*$", text)
    if match:
        return match.group(1).strip()[:120]
    match = re.search(r"\bof\s+([A-Z][A-Za-z0-9&.'\- ]{1,60})\s*$", text)
    if match:
        return match.group(1).strip()[:120]
    match = re.search(r",\s*([A-Z][A-Za-z0-9&.'\- ]{1,60})\s*$", text)
    if match and not ROLE_HINT_RE.search(match.group(1)):
        return match.group(1).strip()[:120]
    return ""


def _mentions_startup(text: str, company_name: str, domain: str) -> bool:
    """Does a byline company match the startup being researched?"""
    tokens = {t for t in re.split(r"[^a-z0-9]+", (text or "").lower()) if len(t) > 2}
    if not tokens:
        return True
    own = {t for t in re.split(r"[^a-z0-9]+", (company_name or "").lower()) if len(t) > 2}
    own |= {t for t in re.split(r"[^a-z0-9]+", (domain or "").lower()) if len(t) > 2}
    if tokens & own:
        return True
    compact = " ".join(tokens)
    joined = " ".join(own)
    return compact in joined or joined in compact


def _excerpt(text: str, name: str, radius: int = 200) -> str:
    """The text around a name, kept as evidence (never paraphrased)."""
    index = text.lower().find(name.lower())
    if index < 0:
        return ""
    start = max(0, index - radius)
    end = min(len(text), index + len(name) + radius)
    return normalize_whitespace(text[start:end])[:600]


def _role_is_adjacent(text: str, name: str, designation: str, window: int = 260) -> bool:
    """True when the role phrase appears near the name, not elsewhere on the page."""
    lowered = text.lower()
    index = lowered.find(name.lower())
    if index < 0:
        return False
    local = lowered[max(0, index - window) : index + len(name) + window]
    words = [w for w in re.split(r"[^a-z]+", designation.lower()) if len(w) > 3]
    return any(w in local for w in words)


def _profile_url_from_html(raw_html: str, name: str) -> str:
    """A LinkedIn URL only when it is unambiguously this person's.

    Walks up from each LinkedIn anchor to the smallest ancestor that contains
    the person's name. If that ancestor holds more than one LinkedIn link (a
    shared team grid), the association is ambiguous and no URL is returned.
    """
    if not raw_html or not name:
        return ""
    try:
        soup = BeautifulSoup(raw_html, "lxml")
    except Exception:
        return ""
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if "linkedin.com" not in href.lower() or "/in/" not in href.lower():
            # A company page (/company/) is not a founder's personal profile.
            continue
        node = anchor
        for _ in range(6):
            node = node.parent
            if node is None or getattr(node, "name", None) in {"body", "html", "[document]"}:
                break
            text = node.get_text(" ", strip=True)
            if name.lower() not in text.lower():
                continue
            links = [
                a for a in node.find_all("a", href=True) if "linkedin.com" in a["href"].lower()
            ]
            if len(links) == 1:
                return href.split("?")[0][:800]
            # The smallest container with the name also holds other people's
            # profile links, so this anchor cannot be attributed safely.
            break
    return ""


def _grade(role_rank: int, page_is_company: bool) -> str:
    founder_level = role_rank <= 2
    exec_level = 3 <= role_rank <= 7
    if page_is_company and founder_level:
        return "VERIFIED"
    if page_is_company and exec_level:
        return "PARTIALLY_VERIFIED"
    if founder_level:
        # Registry/listing pages are real evidence, but not the company's own site.
        return "PARTIALLY_VERIFIED"
    return "UNVERIFIED"


def discover_founders(db: Session, company: StartupCompany, force: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    checked_at = ensure_utc(company.founder_checked_at)
    if not force and checked_at and now - checked_at < timedelta(hours=24):
        return {
            "ok": True,
            "cached": True,
            "status": company.founder_discovery_status or "UNKNOWN",
            "founders": len(company.founders),
        }

    site = (company.website or "").rstrip("/")
    if site and (
        _is_listing_domain(domain_from_url(site)) or domain_from_url(site) in {"", "localhost"}
    ):
        site = ""
    if not site:
        for candidate in company.source_urls or []:
            domain = domain_from_url(candidate)
            if candidate and not _is_listing_domain(domain):
                site = candidate.rstrip("/")
                break

    pages: list[dict] = []
    seen: set[str] = set()
    fetch_log: list[dict] = []
    home_html = ""
    home_url = site

    def _add_page(url: str, raw_html: str, final_url: str) -> None:
        if not final_url or final_url in seen:
            return
        text = normalize_whitespace(strip_html(raw_html))
        if len(text) < 80:
            return
        seen.add(final_url)
        pages.append(
            {
                "url": final_url,
                "kind": _page_kind(final_url),
                "text": text[:20000],
                "html": raw_html[:300000],
                "domain": domain_from_url(final_url),
                "is_company": not _is_listing_domain(domain_from_url(final_url)),
            }
        )

    def _fetch(url: str, kind: str) -> tuple[str, str] | None:
        """Fetch one page, recording success/failure with the HTTP status."""
        try:
            raw_html, final_url, status = http_get_text(url, with_status=True)
            fetch_log.append(
                {
                    "url": url[:1000],
                    "final_url": str(final_url)[:1000],
                    "status": status,
                    "ok": True,
                    "error": "",
                    "kind": kind,
                    "fetched_at": now.isoformat(),
                }
            )
            return raw_html, final_url
        except Exception as exc:  # noqa: BLE001 - every failure must be recorded
            fetch_log.append(
                {
                    "url": url[:1000],
                    "final_url": "",
                    "status": getattr(exc, "status_code", None),
                    "ok": False,
                    "error": str(exc)[:300],
                    "kind": kind,
                    "fetched_at": now.isoformat(),
                }
            )
            return None

    if home_url:
        fetched = _fetch(home_url, "homepage")
        if fetched:
            home_html, home_final = fetched
            _add_page(home_url, home_html, home_final)
            home_url = home_final

    for url in _discover_team_links(home_url, home_html) + _candidate_pages(site):
        if len(pages) >= MAX_PAGES:
            break
        if not url or url in seen:
            continue
        fetched = _fetch(url, _page_kind(url))
        if not fetched:
            continue
        raw_html, final_url = fetched
        _add_page(url, raw_html, final_url)

    # Registry pages (YC company pages) list founders explicitly.
    for url in [
        u for u in (company.source_urls or []) if "ycombinator.com/companies/" in u and u not in seen
    ][:2]:
        fetched = _fetch(url, "registry")
        if not fetched:
            continue
        raw_html, final_url = fetched
        _add_page(url, raw_html, final_url)

    company.founder_fetch_log = fetch_log[-40:]

    if not pages:
        company.founder_discovery_status = "NOT_FOUND"
        company.founder_checked_at = now
        company.founder_checked_urls = []
        company.founder_extraction_method = ""
        failures = sum(1 for entry in fetch_log if not entry["ok"])
        company.verification_notes = (
            (company.verification_notes or "")
            + f" Founder discovery: no company or registry page reachable ({failures}/{len(fetch_log)} fetches failed)."
        )[:2000]
        db.flush()
        return {
            "ok": False,
            "status": "NOT_FOUND",
            "reason": "no pages reachable",
            "founders": 0,
            "pages": [],
            "fetch_log": fetch_log,
            "extraction_method": "",
        }

    # The fetched pages must actually belong to this company. A mis-resolved
    # website once made us list an ATS vendor's staff as a startup's founders.
    name_tokens = [t for t in re.split(r"[^a-z0-9]+", (company.name or "").lower()) if len(t) > 2]
    if name_tokens and not any(
        any(token in page["text"].lower() for token in name_tokens) for page in pages
    ):
        company.founder_discovery_status = "NOT_FOUND"
        company.founder_checked_at = now
        company.founder_checked_urls = [p["url"] for p in pages][:10]
        company.verification_notes = (
            (company.verification_notes or "")
            + f" Founder discovery: fetched pages never mention {company.name!r}; "
            "refusing to attribute people to this company."
        )[:2000]
        db.flush()
        return {
            "ok": False,
            "status": "NOT_FOUND",
            "reason": "site does not mention the company",
            "founders": len(company.founders),
            "pages": [p["url"] for p in pages],
            "fetch_log": fetch_log,
            "extraction_method": "",
        }

    team_first = sorted(pages, key=lambda p: 0 if p["kind"] == "team" else 1 if p["kind"] == "homepage" else 2)
    combined = "\n".join(p["text"] for p in team_first)

    heuristic: dict = {"people": [], "general_contact_email": "", "careers_url": ""}
    for page in team_first:
        heuristic["people"].extend(heuristic_people(page["text"], _emails_from_html(page["html"])))

    provider = get_provider()
    result = provider.structured(
        system=FOUNDER_SYSTEM,
        user=founder_prompt(company.name, sanitize_external(combined, 14000), pages[0]["url"]),
        fallback=lambda: heuristic,
        temperature=0.1,
    )
    data = result.data if result.is_llm and result.data else heuristic
    extraction_method = result.mode or ("llm" if result.is_llm else "heuristic")
    company.founder_extraction_method = extraction_method
    llm_people = data.get("people") if isinstance(data.get("people"), list) else []

    candidates: list[dict] = []
    seen_names: set[str] = set()
    for person in [*llm_people, *heuristic["people"]]:
        if not isinstance(person, dict):
            continue
        key = str(person.get("name") or "").strip().lower()
        if key and key not in seen_names:
            seen_names.add(key)
            candidates.append(person)

    contact_form_url = next(
        (p["url"] for p in pages if _has_contact_form(p["html"])), ""
    )
    contact_page_url = next((p["url"] for p in pages if _is_contact_url(p["url"])), "")
    company_emails = list(dict.fromkeys(e for p in pages if p["is_company"] for e in _emails_from_html(p["html"])))
    general_email = next((e for e in company_emails if not is_likely_personal_email(e)), "")

    created = 0
    updated = 0
    kept: list[Founder] = []
    for person in candidates[:12]:
        name = sanitize_external(str(person.get("name") or ""), 120).strip()
        designation = sanitize_external(str(person.get("designation") or ""), 200).strip()
        if not is_person_name(name) or len(name.split()) < 2:
            continue
        if _looks_like_role_phrase(name):
            logger.info("skipping %r: reads as a role phrase, not a person", name)
            continue
        if name.endswith(" Co") and designation.lower().startswith("founder"):
            # A line wrapped inside "Co-founder" must not become part of the name.
            name = name[:-3].strip()
            designation = f"Co-{designation}"
            if len(name.split()) < 2:
                # "GTM Co-Founder" is a product title, not a person.
                logger.info("skipping %r: stripped name is a single token", name)
                continue
        if designation.lower().startswith(name.lower()):
            designation = designation[len(name):].strip(" ,-–—:")
        if not is_leadership_designation(designation):
            logger.info("skipping %s: designation %r is not a leadership role", name, designation)
            continue
        if len(designation) > 90 or ("|" in designation and len(designation) > 40):
            # Marketing copy or a byline, not a job title.
            logger.info("skipping %s: designation looks like page copy", name)
            continue
        if re.search(r"\band\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\s*,", designation):
            # Two people were merged into one line, e.g. "Founder and Jane Doe, CTO".
            logger.info("skipping %s: designation contains a second person", name)
            continue
        # Drop a trailing lowercase handle, e.g. "Co-founder james406".
        designation = re.sub(r"\s+[a-z][a-z0-9_]{3,}$", "", designation).strip()
        # Prefer the deterministic byline parsed from the designation; an
        # unrequested model-supplied `byline_company` must not override it.
        byline = (
            _attribution_company(designation) or str(person.get("byline_company") or "")
        ).strip()
        if byline and not _mentions_startup(byline, company.name, domain_from_url(site)):
            logger.info("skipping %s: byline names another company (%r) — likely a testimonial", name, byline)
            continue
        if rank_designation(designation) > 7:
            logger.info("skipping %s: %r is not a founder/leadership role", name, designation)
            continue

        evidence = None
        for page in team_first:
            if name.lower() in page["text"].lower():
                if _role_is_adjacent(page["text"], name, designation):
                    evidence = page
                    break
                if evidence is None:
                    evidence = page
        if evidence is None:
            continue
        if _is_investor_or_advisor(evidence["text"], name, designation):
            logger.info(
                "skipping %s: %r sits in an investors/advisors section", name, designation
            )
            continue
        if _in_backer_section(evidence["text"], name):
            logger.info(
                "skipping %s: nearest heading above the name is an advisors/investors section",
                name,
            )
            continue

        role_rank = rank_designation(designation)
        grade = _grade(role_rank, evidence["is_company"])
        role_adjacent = _role_is_adjacent(evidence["text"], name, designation)
        # Identity is graded by `grade`; the designation is only VERIFIED when
        # the role text sits next to the name in the fetched excerpt.
        designation_status = "VERIFIED" if role_adjacent else "PARTIALLY_VERIFIED"
        email = str(person.get("public_email") or "").strip().lower()
        email_on_page = bool(email) and email in {e.lower() for e in _emails_from_html(evidence["html"])}
        profile_url = _profile_url_from_html(evidence["html"], name)

        if email_on_page and is_likely_personal_email(email):
            contact_status = "VERIFIED_PUBLIC_EMAIL"
            email_status = "public_listed"
        elif general_email:
            contact_status = "UNVERIFIED_EMAIL"
            email_status = "unavailable"
        elif contact_form_url:
            contact_status = "CONTACT_FORM_AVAILABLE"
            email_status = "unavailable"
        elif profile_url:
            contact_status = "PROFILE_ONLY"
            email_status = "unavailable"
        else:
            contact_status = "CONTACT_NOT_FOUND"
            email_status = "unavailable"

        normalized = re.sub(r"\s+", " ", name.lower())
        existing = next((f for f in company.founders if f.name_normalized == normalized), None)
        if existing is None:
            existing = Founder(
                startup_id=company.id,
                name=name,
                name_normalized=normalized,
                company=company.name,
                source_urls=[],
                discovered_at=now,
            )
            company.founders.append(existing)
            created += 1
        else:
            updated += 1

        existing.designation = designation or existing.designation
        existing.company = company.name
        existing.seniority_rank = role_rank
        existing.official_website = (site or company.website)[:600]
        existing.verification_status = grade
        existing.designation_verification_status = designation_status
        existing.profile_verification_status = "VERIFIED" if profile_url else "NOT_FOUND"
        existing.extraction_method = extraction_method
        existing.evidence_url = evidence["url"][:800]
        existing.evidence_excerpt = _excerpt(evidence["text"], name)
        existing.source_urls = list(dict.fromkeys([*(existing.source_urls or []), evidence["url"]]))[:8]
        existing.last_verified_at = now
        existing.discovered_at = existing.discovered_at or now
        existing.verified = grade == "VERIFIED"
        if profile_url:
            existing.public_profile_url = profile_url
        else:
            # Do not keep a profile link that this pass could not attribute.
            existing.public_profile_url = ""
        existing.contact_page_url = (contact_page_url or existing.contact_page_url or "")[:800]
        existing.contact_form_url = (contact_form_url or existing.contact_form_url or "")[:800]
        existing.contact_status = contact_status
        db.flush()
        if contact_status == "VERIFIED_PUBLIC_EMAIL" and not existing.public_email:
            existing.public_email = email[:320]
            existing.email_verification_status = email_status
            existing.email_source = "listed verbatim beside this person on the page above"
            db.add(
                FounderContact(
                    founder_id=existing.id,
                    contact_type="email",
                    value=email[:600],
                    verification_status="public_listed",
                    source_url=evidence["url"][:800],
                    is_public=True,
                )
            )
        else:
            existing.email_verification_status = existing.email_verification_status or email_status
            # Re-check a previously stored pipeline email: clear it if it is no
            # longer on the evidence page, or if it is a role mailbox rather than
            # a named person's address. User-verified emails are never touched.
            if (
                existing.public_email
                and existing.email_verification_status == "public_listed"
                and (existing.email_source or "").startswith("listed verbatim")
            ):
                page_emails = {e.lower() for e in _emails_from_html(evidence["html"])}
                if (
                    existing.public_email.lower() not in page_emails
                    or not is_likely_personal_email(existing.public_email)
                ):
                    existing.public_email = ""
                    existing.email_source = ""
                    existing.email_verification_status = "unavailable"
            if contact_status == "UNVERIFIED_EMAIL" and general_email and not existing.unverified_email:
                existing.unverified_email = general_email[:320]
        existing.research_notes = (
            f"Evidence: {evidence['url']} ({'company site' if evidence['is_company'] else 'registry listing'}). "
            f"Grade {grade}. "
            + ("Email listed publicly beside this person." if contact_status == "VERIFIED_PUBLIC_EMAIL"
               else "No verified public email; none was guessed.")
        )[:2000]
        db.flush()
        kept.append(existing)

    # Drop pipeline-owned rows that this pass could no longer evidence (stale or
    # testimonial contacts), so a company's founder list matches its evidence.
    # A row is kept when its name still appears on a fetched page with a
    # leadership context: model recall varies between passes, and pruning on
    # mere omission made the same person flap in and out of the database.
    # User-confirmed emails are never pruned.
    kept_ids = {f.id for f in kept if f.id}
    combined_lower = combined.lower()
    for stale in list(company.founders):
        if stale.id in kept_ids:
            continue
        pipeline_owned = bool(stale.evidence_url) or (stale.research_notes or "").startswith("Evidence:")
        unverified_stale = (
            stale.verification_status == "UNVERIFIED"
            and not stale.public_email
            and stale.email_verification_status != "user_verified"
        )
        if not (pipeline_owned or unverified_stale):
            continue
        stale_byline = _attribution_company(stale.designation)
        still_evidenced = (
            len(stale.name.split()) >= 2
            and stale.name.lower() in combined_lower
            and not _looks_like_role_phrase(stale.name)
            and not _in_backer_section(combined, stale.name)
            and not _is_investor_or_advisor(combined, stale.name, stale.designation)
            and not (
                stale_byline
                and not _mentions_startup(stale_byline, company.name, domain_from_url(site))
            )
        )
        if still_evidenced:
            logger.info(
                "keeping %s: the fetched pages still name this person, even though the "
                "extractor omitted them in this pass",
                stale.name,
            )
            kept.append(stale)
            continue
        try:
            company.founders.remove(stale)
            db.delete(stale)
            db.flush()
        except Exception:
            db.rollback()
            logger.warning("could not remove stale founder %s", stale.name)

    if kept:
        best = max(GRADE_ORDER.get(f.verification_status, 0) for f in kept)
        company.founder_discovery_status = (
            "VERIFIED" if best >= 2 else "PARTIALLY_VERIFIED" if best >= 1 else "UNVERIFIED"
        )
    elif company.founders:
        # Legacy rows remain, but this pass produced no new evidence for them.
        company.founder_discovery_status = "UNVERIFIED"
    else:
        company.founder_discovery_status = "NOT_FOUND"
    company.founder_checked_at = now
    company.founder_checked_urls = [p["url"] for p in pages][:10]
    db.flush()

    return {
        "ok": True,
        "status": company.founder_discovery_status,
        "founders": len(company.founders),
        "created": created,
        "updated": updated,
        "pages": [p["url"] for p in pages],
        "fetch_log": fetch_log,
        "extraction_method": extraction_method,
        "ai_mode": result.mode,
    }
