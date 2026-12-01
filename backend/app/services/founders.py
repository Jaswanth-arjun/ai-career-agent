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

import html as html_lib
import logging
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Founder, FounderContact, Job, StartupCompany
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
    (3, r"\bcto\b|\bchief technology\b|\bchief technical\b|\bcoo\b|\bchief operating\b|"
        r"\bcfo\b|\bchief financial\b|\bcpo\b|\bchief product\b|\bcmo\b|\bchief marketing\b|"
        r"\bcro\b|\bchief revenue\b|\bchief information\b|\bchief data\b|"
        r"\bchief scientific\b|\bchief medical\b|\bchief human resources\b|\bchro\b|"
        r"\bchief people\b|\bpresident\b|\bmanaging director\b|\bgeneral counsel\b|"
        r"\bgeschäftsführer(in)?\b|\bgeschaeftsfuehrer(in)?\b"),
    (4, r"\bchief\b|\bvp\b|\bvice president\b|\bhead of\b|\bdirector\b|"
        r"\bengineering manager\b|\bchair(?:man|woman|person)?\b|\bowner\b"),
    (5, r"\bhiring manager\b|\btalent\b|\brecruit\w*\b|\bpeople ops\b"),
    (9, r"\b(engineer|developer|designer|product manager|marketing|sales|analyst|scientist)\b"),
]

TARGET_PAGES = [
    "",
    "/about/leadership",
    "/company/leadership",
    "/leadership",
    "/leadership-team",
    "/team",
    "/about/team",
    "/company/team",
    "/our-team",
    "/people",
    "/about/people",
    "/about",
    "/company",
    "/company/about",
    "/about-us",
    "/management",
    "/company/management",
    "/founders",
    "/contact",
    "/contact-us",
    "/contact/",
    "/about/contact",
    "/company/contact",
    "/kontakt",
    "/support",
    # Legal/imprint pages are where EU companies must publish a reachable
    # address (German Impressum, French mentions légales, Spanish aviso legal).
    "/impressum",
    "/imprint",
    "/legal-notice",
    "/legal/imprint",
    "/legal/impressum",
    "/mentions-legales",
    "/aviso-legal",
    "/careers",
]
MAX_PAGES = 16

LEADERSHIP_HINTS = re.compile(
    r"\b(co[- ]?founder|founder|ceo|cto|coo|cpo|cfo|chief|vp\b|head of|engineering manager|"
    r"hiring manager|recruiter|talent|people ops|tech lead|director|owner|president|"
    r"managing director|geschäftsführer(in)?|geschaeftsfuehrer(in)?)\b",
    re.IGNORECASE,
)

# Addresses people publish that are reachable but must never be used as a
# founder's personal contact.
_UNUSABLE_EMAIL_LOCALS = {
    "noreply", "no-reply", "donotreply", "do-not-reply", "bounce", "bounces",
    "unsubscribe", "abuse", "security", "postmaster", "webmaster", "privacy",
    "datenschutz", "legal", "impressum", "hostmaster", "u003", "your", "youremail",
    "email", "name", "username", "user", "test", "example", "sentry",
}
_UNUSABLE_EMAIL_DOMAINS = {
    "example.com", "example.org", "example.net", "domain.com", "email.com",
    "yourdomain.com", "sentry.io", "sentry-next.wixpress.com", "wixpress.com",
    "squarespace.com", "wordpress.com", "godaddy.com", "cloudflare.com",
    "sentry.wixpress.com", "mysite.com", "site.com",
}
_SENTRY_LOCAL_RE = re.compile(r"^(?:[0-9a-f]{6,}|u00[0-9a-f]+|uuid)", re.IGNORECASE)

# Preferred local parts when a company publishes several addresses.
_GENERAL_EMAIL_PRIORITY = [
    "hello", "hi", "contact", "info", "kontakt", "team", "office", "mail",
    "enquiries", "inquiries", "general", "support", "careers", "jobs", "hr",
    "recruiting", "talent", "founders", "founder", "press", "media", "sales",
]


def _is_usable_contact_email(email: str) -> bool:
    """Reject placeholders, asset filenames and uncontactable mailboxes."""
    value = (email or "").strip().lower()
    if not EMAIL_RE.fullmatch(value):
        return False
    local, _, domain = value.partition("@")
    if not local or not domain or "." not in domain:
        return False
    if domain in _UNUSABLE_EMAIL_DOMAINS or local in _UNUSABLE_EMAIL_LOCALS:
        return False
    if _SENTRY_LOCAL_RE.match(local):
        return False
    if value.endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")):
        return False
    return True


def _matches_company_mail_domain(email: str, company: StartupCompany) -> bool:
    """True when a published address belongs to this company's brand.

    Sites sometimes carry addresses for other domains (vendors, typos).
    Sending there would reach the wrong company, so the general mailbox must
    sit on the site's own domain or name the company in its domain.
    """
    mail_domain = (email or "").rsplit("@", 1)[-1].lower()
    if not mail_domain:
        return False
    site_domain = (company.domain or domain_from_url(company.website or "")).lower()
    if site_domain and (
        mail_domain == site_domain or mail_domain.endswith("." + site_domain)
    ):
        return True
    flat = re.sub(r"[^a-z0-9]", "", mail_domain)
    tokens = [
        t for t in re.split(r"[^a-z0-9]+", (company.name or "").lower())
        if len(t) >= 4 and t not in GENERIC_COMPANY_TOKENS
    ]
    return any(t in flat for t in tokens)


def _general_email_rank(email: str) -> int:
    local = (email or "").split("@")[0].lower()
    try:
        return _GENERAL_EMAIL_PRIORITY.index(local)
    except ValueError:
        return len(_GENERAL_EMAIL_PRIORITY)

NON_NAME_PHRASES = {
    "active founders", "active founder", "former founders", "former founder",
    "meet our founders", "our founders", "our team", "the team", "leadership",
    "company launches", "meet the team", "our people",
    "open source", "open module", "customer engineers", "backed by builder",
    "our customers", "customer stories", "leadership team", "executive team",
    "management team", "board of directors", "advisory board", "our investors",
    "our partners", "the founders", "founding team", "core team", "team size",
    "san francisco", "new york", "united states", "contact us", "read more",
    "view careers", "get in touch", "privacy policy", "terms of use",
    "latest news", "newsroom", "press releases", "our blog", "all news",
}

# Words too generic to prove two company names are the same company.
GENERIC_COMPANY_TOKENS = {
    "the", "and", "of", "for", "com", "io", "ai", "co", "org", "net", "www",
    "inc", "llc", "ltd", "limited", "corp", "corporation", "company", "group",
    "services", "solutions", "systems", "technologies", "technology", "labs",
    "laboratories", "insurance", "capital", "partners", "ventures", "holdings",
    "software", "data", "cloud", "health", "healthcare", "energy", "power",
    "space", "defense", "robotics", "media", "digital", "global", "international",
    "industries", "enterprises", "consulting", "ventures", "fund", "management",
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
    index = _find_name_index(text, name)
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


_PARTICLES = {
    "van", "von", "der", "den", "da", "de", "del", "della", "di", "du", "la",
    "le", "bin", "al", "el", "y", "dos", "das", "ter", "ten",
}


def _clean_person_name(name: str) -> str:
    """Normalise an extracted name without changing the person's identity.

    Decodes HTML entities, removes a quoted nickname that sits between the first
    and last name (``Siping “Spin” Wang`` -> ``Siping Wang``), and strips the
    punctuation that line-wrapped pages leave behind.
    """
    cleaned = html_lib.unescape(str(name or ""))
    cleaned = unicodedata.normalize("NFKC", cleaned)
    cleaned = cleaned.replace("\ufffd", " ").replace("\u200b", "")
    cleaned = re.sub(
        r"\s+[\"“”'‘’(]\s*[^\"“”'‘’()]{1,30}?\s*[\"“”'‘’)]\s*", " ", cleaned
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t\n,;:-–—|/")
    return cleaned.strip()


def _name_tokens(value: str) -> list[str]:
    return [t for t in re.findall(r"[^\W_]+", value or "", re.UNICODE) if t]


def _fold(value: str) -> str:
    """Lowercase and remove diacritics for matching (Andreï == Andrei)."""
    decomposed = unicodedata.normalize("NFKD", value or "")
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def _name_key(name: str) -> str:
    """Stable accent-insensitive database key for a person's name."""
    folded = unicodedata.normalize("NFKD", _clean_person_name(name)).encode(
        "ascii", "ignore"
    ).decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", folded.lower()).strip()


def _find_name_index(text: str, name: str) -> int:
    """Character index of ``name`` in ``text``, tolerant of nicknames/initials.

    Matching is token-based so HTML encoding, curly quotes, accents and an
    optional quoted nickname between the first and last name do not hide a real
    person. At most two extra tokens may sit between the name's tokens.
    """
    if not text or not name:
        return -1
    tokens = [_fold(t) for t in _name_tokens(_clean_person_name(name))]
    if len(tokens) < 2:
        return -1
    matches = list(re.finditer(r"[^\W_]+", text, re.UNICODE))
    lowered = [_fold(m.group(0)) for m in matches]
    for index, token in enumerate(lowered):
        if token != tokens[0]:
            continue
        cursor = index + 1
        matched = 1
        extra = 0
        while matched < len(tokens) and cursor < len(lowered):
            if lowered[cursor] == tokens[matched]:
                matched += 1
                cursor += 1
            elif extra < 2:
                extra += 1
                cursor += 1
            else:
                break
        if matched == len(tokens):
            return matches[index].start()
    return -1


def _name_in_text(text: str, name: str) -> bool:
    return _find_name_index(text, name) >= 0


def _in_backer_section(text: str, name: str, window: int = 1500) -> bool:
    """True when the nearest section heading before ``name`` is a backer section.

    Scans backwards from the name for the closest "advisors/investors/backed by"
    heading and the closest "leadership/team" heading. If the backer heading is
    closer, the person is part of an advisory/investor list — the page structure
    that made an advisor look like a founder.
    """
    index = _find_name_index(text, name)
    if index < 0:
        return False
    prefix = (text or "")[max(0, index - window) : index]
    backer_pos = max((m.start() for m in BACKER_SECTION_RE.finditer(prefix)), default=None)
    team_pos = max((m.start() for m in TEAM_SECTION_RE.finditer(prefix)), default=None)
    if backer_pos is None:
        return False
    return team_pos is None or backer_pos > team_pos


HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


def _in_backer_section_html(raw_html: str, name: str) -> bool | None:
    """Section check that uses real headings, not a stray "Advisor" bio line.

    Returns ``None`` when the page has no usable heading before the name, so the
    caller can fall back to the text heuristic. This is what keeps a co-founder
    listed after an advisor's bio from being mistaken for an advisor.
    """
    if not raw_html or not name:
        return None
    block = _person_block_html(raw_html, name)
    if block is None:
        return None
    heading = block.find_previous(list(HEADING_TAGS))
    while heading is not None:
        text = heading.get_text(" ", strip=True)
        if BACKER_SECTION_RE.search(text):
            return True
        if TEAM_SECTION_RE.search(text):
            return False
        heading = heading.find_previous(list(HEADING_TAGS))
    return None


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
    """Reject section headings, role phrases and marketing copy as people."""
    cleaned = _clean_person_name(name)
    if not cleaned or cleaned.lower() in NON_NAME_PHRASES:
        return False
    words = cleaned.split()
    if not 2 <= len(words) <= 5:
        return False
    if re.search(r"[@/\\|:;&=<>\[\]{}]|\d", cleaned):
        return False
    if not all(re.search(r"[^\W\d_]", word, re.UNICODE) for word in words):
        return False
    # A leading article means a sentence fragment ("The GTM Co-Founder helps…").
    leading = words[0].strip(".,'’").lower()
    if leading in {"the", "a", "an", "our", "your", "my", "their", "this", "that"}:
        return False
    if _looks_like_role_phrase(cleaned):
        return False
    blocked = {
        "founders", "founder", "team", "leadership", "family", "people", "board",
        "careers", "contact", "privacy", "terms", "size", "launches", "story",
        "news", "press", "blog", "resources", "apply",
    }
    if any(word.strip(".,'’").lower() in blocked for word in words):
        return False
    for word in words:
        core = word.strip(".,'’-")
        if not core:
            return False
        if core.lower() in _PARTICLES or core.isupper() or core[0].isupper():
            continue
        if len(core) == 1 and core.isalpha():
            continue
        return False
    return True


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
        visible = anchor.get_text(" ", strip=True).lower()
        href_raw = anchor.get("href", "").lower()
        combined = f"{visible} {href_raw}"
        # Press/news/blog/careers pages are not team pages: they contain
        # third-party quotes and are handled separately as supplementary sources.
        if re.search(r"\b(press|news|newsroom|blog|media|careers|jobs|privacy|terms|login)\b", combined):
            continue
        if not re.search(
            r"\b(about|team|company|people|leadership|founders?|our story|who we are|contact|"
            r"imprint|impressum|legal|kontakt|support|mentions légales)\b",
            visible,
        ) and not re.search(
            r"/(about|team|people|leadership|founders|company|our-team|who-we-are|contact|"
            r"imprint|impressum|legal|legal-notice|kontakt|support|mentions-legales|aviso-legal)(/|$)",
            href_raw,
        ):
            continue
        href = urljoin(base_url, anchor["href"])
        if not href.startswith("http") or domain_from_url(href) != base_domain:
            continue
        if href not in found:
            found.append(href)
        if len(found) >= 6:
            break
    return found


JSONLD_BLOCK_RE = re.compile(
    r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.I | re.S
)


def _emails_from_job_postings(db: Session, company: StartupCompany) -> list[tuple[str, str]]:
    """Company-branded addresses published inside the company's own postings."""
    rows = db.execute(
        select(Job.job_description, Job.application_url, Job.source_url)
        .where(Job.startup_id == company.id, Job.job_description != "")
        .order_by(Job.posted_at.desc().nullslast())
        .limit(10)
    ).all()
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for description, application_url, source_url in rows:
        url = application_url or source_url
        for candidate in extract_emails(description or ""):
            if candidate in seen or not _is_usable_contact_email(candidate):
                continue
            if is_likely_personal_email(candidate):
                continue
            if not _matches_company_mail_domain(candidate, company):
                continue
            seen.add(candidate)
            pairs.append((candidate, url or ""))
    return pairs


def _emails_from_html(raw_html: str) -> list[str]:
    if not raw_html:
        return []
    raw_html = html_lib.unescape(raw_html)
    mailto = re.findall(r"mailto:([^\"'?>\s]+)", raw_html, re.I)
    decoded = []
    for value in mailto:
        cleaned = value.strip().lower().rstrip(".")
        if EMAIL_RE.fullmatch(cleaned):
            decoded.append(cleaned)
    decoded.extend(extract_emails(strip_html(raw_html)))
    # schema.org Organization/Person blocks publish the only address some sites
    # show (Lemon.io keeps support@lemon.io only in its JSON-LD), and <script>
    # content is removed by strip_html.
    for block in JSONLD_BLOCK_RE.findall(raw_html):
        decoded.extend(extract_emails(block))
    # Meta descriptions, data attributes and inline JSON carry addresses that
    # strip_html drops ("email us at info@..." in og:description, for example).
    decoded.extend(extract_emails(raw_html))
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


def _is_news_url(url: str) -> bool:
    return bool(
        re.search(r"(news|newsroom|press|blog|media|announcements?|stories)", url or "", re.I)
    )


def _page_kind(url: str) -> str:
    lowered = (url or "").lower()
    # A registry URL contains "companies", so it must be classified before the
    # generic "company" team-page pattern.
    if "ycombinator.com/companies/" in lowered:
        return "registry"
    if re.search(r"(team|people|leadership|founders?|about|company)", lowered):
        return "team"
    if _is_contact_url(url):
        return "contact"
    return "homepage"


def heuristic_people(text: str, emails: list[str]) -> list[dict]:
    people: list[dict] = []
    seen: set[str] = set()
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    role_re = re.compile(
        r"\b(co[- ]?founder|founder|ceo|cto|coo|cpo|cfo|cmo|cro|chro|chief [a-z ]+|"
        r"president|vp [a-z ]+|vice president|head of [a-z ]+|managing director|"
        r"geschäftsführer(?:in)?|geschaeftsfuehrer(?:in)?|"
        r"engineering manager|hiring manager|recruiter|talent [a-z ]*|director [a-z ]*|"
        r"chair(?:man|woman|person)?|owner|general counsel)\b",
        re.IGNORECASE,
    )

    def _add(name: str, designation: str) -> None:
        name = _clean_person_name(name)
        designation = re.sub(r"\s+", " ", designation or "").strip(" ,;:-–—|")
        if not name or not designation or len(designation) > 160:
            return
        if not is_person_name(name):
            return
        key = name.lower()
        if key in seen:
            return
        seen.add(key)
        people.append(
            {
                "name": name[:120],
                "designation": designation[:160],
                "public_email": "",
                "profile_url": "",
                "byline_company": _attribution_company(designation),
            }
        )

    # Legal pages name every director on one line, separated by commas:
    #   "Vertreten durch die Geschäftsführer: Jakob Bodenmüller, Yukio Iwamoto"
    # That is still a verbatim, evidence-backed list of the company's leaders.
    group_re = re.compile(
        r"^.{0,120}?\b(geschäftsführer(?:in)?|geschaeftsfuehrer(?:in)?|managing directors?|"
        r"co[- ]?founders?|founders?)\b[^:]{0,40}:\s*(.+)$",
        re.IGNORECASE,
    )

    def _add_group(line: str) -> bool:
        match = group_re.match(line)
        if not match:
            return False
        role = match.group(1).strip()
        added = False
        for part in re.split(r",|;|/|\bund\b|\band\b|&", match.group(2)):
            candidate = _clean_person_name(
                re.split(r"\b(?:Anschrift|Adresse|Firmensitz|Registergericht|Postanschrift)\b", part)[0]
            )
            if is_person_name(candidate):
                _add(candidate, role)
                added = True
        return added

    for i, line in enumerate(lines[:3000]):
        if len(line) > 200:
            continue
        if group_re.match(line) and _add_group(line):
            continue
        if role_re.search(line):
            # "Name — Role", "Name, Role", "Name | Role"
            m = re.match(r"^(.{2,80}?)\s*[,–—|]\s*(.+)$", line)
            if m and is_person_name(m.group(1)) and is_leadership_designation(m.group(2)):
                _add(m.group(1), m.group(2))
                continue
            # "Role — Name"
            m = re.search(r"^(.{2,80}?)\s*[—–]\s*([^\W\d_][\w.'’\-]*(?:\s+[^\W\d_][\w.'’\-]*){1,4})\s*$", line)
            if m and is_leadership_designation(m.group(1)) and is_person_name(m.group(2)):
                _add(m.group(2), m.group(1))
                continue
            # A name on the line above the role is the common card layout.
            if i > 0 and is_person_name(lines[i - 1]):
                _add(lines[i - 1], line)
                continue
            # A name on the line below the role is used by some bio grids.
            if i + 1 < len(lines) and is_person_name(lines[i + 1]):
                _add(lines[i + 1], line)
                continue

    for email in emails:
        if not is_likely_personal_email(email):
            continue
        local = email.split("@")[0].lower()
        for person in people:
            tokens = [t.lower() for t in _name_tokens(person["name"])]
            if not tokens:
                continue
            first, last = tokens[0], tokens[-1]
            if first and first in local and (last[:3] in local or local == first):
                person["public_email"] = email
                break
    return people[:20]


ROLE_HINT_RE = re.compile(
    r"\b(founder|co-?founder|ceo|cto|coo|cfo|president|owner|partner|engineer|"
    r"director|manager|officer|head|lead|chief|chair|board)\b",
    re.IGNORECASE,
)

# A comma after a role often names a department, not a company:
# "Chief Engineer, Platforms" / "Chief Engineer, Wind Turbines".
ROLE_DESCRIPTOR_WORDS = {
    "platform", "platforms", "engineering", "operations", "product", "products",
    "technology", "technologies", "research", "sales", "marketing", "finance",
    "people", "growth", "design", "software", "hardware", "data", "security",
    "legal", "strategy", "development", "revenue", "clinical", "medical",
    "science", "sciences", "talent", "infrastructure", "manufacturing",
    "supply", "chain", "turbines", "turbine", "systems", "services",
    "customers", "customer", "success", "commercial", "business", "corporate",
    "wind", "field", "cloud", "energy", "power", "nuclear", "space", "defense",
    "board", "member", "trustee", "advisory",
}


def _is_role_descriptor(segment: str) -> bool:
    words = [w for w in re.split(r"[^A-Za-z]+", segment or "") if w]
    return bool(words) and all(w.lower() in ROLE_DESCRIPTOR_WORDS for w in words)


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
    if match and not ROLE_HINT_RE.search(match.group(1)) and not _is_role_descriptor(match.group(1)):
        return match.group(1).strip()[:120]
    return ""


def _company_tokens(value: str) -> set[str]:
    return {
        token
        for token in re.split(r"[^a-z0-9]+", (value or "").lower())
        if len(token) > 2 and token not in GENERIC_COMPANY_TOKENS
    }


def _mentions_startup(text: str, company_name: str, domain: str) -> bool:
    """Does a byline company match the startup being researched?

    Generic industry/legal words ("Insurance", "Technologies", a TLD) are not
    enough: "Caitlin Morgan Insurance Services" is a customer of AI Insurance,
    not the same company. A match needs a distinctive token or an exact name.
    """
    tokens = _company_tokens(text)
    own = _company_tokens(company_name) | _company_tokens(domain)
    if tokens and own and tokens & own:
        return True
    normalized = re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()
    own_normalized = re.sub(
        r"[^a-z0-9]+", " ", f"{company_name or ''} {domain or ''}".lower()
    ).strip()
    if not tokens or not own:
        return bool(normalized) and (
            normalized in own_normalized or own_normalized in normalized
        )
    compact = " ".join(sorted(tokens))
    joined = " ".join(sorted(own))
    return compact in joined or joined in compact


def _name_is_testimonial_for_other_company(
    text: str, name: str, company_name: str, site: str
) -> bool:
    """True when the name's own byline names a different company.

    This is the positive evidence used to prune a stored testimonial; mere
    absence of the name is never enough.
    """
    index = _find_name_index(text, name)
    if index < 0:
        return False
    tail = (text or "")[index + len(name) : index + len(name) + 180]
    for line in tail.split("\n")[:3]:
        byline = _attribution_company(line.strip())
        if byline and not _mentions_startup(byline, company_name, domain_from_url(site)):
            return True
    return False


def _excerpt(text: str, name: str, radius: int = 200) -> str:
    """The text around a name, kept as evidence (never paraphrased)."""
    index = _find_name_index(text, name)
    if index < 0:
        return ""
    start = max(0, index - radius)
    end = min(len(text), index + len(name) + radius)
    return normalize_whitespace(text[start:end])[:600]


_ROLE_TERM_ALIASES = {
    "ceo": ("ceo", "chief executive"),
    "cto": ("cto", "chief technology", "chief technical"),
    "coo": ("coo", "chief operating"),
    "cfo": ("cfo", "chief financial"),
    "cpo": ("cpo", "chief product"),
    "cmo": ("cmo", "chief marketing"),
    "cro": ("cro", "chief revenue"),
    "chro": ("chro", "chief human resources", "chief people"),
    "vp": ("vp", "vice president"),
}


def _role_terms(designation: str) -> list[str]:
    """Expand C-level abbreviations so 'CEO' matches 'Chief Executive Officer'."""
    text = (designation or "").lower()
    terms = {w for w in re.split(r"[^a-z]+", text) if len(w) > 2}
    for alias, expansions in _ROLE_TERM_ALIASES.items():
        if re.search(rf"\b{alias}\b", text):
            terms.update(expansions)
    return sorted(terms)


def _role_is_adjacent(text: str, name: str, designation: str, window: int = 260) -> bool:
    """True when the role phrase appears near the name, not elsewhere on the page."""
    index = _find_name_index(text, name)
    if index < 0:
        return False
    local = (text or "")[max(0, index - window) : index + len(name) + window].lower()
    return any(term in local for term in _role_terms(designation))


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
            if _find_name_index(text, name) < 0:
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


def _person_block_html(raw_html: str, name: str):
    """Smallest HTML container that holds this person's name and a role.

    Contact details are only accepted from this block, so a company-wide address
    elsewhere on the page is never presented as a person's verified email.
    """
    if not raw_html or not name:
        return None
    try:
        soup = BeautifulSoup(raw_html, "lxml")
    except Exception:
        return None
    for element in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "span", "li", "a"]):
        text = element.get_text(" ", strip=True)
        if not text or _find_name_index(text, name) < 0:
            continue
        node = element
        for _ in range(5):
            parent = node.parent
            if parent is None or getattr(parent, "name", None) in {"body", "html", "[document]"}:
                break
            block_text = parent.get_text(" ", strip=True)
            if (
                _find_name_index(block_text, name) >= 0
                and LEADERSHIP_HINTS.search(block_text)
                and len(block_text) <= 1200
            ):
                return parent
            node = parent
        return element
    return None


def _email_belongs_to_person(email: str, name: str) -> bool:
    """True only when the mailbox local part plausibly names this person."""
    tokens = [t.lower() for t in _name_tokens(name)]
    if len(tokens) < 2:
        return False
    local = (email or "").split("@")[0].lower()
    first, last = tokens[0], tokens[-1]
    return bool(first) and first in local and (last[:3] in local or local == first)


def _email_matches_surname(email: str, name: str) -> bool:
    """True when the mailbox contains this person's surname.

    Imprint and card layouts often publish ``m.mustermann@`` or
    ``mustermann@`` without the first name. Used only for an address found
    inside the person's own block, never for a page-wide address.
    """
    tokens = [t.lower() for t in _name_tokens(name)]
    if len(tokens) < 2:
        return False
    local = re.sub(r"[^a-z]", "", (email or "").split("@")[0].lower())
    surname = re.sub(r"[^a-z]", "", tokens[-1])
    return len(surname) >= 4 and surname in local


def _person_contacts(raw_html: str, name: str) -> tuple[str, str]:
    """Public email and profile link found inside this person's own page block.

    If the block has no address, a page-wide address is accepted only when its
    local part names this person (``jane.doe@`` for Jane Doe). A role mailbox or
    another person's address is never attributed.
    """
    block = _person_block_html(raw_html, name)
    block_html = str(block) if block is not None else ""
    email = ""
    for candidate in _emails_from_html(block_html):
        if not _is_usable_contact_email(candidate):
            continue
        if is_likely_personal_email(candidate) and (
            _email_belongs_to_person(candidate, name) or _email_matches_surname(candidate, name)
        ):
            email = candidate
            break
    if not email:
        for candidate in _emails_from_html(raw_html):
            if not _is_usable_contact_email(candidate):
                continue
            if is_likely_personal_email(candidate) and _email_belongs_to_person(candidate, name):
                email = candidate
                break
    profile = _profile_url_from_html(block_html, name) or _profile_url_from_html(raw_html, name)
    return email, profile


def _email_across_pages(pages: list[dict], name: str, evidence_url: str) -> tuple[str, str]:
    """A published address for this person on any fetched page.

    Team cards often omit the address while the registry page (YC) or another
    company page publishes it in a founder description. The identity-evidence
    page is checked first, then registries, then the rest of the fetched pages.
    A page is only consulted when it also names the person, and
    ``_person_contacts`` still requires the mailbox to match their first name
    (or first + surname), so a shared role mailbox or a colleague's address is
    never attributed. Returns ``(email, source_url)``.
    """
    ordered = sorted(
        pages,
        key=lambda page: (
            0 if page.get("url") == evidence_url else 1,
            0 if page.get("kind") == "registry" else 1,
        ),
    )
    for page in ordered:
        if not _name_in_text(page.get("text") or "", name):
            continue
        email, _ = _person_contacts(page.get("html") or "", name)
        if email and is_likely_personal_email(email) and _is_usable_contact_email(email):
            return email, page.get("url") or ""
    return "", ""


FOUNDER_DESIGNATION_RE = re.compile(r"\b(co[- ]?founder|founder)\b", re.IGNORECASE)
_CHIEF_EXEC_RE = re.compile(r"\b(ceo|chief executive)\b", re.IGNORECASE)
_GENERIC_DESIGNATION_RE = re.compile(
    r"^(?:(?:founder|executive|leadership|management)\s*(?:/\s*|;\s*)?)+$",
    re.IGNORECASE,
)
_EXEC_DESIGNATION_RE = re.compile(
    r"\b(ceo|cto|coo|cfo|cpo|cmo|cro|chro|chief|president|vp|vice president|"
    r"head of|director|managing director|general counsel|chair(?:man|woman|person)?)\b",
    re.IGNORECASE,
)


def _is_backer_only_designation(designation: str) -> bool:
    """Advisor/investor/board wording with no founder or executive role."""
    return bool(NON_FOUNDER_ROLE_RE.search(designation or "")) and not (
        FOUNDER_DESIGNATION_RE.search(designation or "")
        or _EXEC_DESIGNATION_RE.search(designation or "")
    )


def _designation_mentions_same_exec(left: str, right: str) -> bool:
    return bool(_CHIEF_EXEC_RE.search(left or "")) and bool(_CHIEF_EXEC_RE.search(right or ""))


def _designation_has_second_person(designation: str) -> bool:
    """True when a role line accidentally contains another person's name.

    ``"and Jane Doe, CTO"`` and ``"and Rémi Bouteiller · AICE co-founders"`` are
    merged lines, not one person's title. Role phrases such as
    ``"Founder and Chief Engineer"`` are not flagged.
    """
    text = designation or ""
    for match in re.finditer(
        r"\band\s+([^\W\d_][\w'’\-]+(?:\s+[^\W\d_][\w'’\-]+)+)", text, re.UNICODE
    ):
        candidate = match.group(1)
        if _looks_like_role_phrase(candidate):
            continue
        words = [w.lower() for w in re.split(r"[^A-Za-z]+", candidate) if w]
        if words and all(w in ROLE_DESCRIPTOR_WORDS for w in words):
            continue
        return True
    return False


def _designation_is_incomplete(designation: str) -> bool:
    words = re.findall(r"[A-Za-z]+", designation or "")
    if not words:
        return True
    return words[-1].lower() in {
        "of", "and", "for", "the", "a", "an", "with", "in", "at", "to", "on",
    }


def _role_line_near_name(text: str, name: str) -> str:
    """The first complete leadership line immediately after ``name``."""
    index = _find_name_index(text, name)
    if index < 0:
        return ""
    tail = (text or "")[index + len(name) : index + len(name) + 220]
    for line in tail.split("\n")[:5]:
        line = line.strip(" \t,;:-–—|")
        if not 2 <= len(line) <= 100:
            continue
        if is_leadership_designation(line) and rank_designation(line) <= 7:
            if not _designation_is_incomplete(line):
                return line
    return ""


def _dedupe_designation(value: str) -> str:
    """Collapse repeated role segments produced by multiple extractors."""
    parts = [part.strip() for part in re.split(r"\s*;\s*", value or "") if part.strip()]
    kept: list[str] = []
    for part in parts:
        lowered = part.lower()
        if any(lowered in existing.lower() for existing in kept):
            continue
        if _CHIEF_EXEC_RE.search(part) and any(_CHIEF_EXEC_RE.search(existing) for existing in kept):
            continue
        kept = [existing for existing in kept if existing.lower() not in lowered]
        kept.append(part)
    return "; ".join(kept)[:160]


def _merge_candidate(base: dict, extra: dict) -> dict:
    """Merge two mentions of the same person without losing a founder role.

    A company About page often gives an operating title ("Chief Engineer") while
    the registry says the same person is a "Founder". Keeping only the first
    extractor's title silently demotes a founder to leadership, so founder
    evidence wins and the operating title is retained alongside it.
    """
    left = str(base.get("designation") or "").strip()
    right = str(extra.get("designation") or "").strip()
    original_left = left
    if _designation_has_second_person(right):
        right = ""
    if _designation_has_second_person(left):
        left = ""
    base_founder = bool(FOUNDER_DESIGNATION_RE.search(left))
    extra_founder = bool(FOUNDER_DESIGNATION_RE.search(right))
    left_generic = bool(_GENERIC_DESIGNATION_RE.match(left))
    right_generic = bool(_GENERIC_DESIGNATION_RE.match(right))
    merged = left or right or original_left
    if right and left.lower() != right.lower():
        if left_generic and not right_generic:
            # A generic class label ("Founder / Executive") must not hide the
            # actual title from the company page or registry card.
            merged = f"Founder; {right}" if base_founder else right
        elif right_generic and not left_generic:
            merged = left
        elif extra_founder and not base_founder:
            if rank_designation(left) <= 7 and not _designation_mentions_same_exec(left, right):
                merged = f"{right}; {left}"
            else:
                merged = right
        elif base_founder and not extra_founder:
            if rank_designation(right) <= 7 and not _designation_mentions_same_exec(left, right):
                merged = f"{left}; {right}"
        elif _designation_is_incomplete(right) and not _designation_is_incomplete(left):
            merged = left
        elif len(right) > len(left):
            merged = right
    base["designation"] = _dedupe_designation(merged)
    methods: list[str] = []
    for source in (base.get("_method"), extra.get("_method")):
        for method in str(source or "").split("+"):
            if method and method not in methods:
                methods.append(method)
    base["_method"] = "+".join(methods)
    for key in ("profile_url", "public_email", "_registry_url", "_registry_profile_url"):
        if not base.get(key) and extra.get(key):
            base[key] = extra[key]
    return base


def _extract_yc_founders(raw_html: str) -> list[dict]:
    """Read YC's structured "Active Founders" cards.

    The registry page is a legitimate third-party source and lists every founder
    as a card. Parsing it deterministically means a single model-recall miss can
    no longer drop co-founders from the result.
    """
    if not raw_html or "/founders/" not in raw_html:
        return []
    try:
        soup = BeautifulSoup(raw_html, "lxml")
    except Exception:
        return []
    found: list[dict] = []
    seen: set[str] = set()
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        match = re.search(r"/founders/(\d+)-([a-z0-9\-]+)", href, re.IGNORECASE)
        if not match:
            continue
        person_id, slug = match.group(1), match.group(2)
        if person_id in seen:
            continue
        name = ""
        span = anchor.find("span")
        if span:
            name = span.get_text(" ", strip=True)
        if not name:
            image = anchor.find("img")
            if image and image.get("alt"):
                name = image["alt"]
        if not is_person_name(name):
            name = " ".join(part.capitalize() for part in slug.split("-") if part)
        if not is_person_name(name):
            continue
        # The card's first role line is the founder's own title.
        role = "Founder"
        node = anchor
        for _ in range(6):
            node = node.parent
            if node is None:
                break
            card_lines = [
                ln.strip()
                for ln in node.get_text("\n", strip=True).split("\n")
                if ln.strip()
            ]
            name_at = next(
                (i for i, ln in enumerate(card_lines) if _find_name_index(ln, name) >= 0),
                None,
            )
            if name_at is None:
                continue
            for line in card_lines[name_at + 1 : name_at + 4]:
                if len(line) <= 90 and is_leadership_designation(line):
                    role = line
                    break
            if role != "Founder":
                break
        seen.add(person_id)
        found.append(
            {
                "name": name[:120],
                "designation": role[:160],
                "public_email": "",
                "profile_url": f"https://www.ycombinator.com{href.split('?')[0]}"[:800],
                "_registry_profile_url": f"https://www.ycombinator.com{href.split('?')[0]}"[:800],
                "byline_company": "",
            }
        )
    return found[:12]


NEWS_LINK_RE = re.compile(
    r"\b(news|newsroom|press|media|blog|announcements?|updates|stories)\b", re.IGNORECASE
)


def _discover_supplementary_links(
    base_url: str, raw_html: str, limit: int = 2
) -> list[str]:
    """Company-owned newsroom/press links used when the main pages lack people."""
    if not raw_html:
        return []
    try:
        soup = BeautifulSoup(raw_html, "lxml")
    except Exception:
        return []
    base_domain = domain_from_url(base_url)
    found: list[str] = []
    for anchor in soup.find_all("a", href=True):
        label = f"{anchor.get_text(' ', strip=True)} {anchor.get('href', '')}"
        if not NEWS_LINK_RE.search(label):
            continue
        href = urljoin(base_url, anchor["href"])
        if not href.startswith("http") or domain_from_url(href) != base_domain:
            continue
        if re.search(r"(careers|jobs|contact|privacy|terms|login|signin)", href, re.I):
            continue
        if href not in found:
            found.append(href)
        if len(found) >= limit:
            break
    return found


def _has_leadership_signal(pages: list[dict]) -> bool:
    return any(
        LEADERSHIP_HINTS.search(page.get("text") or "")
        for page in pages
        if page.get("is_company") or page.get("kind") == "registry"
    )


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


def _merge_founder_rows(db: Session, company: StartupCompany, keep: Founder, other: Founder) -> None:
    """Move the useful fields from ``other`` into ``keep`` and delete ``other``."""
    keep.source_urls = list(
        dict.fromkeys([*(keep.source_urls or []), *(other.source_urls or [])])
    )[:8]
    for attr in (
        "public_email",
        "unverified_email",
        "public_profile_url",
        "contact_page_url",
        "contact_form_url",
        "evidence_url",
        "evidence_excerpt",
        "research_notes",
        "email_source",
    ):
        if not getattr(keep, attr, "") and getattr(other, attr, ""):
            setattr(keep, attr, getattr(other, attr))
    try:
        company.founders.remove(other)
        db.delete(other)
    except Exception:
        logger.warning("could not merge duplicate founder %s", other.name)
    db.flush()


def _merge_duplicate_founders(db: Session, company: StartupCompany, existing: Founder, key: str) -> Founder:
    """Merge accent/alias duplicates that share one accent-insensitive key.

    A legacy row may already store ``Andreï KLOCHKO`` while the registry supplies
    ``Andrei Klochko``. Updating one key to the other would violate the unique
    constraint, so the duplicates are collapsed first, keeping the row with the
    strongest company-site evidence.
    """
    group = [
        founder
        for founder in company.founders
        if founder is existing or _name_key(founder.name) == key
    ]
    if len(group) <= 1:
        return existing
    keep = max(
        group,
        key=lambda founder: (
            bool(founder.evidence_url and "ycombinator.com" not in founder.evidence_url),
            sum(1 for char in founder.name if ord(char) > 127),
            GRADE_ORDER.get(founder.verification_status, 0),
            len(founder.designation or ""),
        ),
    )
    for other in group:
        if other is not keep:
            _merge_founder_rows(db, company, keep, other)
    return keep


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

    # Companies discovered on job boards often have no website stored yet, and
    # their listing page links to the real site. Resolve it so founder/contact
    # discovery has a company site to read instead of giving up.
    if not site:
        try:
            from app.services.research import resolve_company_website

            resolved = resolve_company_website(company)
        except Exception:  # noqa: BLE001 - website resolution must not block discovery
            logger.warning("website resolution failed for %s", company.name, exc_info=True)
            resolved = ""
        resolved_domain = domain_from_url(resolved)
        if resolved and not _is_listing_domain(resolved_domain) and resolved_domain not in {"", "localhost"}:
            site = resolved.rstrip("/")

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
                # Large pages (800KB+) keep their footer address past 300KB.
                "html": raw_html[:1000000],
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

    # If the company's own site names no leaders, check its public newsroom /
    # press pages. Those are company-authored public sources, not guesses.
    supplementary_urls: list[str] = []
    if not _has_leadership_signal(pages):
        for url in _discover_supplementary_links(home_url, home_html, limit=2):
            if len(pages) >= MAX_PAGES:
                break
            if not url or url in seen:
                continue
            fetched = _fetch(url, "team")
            if not fetched:
                continue
            raw_html, final_url = fetched
            _add_page(url, raw_html, final_url)
            supplementary_urls.append(final_url)

    company.founder_fetch_log = fetch_log[-40:]

    if not pages:
        if company.founders:
            company.founder_discovery_status = company.founder_discovery_status or "UNVERIFIED"
        else:
            company.founder_discovery_status = "NOT_FOUND"
        company.founder_checked_at = now
        if not company.founders:
            company.founder_checked_urls = []
        company.founder_extraction_method = ""
        failures = sum(1 for entry in fetch_log if not entry["ok"])
        company.verification_notes = (
            (company.verification_notes or "")
            + f" Founder discovery: no company or registry page reachable ({failures}/{len(fetch_log)} fetches failed)."
            + (" Previously verified founders were retained." if company.founders else "")
        )[:2000]
        db.flush()
        return {
            "ok": False,
            "status": company.founder_discovery_status,
            "reason": "no pages reachable",
            "founders": len(company.founders),
            "pages": [],
            "fetch_log": fetch_log,
            "extraction_method": "",
            "diagnostics": {"stored_founders": [f.name for f in company.founders]},
        }

    # The fetched pages must actually belong to this company. A mis-resolved
    # website once made us list an ATS vendor's staff as a startup's founders.
    name_tokens = [t for t in re.split(r"[^a-z0-9]+", (company.name or "").lower()) if len(t) > 2]
    if name_tokens and not any(
        any(token in page["text"].lower() for token in name_tokens) for page in pages
    ):
        if company.founders:
            company.founder_discovery_status = company.founder_discovery_status or "UNVERIFIED"
        else:
            company.founder_discovery_status = "NOT_FOUND"
        company.founder_checked_at = now
        company.founder_checked_urls = [p["url"] for p in pages][:10]
        company.verification_notes = (
            (company.verification_notes or "")
            + f" Founder discovery: fetched pages never mention {company.name!r}; "
            "refusing to attribute people to this company."
            + (" Previously verified founders were retained." if company.founders else "")
        )[:2000]
        db.flush()
        return {
            "ok": False,
            "status": company.founder_discovery_status,
            "reason": "site does not mention the company",
            "founders": len(company.founders),
            "pages": [p["url"] for p in pages],
            "fetch_log": fetch_log,
            "extraction_method": "",
            "diagnostics": {"stored_founders": [f.name for f in company.founders]},
        }

    team_first = sorted(pages, key=lambda p: 0 if p["kind"] == "team" else 1 if p["kind"] == "homepage" else 2)
    combined = "\n".join(p["text"] for p in team_first)

    heuristic: dict = {"people": [], "general_contact_email": "", "careers_url": ""}
    for page in team_first:
        heuristic["people"].extend(heuristic_people(page["text"], _emails_from_html(page["html"])))

    provider = get_provider()
    result = provider.structured(
        system=FOUNDER_SYSTEM,
        user=founder_prompt(company.name, sanitize_external(combined, 16000), pages[0]["url"]),
        fallback=lambda: heuristic,
        temperature=0.1,
    )
    data = result.data if result.is_llm and result.data else heuristic
    extraction_method = result.mode or ("llm" if result.is_llm else "heuristic")
    company.founder_extraction_method = extraction_method
    llm_people = data.get("people") if isinstance(data.get("people"), list) else []

    # YC's registry card is a structured, public founder list. Parsing it
    # deterministically keeps co-founders that a single model pass can miss.
    registry_people: list[dict] = []
    for page in pages:
        if "ycombinator.com/companies/" not in page["url"]:
            continue
        page_people = _extract_yc_founders(page["html"])
        for person in page_people:
            person["_registry_url"] = page["url"]
        registry_people.extend(page_people)

    candidates: list[dict] = []
    by_name: dict[str, dict] = {}
    tagged_people = [
        *[("llm", person) for person in llm_people],
        *[("heuristic", person) for person in heuristic["people"]],
        *[("registry", person) for person in registry_people],
    ]
    for method, person in tagged_people:
        if not isinstance(person, dict):
            continue
        cleaned_name = _clean_person_name(str(person.get("name") or ""))
        key = _name_key(cleaned_name)
        if not key:
            continue
        person = dict(person)
        person["name"] = cleaned_name
        person["_method"] = method
        if key in by_name:
            _merge_candidate(by_name[key], person)
        else:
            by_name[key] = person
            candidates.append(person)

    contact_form_url = next(
        (p["url"] for p in pages if _has_contact_form(p["html"])), ""
    )
    contact_page_url = next((p["url"] for p in pages if _is_contact_url(p["url"])), "")
    # A company's own published address (contact/imprint pages). It is a real,
    # reachable mailbox, so it is stored as a *company* address — never as a
    # founder's personal email.
    general_pairs: list[tuple[str, str]] = []
    seen_general: set[str] = set()
    for page in pages:
        if not page["is_company"]:
            continue
        for candidate in _emails_from_html(page["html"]):
            if candidate in seen_general or not _is_usable_contact_email(candidate):
                continue
            if is_likely_personal_email(candidate):
                continue
            if not _matches_company_mail_domain(candidate, company):
                continue
            seen_general.add(candidate)
            general_pairs.append((candidate, page["url"]))
    # Some startups publish a mailbox only inside their job postings
    # ("send your CV to jobs@...") and never on the site itself.
    if not general_pairs:
        general_pairs = _emails_from_job_postings(db, company)

    general_email, general_email_source = "", ""
    if general_pairs:
        general_email, general_email_source = min(
            general_pairs, key=lambda pair: (_general_email_rank(pair[0]), len(pair[0]))
        )
        if general_email and (
            not company.public_email
            or (
                not _matches_company_mail_domain(company.public_email, company)
                and _matches_company_mail_domain(general_email, company)
            )
        ):
            company.public_email = general_email[:320]
            company.email_source = general_email_source[:300]

    created = 0
    updated = 0
    kept: list[Founder] = []
    skipped_candidates: list[dict] = []
    # Re-parsing a page's HTML for every stored founder is expensive on large
    # team pages; cache the addresses found per page for re-verification.
    page_email_cache: dict[str, set[str]] = {}
    for person in candidates[:20]:
        name = sanitize_external(_clean_person_name(str(person.get("name") or "")), 120).strip()
        designation = sanitize_external(str(person.get("designation") or ""), 200).strip()

        def _skip(reason: str) -> None:
            skipped_candidates.append({"name": name, "designation": designation, "reason": reason})

        if not is_person_name(name) or len(name.split()) < 2:
            _skip("not a person name")
            continue
        if _looks_like_role_phrase(name):
            logger.info("skipping %r: reads as a role phrase, not a person", name)
            _skip("role phrase, not a person")
            continue
        if name.endswith(" Co") and designation.lower().startswith("founder"):
            # A line wrapped inside "Co-founder" must not become part of the name.
            name = name[:-3].strip()
            designation = f"Co-{designation}"
            if len(name.split()) < 2:
                # "GTM Co-Founder" is a product title, not a person.
                logger.info("skipping %r: stripped name is a single token", name)
                _skip("product title left a single token")
                continue
        if designation.lower().startswith(name.lower()):
            designation = designation[len(name):].strip(" ,-–—:")
        if _designation_is_incomplete(designation):
            for page in team_first:
                better = _role_line_near_name(page["text"], name)
                if better:
                    designation = better
                    break
        if not is_leadership_designation(designation):
            logger.info("skipping %s: designation %r is not a leadership role", name, designation)
            _skip("designation is not a leadership role")
            continue
        if _is_backer_only_designation(designation):
            logger.info("skipping %s: %r is an advisor/investor role", name, designation)
            _skip("advisor/investor role")
            continue
        if len(designation) > 120:
            # Marketing copy or a byline, not a job title.
            logger.info("skipping %s: designation looks like page copy", name)
            _skip("designation looks like page copy")
            continue
        if _designation_has_second_person(designation):
            # Two people were merged into one line, e.g. "and Jane Doe · CTO".
            logger.info("skipping %s: designation contains a second person", name)
            _skip("designation contains a second person")
            continue
        # Drop a trailing lowercase handle such as "Co-founder james406".
        # A plain lowercase role word ("Head of software") must not be stripped.
        designation = re.sub(
            r"\s+[a-z][a-z0-9_]*\d[a-z0-9_]*$", "", designation
        ).strip()
        designation = _dedupe_designation(designation)
        # Prefer the deterministic byline parsed from the designation; an
        # unrequested model-supplied `byline_company` must not override it.
        byline = (
            _attribution_company(designation) or str(person.get("byline_company") or "")
        ).strip()
        if byline and not _mentions_startup(byline, company.name, domain_from_url(site)):
            logger.info("skipping %s: byline names another company (%r) — likely a testimonial", name, byline)
            _skip(f"byline names another company ({byline})")
            continue
        if rank_designation(designation) > 7:
            logger.info("skipping %s: %r is not a founder/leadership role", name, designation)
            _skip("seniority rank is below leadership")
            continue

        evidence = None
        for page in team_first:
            if _name_in_text(page["text"], name):
                if _role_is_adjacent(page["text"], name, designation):
                    evidence = page
                    break
                if evidence is None:
                    evidence = page
        if evidence is None:
            _skip("name not found on a fetched page")
            continue
        if _is_news_url(evidence["url"]):
            name_tokens = _name_tokens(name)
            surname = name_tokens[-1].lower() if name_tokens else ""
            if surname and any(
                len(_name_tokens(other.name)) >= 2
                and _name_tokens(other.name)[-1].lower() == surname
                and _name_key(other.name) != _name_key(name)
                for other in company.founders
            ):
                # A press/news page is a secondary source. If it spells a
                # founder's name differently (John vs Jean Lafleur), do not add a
                # second person while a primary-source founder shares the surname.
                logger.info(
                    "skipping %s: press-page name variant of an already evidenced founder", name
                )
                _skip("press-page name variant of an already evidenced founder")
                continue
        if _is_investor_or_advisor(evidence["text"], name, designation):
            logger.info(
                "skipping %s: %r sits in an investors/advisors section", name, designation
            )
            _skip("name sits in an investors/advisors section")
            continue
        html_backer = _in_backer_section_html(evidence["html"], name)
        text_backer = _in_backer_section(evidence["text"], name)
        explicit_company_role = bool(
            FOUNDER_DESIGNATION_RE.search(designation) or _EXEC_DESIGNATION_RE.search(designation)
        )
        if html_backer is True or (html_backer is None and text_backer and not explicit_company_role):
            logger.info(
                "skipping %s: nearest heading above the name is an advisors/investors section",
                name,
            )
            _skip("nearest heading is an advisors/investors section")
            continue

        role_rank = rank_designation(designation)
        grade = _grade(role_rank, evidence["is_company"])
        role_adjacent = _role_is_adjacent(evidence["text"], name, designation)
        # Identity is graded by `grade`; the designation is only VERIFIED when
        # the role text sits next to the name in the fetched excerpt.
        designation_status = "VERIFIED" if role_adjacent else "PARTIALLY_VERIFIED"
        block_email, block_profile = _person_contacts(evidence["html"], name)
        email_source_url = evidence["url"]
        if not block_email:
            # Team cards often omit the address while a registry page or another
            # company page publishes it beside this person's name.
            block_email, found_on = _email_across_pages(pages, name, evidence["url"])
            email_source_url = found_on or evidence["url"]
        email = sanitize_external(str(person.get("public_email") or ""), 320).strip().lower()
        if email and email != block_email:
            # A model-supplied address is only accepted when the same address is
            # published verbatim for this person on a fetched page.
            email = ""
        if not email and block_email:
            # Deterministic extraction (registry cards, team-page mailto links)
            # does not always reach the model's person object; the validated
            # verbatim address found beside this person is authoritative.
            email = block_email
        profile_url = block_profile or str(
            person.get("_registry_profile_url") or person.get("profile_url") or ""
        ).strip()[:800]

        if email and is_likely_personal_email(email) and _is_usable_contact_email(email):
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

        normalized = _name_key(name)
        existing = next(
            (
                f
                for f in company.founders
                if f.name_normalized == normalized or _name_key(f.name) == normalized
            ),
            None,
        )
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
            existing = _merge_duplicate_founders(db, company, existing, normalized)
            existing.name_normalized = normalized

        existing.designation = designation or existing.designation
        existing.company = company.name
        existing.seniority_rank = role_rank
        existing.official_website = (site or company.website)[:600]
        existing.verification_status = grade
        existing.designation_verification_status = designation_status
        existing.extraction_method = str(person.get("_method") or extraction_method)[:30]
        existing.evidence_url = evidence["url"][:800]
        existing.evidence_excerpt = _excerpt(evidence["text"], name)
        existing.source_urls = list(dict.fromkeys([*(existing.source_urls or []), evidence["url"]]))[:8]
        existing.last_verified_at = now
        existing.discovered_at = existing.discovered_at or now
        existing.verified = grade == "VERIFIED"
        if profile_url:
            existing.public_profile_url = profile_url
            existing.profile_verification_status = "VERIFIED"
        elif not existing.public_profile_url:
            existing.profile_verification_status = "NOT_FOUND"
        existing.contact_page_url = (contact_page_url or existing.contact_page_url or "")[:800]
        existing.contact_form_url = (contact_form_url or existing.contact_form_url or "")[:800]
        existing.contact_status = contact_status
        db.flush()
        if contact_status == "VERIFIED_PUBLIC_EMAIL" and not existing.public_email:
            existing.public_email = email[:320]
            existing.email_verification_status = email_status
            existing.email_source = f"listed verbatim on {email_source_url}"[:300]
            db.add(
                FounderContact(
                    founder_id=existing.id,
                    contact_type="email",
                    value=email[:600],
                    verification_status="public_listed",
                    source_url=email_source_url[:800],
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
                # Re-verify against the page the address was published on, not
                # only the identity-evidence page (it may be the registry page).
                source_url = (
                    (existing.email_source or "")
                    .split("listed verbatim on ", 1)[-1]
                    .strip()
                )
                source_page = next(
                    (page for page in pages if page.get("url") == source_url), None
                )
                page_emails: set[str] = set()
                for page in [source_page] if source_page is not None else pages:
                    if page is None:
                        continue
                    cache_key = page.get("url") or ""
                    if cache_key not in page_email_cache:
                        page_email_cache[cache_key] = {
                            value.lower()
                            for value in _emails_from_html(page.get("html") or "")
                        }
                    page_emails |= page_email_cache[cache_key]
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

    # Pruning policy: a previously verified founder is never removed because a
    # single discovery pass failed to re-extract them. A page fetch can fail, a
    # model can omit a co-founder, or a site can rearrange its team grid; none of
    # those is evidence that the person is no longer a founder. Rows are removed
    # only when this pass found *contradicting* evidence (a testimonial byline for
    # another company, or a name/role phrase sitting in an advisors/investors
    # section), or when an unverified pipeline row is no longer evidenced at all.
    kept_ids = {f.id for f in kept if f.id}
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

        if _is_news_url(stale.evidence_url):
            stale_tokens = _name_tokens(stale.name)
            surname = stale_tokens[-1].lower() if stale_tokens else ""
            alias_target = next(
                (
                    other
                    for other in company.founders
                    if other is not stale
                    and not _is_news_url(other.evidence_url or "")
                    and len(_name_tokens(other.name)) >= 2
                    and _name_tokens(other.name)[-1].lower() == surname
                    and _name_key(other.name) != _name_key(stale.name)
                ),
                None,
            )
            if alias_target is not None:
                # A press page spelled the founder's name differently (John vs
                # Jean Lafleur). Fold the secondary-source spelling into the
                # primary-source row instead of keeping two founders.
                logger.info(
                    "merging press-page name variant %s into %s",
                    stale.name,
                    alias_target.name,
                )
                _merge_founder_rows(db, company, alias_target, stale)
                continue

        stale_byline = _attribution_company(stale.designation)
        previously_verified = stale.verification_status in {"VERIFIED", "PARTIALLY_VERIFIED"} and bool(
            stale.evidence_url
        )
        html_backer: bool | None = None
        for page in pages:
            if not _name_in_text(page["text"], stale.name):
                continue
            html_backer = _in_backer_section_html(page["html"], stale.name)
            if html_backer is not None:
                break
        stale_explicit_role = bool(
            FOUNDER_DESIGNATION_RE.search(stale.designation or "")
            or _EXEC_DESIGNATION_RE.search(stale.designation or "")
        )
        text_backer = _in_backer_section(combined, stale.name)
        backer_evidence = html_backer is True or (
            html_backer is None and text_backer and not stale_explicit_role
        )
        contradicted = (
            not is_person_name(stale.name)
            or _looks_like_role_phrase(stale.name)
            or backer_evidence
            or _is_investor_or_advisor(combined, stale.name, stale.designation)
            or (not previously_verified and _is_backer_only_designation(stale.designation))
            or _name_is_testimonial_for_other_company(combined, stale.name, company.name, site)
            or bool(
                stale_byline
                and not _mentions_startup(stale_byline, company.name, domain_from_url(site))
            )
        )
        if contradicted:
            try:
                company.founders.remove(stale)
                db.delete(stale)
                db.flush()
            except Exception:
                db.rollback()
                logger.warning("could not remove contradicted founder %s", stale.name)
            continue
        if previously_verified or _name_in_text(combined, stale.name):
            note = stale.research_notes or ""
            if "Retained across a discovery miss" not in note:
                stale.research_notes = (
                    note
                    + " Retained across a discovery miss: this pass did not re-extract the person, "
                    "but a missing fetch/extraction is not evidence against a previously verified founder."
                )[:2000]
            logger.info(
                "keeping %s: previously verified and not contradicted by this pass",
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
        "diagnostics": {
            "llm_people": [
                _clean_person_name(str(p.get("name") or ""))
                for p in llm_people
                if isinstance(p, dict)
            ],
            "llm_people_detail": [
                {
                    "name": _clean_person_name(str(p.get("name") or "")),
                    "designation": str(p.get("designation") or ""),
                }
                for p in llm_people
                if isinstance(p, dict)
            ],
            "heuristic_people_detail": [
                {"name": p["name"], "designation": p["designation"]}
                for p in heuristic["people"]
            ],
            "heuristic_people": [p["name"] for p in heuristic["people"]],
            "registry_people": [p["name"] for p in registry_people],
            "stored_founders": [f.name for f in kept],
            "skipped_candidates": skipped_candidates,
            "supplementary_sources": supplementary_urls,
        },
    }
