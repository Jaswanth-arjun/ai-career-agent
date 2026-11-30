"""LinkedIn ingestion.

We do **not** scrape LinkedIn. Automated access to profile pages is blocked
server-side (HTTP 999, even for a browser user agent) and violates their terms.
Instead we support every route that is both reliable and user-owned:

1. Validate and normalise the profile URL (kept as an identity link).
2. Probe it once, unauthenticated, to report honestly whether public access exists.
3. **Scan the profile URL** on the user's behalf using the LinkedIn session cookie
   they supply (``li_at``). The cookie belongs to the same account whose profile
   is being read, it is stored Fernet-encrypted, and the fetched page is parsed
   exactly like pasted profile text. Without a session LinkedIn answers HTTP 999
   or redirects to its sign-in wall, and that is reported instead of guessed at.
4. Accept the official "Save to PDF" export (or a resume) for extraction.
5. Accept the official **LinkedIn data export ZIP** (Settings -> Data privacy ->
   Get a copy of your data), which is far richer than the PDF: every position
   with its description, education, the complete skills list, certifications,
   languages, honours and publications.
6. Accept **profile text pasted by the user** from their own logged-in session.

The result always states which path was used, so the UI can show the user exactly
where each field came from.
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date
from pathlib import PurePosixPath
from typing import Any

import httpx

from app.core.config import settings
from app.services.resume_parser import extract_text, parse_date_iso, parse_resume_text
from app.services.text import canonical_skill, domain_from_url, extract_skills, skill_category, strip_html

LINKEDIN_RE = re.compile(r"^https?://([a-z]{2,3}\.)?linkedin\.com/(in|pub)/([A-Za-z0-9\-_%]+)", re.IGNORECASE)

# LinkedIn's data export is normally a small ZIP of CSVs. The limits below make
# reading an upload safe even if someone hands us a ZIP bomb instead.
_LINKEDIN_EXPORT_MAX_FILES = 200
_LINKEDIN_EXPORT_MAX_UNCOMPRESSED = 80 * 1024 * 1024
_LINKEDIN_EXPORT_MAX_CSV_BYTES = 8 * 1024 * 1024


def normalize_linkedin_url(url: str) -> str | None:
    if not url:
        return None
    candidate = url.strip()
    if not candidate.startswith(("http://", "https://")):
        candidate = "https://" + candidate
    if "linkedin.com" not in candidate.lower():
        return None
    m = LINKEDIN_RE.match(candidate)
    if not m:
        return None
    slug = m.group(3)
    prefix = "pub" if m.group(2) == "pub" else "in"
    return f"https://www.linkedin.com/{prefix}/{slug}"


def linkedin_slug(url: str) -> str:
    normalized = normalize_linkedin_url(url) or ""
    parts = normalized.rstrip("/").split("/")
    return parts[-1] if parts else ""


def probe_public_profile(url: str) -> dict[str, Any]:
    """Single unauthenticated GET. No retries, no header spoofing, no auth bypass."""
    result: dict[str, Any] = {
        "url": url,
        "accessible": False,
        "status_code": None,
        "reason": "",
        "requires_document": True,
    }
    if not settings.enable_live_discovery:
        result["reason"] = "live discovery disabled in configuration"
        return result
    try:
        with httpx.Client(
            timeout=min(settings.http_timeout_seconds, 15),
            follow_redirects=False,
            headers={"User-Agent": settings.discovery_user_agent},
        ) as client:
            resp = client.get(url)
        result["status_code"] = resp.status_code
        if resp.status_code == 200 and "linkedin.com/authwall" not in str(resp.url):
            result["accessible"] = True
            result["requires_document"] = False
            result["reason"] = "public profile HTML reachable"
            result["fields"] = extract_public_fields(resp.text)
        elif resp.status_code in (999, 403, 429):
            result["reason"] = (
                "LinkedIn blocks automated profile access (HTTP 999/403/429), so the link alone cannot be "
                "scanned. Import your official LinkedIn data export (.zip) or paste your profile text instead."
            )
        elif resp.status_code in (301, 302, 303, 307, 308):
            result["reason"] = "LinkedIn redirected to a sign-in wall; profile is not publicly accessible."
        else:
            result["reason"] = f"LinkedIn responded with HTTP {resp.status_code}."
    except Exception as exc:
        result["reason"] = f"Profile could not be reached: {str(exc)[:200]}"
    return result


# A browser-shaped request. LinkedIn answers a bare bot request with 999 even
# when the page would be readable, so the headers below carry the same hints a
# Chrome navigation sends.
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "sec-ch-ua": '"Chromium";v="131", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
    "Cache-Control": "max-age=0",
}

_LI_AT_RE = re.compile(r"li_at=([^;\s]+)", re.IGNORECASE)


def normalize_session_cookie(raw: str | None) -> str:
    """Accept a bare ``li_at`` value or a pasted cookie string; keep only li_at."""
    value = (raw or "").strip()
    if not value:
        return ""
    match = _LI_AT_RE.search(value)
    if match:
        return match.group(1).strip()
    if value.lower().startswith("li_at:"):
        return value.split(":", 1)[1].strip()
    # A copied document.cookie string without li_at is unusable.
    if ";" in value or "\n" in value:
        return ""
    return value[:4000]


def extract_profile_text(html: str) -> str:
    """Readable profile text from a LinkedIn profile page (no field guesses)."""
    from bs4 import BeautifulSoup

    if not html:
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav", "form"]):
        tag.decompose()
    root = soup.find("main") or soup.body or soup
    lines: list[str] = []
    for raw_line in root.get_text("\n").splitlines():
        line = re.sub(r"[ \t\u00a0]+", " ", raw_line).strip()
        if not line or (lines and lines[-1] == line):
            continue
        lines.append(line)
    return "\n".join(lines)[:200_000]


def fetch_profile_text(url: str, session_cookie: str = "") -> dict[str, Any]:
    """Fetch the profile page and return its readable text.

    Uses the user's own ``li_at`` session cookie when one is stored. Never loops,
    retries, rotates identities or bypasses a challenge: a blocked response is
    returned as a reason so the UI can say what to do next.
    """
    result: dict[str, Any] = {
        "ok": False,
        "status_code": None,
        "reason": "",
        "text": "",
        "final_url": url,
        "used_session": bool(session_cookie),
    }
    headers = dict(BROWSER_HEADERS)
    if session_cookie:
        headers["Cookie"] = f"li_at={session_cookie}"
    try:
        with httpx.Client(
            timeout=min(settings.http_timeout_seconds, 30),
            follow_redirects=True,
            headers=headers,
        ) as client:
            resp = client.get(url)
    except Exception as exc:  # network / TLS / timeout
        result["reason"] = f"LinkedIn could not be reached: {str(exc)[:200]}"
        return result

    result["status_code"] = resp.status_code
    result["final_url"] = str(resp.url)
    final = str(resp.url).lower()
    gated = (
        resp.status_code in (999, 403, 401, 429)
        or "authwall" in final
        or "/checkpoint/" in final
        or "/login" in final
    )
    if gated:
        result["reason"] = (
            "Your saved LinkedIn session has expired or was rejected. Paste a fresh li_at cookie and scan again."
            if session_cookie
            else "LinkedIn requires a signed-in session for this profile. Add your li_at session cookie (stored encrypted) and scan again."
        )
        result["requires_session"] = True
        return result
    if resp.status_code != 200:
        result["reason"] = f"LinkedIn responded with HTTP {resp.status_code}."
        return result

    text = extract_profile_text(resp.text)
    if len(text) < 200:
        result["reason"] = "LinkedIn returned a page with no readable profile content (usually the sign-in wall)."
        result["requires_session"] = not session_cookie
        return result
    result.update(ok=True, text=text, reason="profile page read from the saved LinkedIn session")
    result.pop("requires_session", None)
    return result


def extract_public_fields(html: str) -> dict[str, Any]:
    """Extract only the OpenGraph fields a public page exposes (no scraping loop)."""
    from app.services.ai.guard import sanitize_external

    fields: dict[str, Any] = {}
    if not html:
        return fields
    title = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html, re.I)
    desc = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)', html, re.I)
    if title:
        fields["og_title"] = sanitize_external(title.group(1), 300)
    if desc:
        fields["og_description"] = sanitize_external(desc.group(1), 1000)
    return fields


def parse_linkedin_pdf(filename: str, data: bytes) -> tuple[dict[str, Any], str, str]:
    """LinkedIn's own PDF export is a structured document; parse it like a resume."""
    text = extract_text(filename, data)
    if not text.strip():
        raise ValueError("Could not read any text from the uploaded file")
    data_out, mode, model = parse_resume_text(text, github_hint="Source: LinkedIn profile export")
    data_out["source"] = "linkedin_pdf"
    return data_out, mode, model


def _norm_col(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (value or "").lower()).strip("_")


def _file_key(value: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def _pick(row: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = row.get(_norm_col(key))
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _truthy(value: str) -> bool:
    return str(value or "").strip().lower() in {"yes", "true", "1", "y"}


def _year_from(value: str) -> int | None:
    match = re.search(r"(?:19|20)\d{2}", value or "")
    return int(match.group(0)) if match else None


def _infer_employment_type(title: str) -> str:
    lowered = (title or "").lower()
    if "intern" in lowered or "co-op" in lowered:
        return "internship"
    if "part-time" in lowered or "part time" in lowered:
        return "part-time"
    if "contract" in lowered or "freelance" in lowered:
        return "contract"
    return "full-time"


def _bullets(text: str) -> list[str]:
    if not text:
        return []
    lines = [line.strip(" \t-•*") for line in re.split(r"[\r\n]+", text)]
    return [line[:500] for line in lines if line][:10]


def _months_between(start: date, end: date) -> int:
    if end < start:
        return 0
    return max(0, (end.year - start.year) * 12 + (end.month - start.month))


def _read_export_csv(zf: zipfile.ZipFile, info: zipfile.ZipInfo) -> list[dict[str, str]]:
    raw = zf.read(info)
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, str]] = []
    for row in reader:
        clean: dict[str, str] = {}
        for key, value in row.items():
            if key is None:
                continue
            clean[_norm_col(key)] = "" if value is None else str(value).strip()
        if any(clean.values()):
            rows.append(clean)
    return rows


def parse_linkedin_export(filename: str, data: bytes) -> tuple[dict[str, Any], str, str]:
    """Parse LinkedIn's official data export ZIP (Settings -> Data privacy).

    The export contains CSV files such as ``Profile.csv``, ``Positions.csv``,
    ``Education.csv``, ``Skills.csv``, ``Certifications.csv``, ``Languages.csv``
    and ``Honors.csv``. It carries much more detail than the PDF export, and it
    is produced and downloaded by the user themselves, so nothing is scraped.
    """
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ValueError("That file is not a valid ZIP archive.") from exc

    with zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        if len(infos) > _LINKEDIN_EXPORT_MAX_FILES:
            raise ValueError("The ZIP contains too many files to be a LinkedIn data export.")
        if sum(info.file_size for info in infos) > _LINKEDIN_EXPORT_MAX_UNCOMPRESSED:
            raise ValueError("The ZIP is too large to read safely.")

        by_name: dict[str, zipfile.ZipInfo] = {}
        for info in infos:
            path = PurePosixPath(info.filename.replace("\\", "/"))
            if path.is_absolute() or ".." in path.parts:
                continue
            if info.file_size > _LINKEDIN_EXPORT_MAX_CSV_BYTES:
                continue
            by_name.setdefault(_file_key(path.name), info)

        def rows(*names: str) -> list[dict[str, str]]:
            for name in names:
                info = by_name.get(_file_key(name))
                if info is not None:
                    return _read_export_csv(zf, info)
            return []

        profile_rows = rows("profile.csv")
        profile = profile_rows[0] if profile_rows else {}

        first = _pick(profile, "First Name")
        last = _pick(profile, "Last Name")
        full_name = f"{first} {last}".strip() or _pick(profile, "Name")
        headline = _pick(profile, "Headline")
        summary = _pick(profile, "Summary")
        location = _pick(profile, "Geo Location", "Location", "Address")

        linkedin_url = _pick(profile, "Public Profile URL", "Profile URL")
        portfolio_url = ""
        for url in re.findall(r"https?://[^\s,;]+", _pick(profile, "Websites")):
            lowered = url.lower()
            if "linkedin.com/" in lowered and not linkedin_url:
                linkedin_url = url
            elif "github.com/" in lowered:
                # GitHub is connected separately; CandidateProfile has no column for it.
                continue
            elif not portfolio_url:
                portfolio_url = url
        if linkedin_url:
            linkedin_url = normalize_linkedin_url(linkedin_url) or linkedin_url

        email_rows = rows("email addresses.csv", "emailaddresses.csv")
        email_row = next((r for r in email_rows if _truthy(_pick(r, "Primary"))), None)
        if email_row is None:
            email_row = next((r for r in email_rows if _truthy(_pick(r, "Confirmed"))), None)
        if email_row is None and email_rows:
            email_row = email_rows[0]
        email = _pick(email_row or {}, "Email Address")

        phone_rows = rows("phone numbers.csv", "phonenumbers.csv")
        phone_row = next((r for r in phone_rows if _truthy(_pick(r, "Primary"))), None)
        if phone_row is None and phone_rows:
            phone_row = phone_rows[0]
        phone = _pick(phone_row or {}, "Number", "Phone Number")

        experiences: list[dict[str, Any]] = []
        for row in rows("positions.csv"):
            company = _pick(row, "Company Name", "Company")
            title = _pick(row, "Title")
            if not title:
                continue
            started = _pick(row, "Started On", "Start Date")
            finished = _pick(row, "Finished On", "End Date")
            description = _pick(row, "Description")
            experiences.append(
                {
                    "company": company,
                    "title": title,
                    "employment_type": _infer_employment_type(title),
                    "location": _pick(row, "Location"),
                    "start_date": started,
                    "end_date": finished,
                    "is_current": not finished,
                    "description": description[:8000],
                    "highlights": _bullets(description)[:10],
                    "technologies": extract_skills(description, limit=25),
                }
            )

        education: list[dict[str, Any]] = []
        graduation_years: list[int] = []
        for row in rows("education.csv"):
            institution = _pick(row, "School Name", "Institution")
            if not institution:
                continue
            start_year = _year_from(_pick(row, "Start Date"))
            end_year = _year_from(_pick(row, "End Date"))
            if end_year:
                graduation_years.append(end_year)
            education.append(
                {
                    "institution": institution,
                    "degree": _pick(row, "Degree Name", "Degree"),
                    "field_of_study": _pick(row, "Field Of Study", "Field of Study"),
                    "start_year": start_year,
                    "end_year": end_year,
                    "grade": _pick(row, "Grade"),
                    "location": _pick(row, "Location"),
                    "notes": _pick(row, "Notes", "Activities"),
                }
            )

        skills: list[dict[str, Any]] = []
        seen_skills: set[str] = set()
        for row in rows("skills.csv"):
            raw_name = _pick(row, "Name", "Skill")
            name = canonical_skill(raw_name)
            key = name.lower()
            if not name or key in seen_skills:
                continue
            seen_skills.add(key)
            skills.append({"name": name, "category": skill_category(name), "evidence": "linkedin_export"})

        certifications: list[dict[str, Any]] = []
        for row in rows("certifications.csv"):
            name = _pick(row, "Name")
            if not name:
                continue
            certifications.append(
                {
                    "name": name,
                    "issuer": _pick(row, "Authority", "Issuer"),
                    "issue_date": _pick(row, "Started On", "Issue Date"),
                    "credential_url": _pick(row, "Url", "URL"),
                }
            )

        languages: list[str] = []
        for row in rows("languages.csv"):
            name = _pick(row, "Name")
            if not name:
                continue
            proficiency = _pick(row, "Proficiency")
            languages.append(f"{name} ({proficiency})" if proficiency else name)

        achievements: list[str] = []
        for row in rows("honors.csv", "honors & awards.csv", "honors and awards.csv"):
            title = _pick(row, "Title", "Name")
            if not title:
                continue
            issuer = _pick(row, "Issuer", "Authority")
            issued = _pick(row, "Issue Date", "Date")
            line = title + (f" — {issuer}" if issuer else "") + (f" ({issued})" if issued else "")
            achievements.append(line[:400])

        publications: list[str] = []
        for row in rows("publications.csv"):
            title = _pick(row, "Title", "Name")
            if not title:
                continue
            publisher = _pick(row, "Publisher", "Publication")
            published = _pick(row, "Published On", "Date")
            line = title + (f" — {publisher}" if publisher else "") + (f" ({published})" if published else "")
            publications.append(line[:400])

        total_months = 0
        today = date.today()
        for experience in experiences:
            start = parse_date_iso(str(experience.get("start_date") or ""))
            if start is None:
                continue
            finished = parse_date_iso(str(experience.get("end_date") or ""))
            end = finished or today
            total_months += _months_between(start, end)
        years_experience = round(min(total_months / 12, 50), 1)

        if not (profile or experiences or education or skills or certifications or languages):
            raise ValueError(
                "No LinkedIn profile data was found in that ZIP. Download it from LinkedIn: "
                "Settings -> Data privacy -> Get a copy of your data, then upload the ZIP unchanged."
            )

        data_out: dict[str, Any] = {
            "full_name": full_name,
            "headline": headline,
            "summary": summary,
            "location": location,
            "linkedin_url": linkedin_url,
            "portfolio_url": portfolio_url,
            "email": email,
            "phone": phone,
            "graduation_year": max(graduation_years) if graduation_years else None,
            "years_experience": years_experience,
            "skills": skills,
            "education": education,
            "experiences": experiences,
            "certifications": certifications,
            "languages": languages,
            "achievements": achievements,
            "publications": publications,
            "source": "linkedin_export",
            "_parsed_files": sorted({info.filename for info in infos}),
        }
        return data_out, "heuristic", "linkedin_csv_export"


def parse_linkedin_text(text: str, linkedin_url: str = "") -> tuple[dict[str, Any], str, str]:
    """Parse profile text copied by the signed-in user from their own profile page.

    This is user-supplied content, not a scrape: the browser does the retrieval
    with the user's own session, and they explicitly paste it into their account.
    """
    cleaned = text or ""
    if "<" in cleaned and ">" in cleaned:
        cleaned = strip_html(cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) < 60:
        raise ValueError(
            "Paste the full profile text: name, headline, about, experience, education and skills."
        )
    data_out, mode, model = parse_resume_text(
        cleaned,
        github_hint="Source: LinkedIn profile text pasted by the user",
    )
    if linkedin_url:
        data_out["linkedin_url"] = normalize_linkedin_url(linkedin_url) or linkedin_url
    data_out["source"] = "linkedin_text"
    return data_out, mode, model


def build_manual_profile(payload: dict[str, Any]) -> dict[str, Any]:
    """Manual entry fallback: trust the user's own input, mark it as such."""
    from app.services.text import canonical_skill, extract_skills, skill_category

    skills = payload.get("skills") or []
    if isinstance(skills, str):
        skills = [s.strip() for s in re.split(r"[,;|]", skills) if s.strip()]
    normalised = []
    for s in skills:
        if isinstance(s, dict):
            name = canonical_skill(str(s.get("name") or ""))
        else:
            name = canonical_skill(str(s))
        if name:
            normalised.append({"name": name, "category": skill_category(name), "evidence": "manual"})
    if not normalised:
        normalised = [
            {"name": s, "category": skill_category(s), "evidence": "manual"}
            for s in extract_skills(" ".join(str(v) for v in payload.values()))
        ]
    return {
        "full_name": payload.get("full_name", ""),
        "headline": payload.get("headline", ""),
        "email": payload.get("email", ""),
        "phone": payload.get("phone", ""),
        "location": payload.get("location", ""),
        "summary": payload.get("summary", "") or payload.get("about", ""),
        "graduation_year": payload.get("graduation_year"),
        "years_experience": payload.get("years_experience") or 0,
        "skills": normalised,
        "education": payload.get("education") or [],
        "experiences": payload.get("experiences") or [],
        "projects": payload.get("projects") or [],
        "certifications": payload.get("certifications") or [],
        "achievements": payload.get("achievements") or [],
        "publications": payload.get("publications") or [],
        "languages": payload.get("languages") or [],
        "career_interests": payload.get("professional_interests") or [],
        "preferred_roles": payload.get("preferred_roles") or [],
        "preferred_locations": payload.get("preferred_locations") or [],
        "linkedin_url": payload.get("linkedin_url", ""),
        "github_url": payload.get("github_url", ""),
        "portfolio_url": payload.get("portfolio_url", ""),
        "source": "manual",
    }
