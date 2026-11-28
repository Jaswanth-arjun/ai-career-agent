"""Founder / hiring-manager discovery from public company pages.

Hard rules enforced here:
* an email is only stored if it appears verbatim on a public page (status
  ``public_listed``) or was supplied by the user (``user_verified``);
* we never construct first.last@company patterns;
* if no contact is found the founder is still useful for LinkedIn outreach and is
  marked ``unavailable`` for email.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Founder, FounderContact, StartupCompany
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import FOUNDER_SCHEMA, FOUNDER_SYSTEM, founder_prompt
from app.services.ai.provider import get_provider
from app.services.discovery.base import http_get_text
from app.services.text import (
    EMAIL_RE,
    extract_emails,
    is_likely_personal_email,
    normalize_whitespace,
    strip_html,
)

logger = logging.getLogger(__name__)

ROLE_RANK = [
    (1, r"\b(co[- ]?founder|founder)\b.*\b(ceo|chief executive)\b|\bceo\b.*\b(co[- ]?founder|founder)\b"),
    (1, r"\bceo\b|\bchief executive\b"),
    (2, r"\bco[- ]?founder\b|\bfounder\b"),
    (3, r"\bcto\b|\bchief technology\b|\bchief technical\b|\bvp of engineering\b|\bvp engineering\b"),
    (4, r"\bengineering manager\b|\bhead of engineering\b|\bdirector of engineering\b|\btech lead\b"),
    (5, r"\bhiring manager\b|\btalent\b|\brecruit\w*\b|\bpeople ops\b|\bhead of people\b"),
    (9, r"\b(engineer|developer|designer|product manager|marketing|sales)\b"),
]

TARGET_PAGES = ["", "/about", "/team", "/company", "/about-us", "/careers"]

_NAME_RE = re.compile(r"^([A-Z][a-z]+(?:\s+[A-Z][a-z'\-]+){1,3})$")


def rank_designation(designation: str) -> int:
    lowered = (designation or "").lower()
    for rank, pattern in ROLE_RANK:
        if re.search(pattern, lowered):
            return rank
    return 8


def _candidate_pages(website: str) -> list[str]:
    base = (website or "").rstrip("/")
    if not base:
        return []
    return [base + suffix for suffix in TARGET_PAGES]


def heuristic_people(text: str, emails: list[str]) -> list[dict]:
    people: list[dict] = []
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    role_re = re.compile(
        r"(co[- ]?founder|founder|ceo|cto|coo|cpo|chief [a-z ]+|vp [a-z ]+|head of [a-z ]+|"
        r"engineering manager|hiring manager|recruiter|talent [a-z ]*|director [a-z ]*)",
        re.IGNORECASE,
    )
    for i, line in enumerate(lines[:400]):
        if not role_re.search(line) or len(line) > 160:
            continue
        # Pattern 1: "Jane Doe, Co-Founder & CEO"
        m = re.match(r"^([A-Z][A-Za-z.'\-]+(?:\s+[A-Z][A-Za-z.'\-]+){1,3})\s*[,–—\-|]\s*(.+)$", line)
        name = designation = ""
        if m:
            name, designation = m.group(1).strip(), m.group(2).strip()
        else:
            # Pattern 2: name on previous line, role on this line
            if i > 0:
                prev = lines[i - 1].strip()
                if _NAME_RE.match(prev) and len(prev.split()) <= 4:
                    name, designation = prev, line.strip()
            if not name:
                # Pattern 3: "Co-Founder & CEO at Acme — Jane Doe"
                m2 = re.search(r"[—–-]\s*([A-Z][A-Za-z.'\-]+(?:\s+[A-Z][A-Za-z.'\-]+){1,3})\s*$", line)
                if m2:
                    name, designation = m2.group(1).strip(), line[: m2.start()].strip()
        if not name or not designation or len(designation) > 120:
            continue
        if any(bad in name.lower() for bad in ("our team", "the team", "contact us", "careers")):
            continue
        people.append({"name": name[:120], "designation": designation[:120], "public_email": "", "profile_url": ""})

    # Attach mailto addresses when the page associates a personal-looking address.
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


def discover_founders(db: Session, company: StartupCompany, force: bool = False) -> dict:
    if not company.website and not company.careers_url:
        return {"ok": False, "reason": "no website to research", "founders": 0}
    if company.founders and not force:
        return {"ok": True, "cached": True, "founders": len(company.founders)}

    pages_text: list[tuple[str, str]] = []
    all_emails: list[str] = []
    for url in _candidate_pages(company.website)[:4]:
        try:
            raw_html, final_url = http_get_text(url)
        except Exception:
            continue
        text = normalize_whitespace(strip_html(raw_html))
        if len(text) < 80:
            continue
        pages_text.append((final_url, text[:15000]))
        all_emails.extend(extract_emails(text))
        if len(pages_text) >= 2 and any(p for p in pages_text if "team" in p[0] or "about" in p[0]):
            break

    if not pages_text:
        return {"ok": False, "reason": "company pages unreachable", "founders": 0}

    combined = "\n".join(t for _, t in pages_text)
    combined_emails = list(dict.fromkeys(all_emails))
    heuristic = {
        "people": heuristic_people(combined, combined_emails),
        "general_contact_email": next((e for e in combined_emails if not is_likely_personal_email(e)), ""),
        "careers_url": "",
    }

    provider = get_provider()
    result = provider.structured(
        system=FOUNDER_SYSTEM,
        user=founder_prompt(company.name, sanitize_external(combined, 12000), pages_text[0][0]),
        fallback=lambda: heuristic,
        temperature=0.1,
    )
    data = result.data if result.is_llm and result.data else heuristic
    people = data.get("people") if isinstance(data.get("people"), list) else heuristic["people"]

    created = 0
    for person in people[:12]:
        if not isinstance(person, dict):
            continue
        name = sanitize_external(str(person.get("name") or ""), 120).strip()
        designation = sanitize_external(str(person.get("designation") or ""), 200).strip()
        if not name or len(name.split()) < 2:
            continue
        normalized = re.sub(r"\s+", " ", name.lower())
        existing = next((f for f in company.founders if f.name_normalized == normalized), None)
        email = str(person.get("public_email") or "").strip().lower()
        email_in_source = bool(email) and email in {e.lower() for e in combined_emails}

        if existing is None:
            existing = Founder(
                startup_id=company.id,
                name=name,
                name_normalized=normalized,
                company=company.name,
                source_urls=[],
            )
            db.add(existing)
            created += 1
        existing.designation = designation or existing.designation
        existing.company = company.name
        existing.seniority_rank = rank_designation(designation)
        existing.public_profile_url = str(person.get("profile_url") or existing.public_profile_url or "")[:800]
        sources = list(existing.source_urls or [])
        for url, _ in pages_text:
            if url not in sources:
                sources.append(url)
        existing.source_urls = sources[:8]
        if email_in_source and not existing.public_email:
            existing.public_email = email[:320]
            existing.email_verification_status = "public_listed"
            existing.email_source = "listed verbatim on company website"
            existing.verified = True
            db.add(
                FounderContact(
                    founder_id=existing.id,
                    contact_type="email",
                    value=email[:600],
                    verification_status="public_listed",
                    source_url=pages_text[0][0][:800],
                    is_public=True,
                )
            )
        elif not existing.public_email:
            existing.email_verification_status = "unavailable"
        existing.verified = existing.verified or bool(email_in_source)
        existing.research_notes = (
            "Found on the company's public website."
            if existing.verified
            else "Found on the company's public website; email not published."
        )
        db.flush()

    general = str(data.get("general_contact_email") or "")
    if general and general.lower() in {e.lower() for e in combined_emails}:
        company.verification_notes = (
            (company.verification_notes or "") + f" Public contact: {general}"
        )[:2000]

    db.flush()
    return {
        "ok": True,
        "founders": len(company.founders),
        "created": created,
        "pages": [u for u, _ in pages_text],
        "ai_mode": result.mode,
    }
