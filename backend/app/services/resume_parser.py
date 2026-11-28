"""Resume / LinkedIn-PDF / DOCX ingestion and deterministic structured extraction."""
from __future__ import annotations

import io
import re
from datetime import date, datetime
from typing import Any

from app.services.ai.provider import get_provider
from app.services.ai.prompts import CANDIDATE_SYSTEM, resume_prompt
from app.services.ai.guard import sanitize_external
from app.services.text import (
    canonical_skill,
    extract_emails,
    extract_skills,
    extract_urls,
    normalize_whitespace,
    skill_category,
    truncate,
)

SECTION_ALIASES = {
    "summary": ["summary", "profile", "objective", "about", "professional summary", "career objective"],
    "experience": [
        "experience", "work experience", "professional experience", "employment", "internship",
        "internships", "work history", "professional background",
    ],
    "education": ["education", "academic", "academics", "educational qualification", "qualifications"],
    "skills": ["skills", "technical skills", "core competencies", "technologies", "tech stack", "expertise"],
    "projects": ["projects", "personal projects", "academic projects", "key projects", "selected projects"],
    "certifications": ["certifications", "certificates", "licenses", "courses", "training"],
    "achievements": ["achievements", "awards", "honors", "honours", "accomplishments", "activities"],
    "publications": ["publications", "papers", "research"],
    "languages": ["languages", "language proficiency"],
}

_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}


def extract_text(filename: str, data: bytes) -> str:
    """Extract plain text from PDF / DOCX / TXT. Never executes content."""
    lower = (filename or "").lower()
    if lower.endswith(".pdf") or data[:4] == b"%PDF":
        return _extract_pdf(data)
    if lower.endswith(".docx") or data[:2] == b"PK":
        return _extract_docx(data)
    if lower.endswith((".txt", ".md")):
        return data.decode("utf-8", errors="ignore")
    # last resort: try pdf then utf-8
    try:
        text = _extract_pdf(data)
        if text.strip():
            return text
    except Exception:
        pass
    return data.decode("utf-8", errors="ignore")


def _extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # pragma: no cover
            raise ValueError("PDF is password protected and cannot be read") from exc
    pages = []
    for page in reader.pages[:20]:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return normalize_whitespace("\n".join(pages))


def _extract_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    parts = [p.text for p in document.paragraphs if p.text]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return normalize_whitespace("\n".join(parts))


def split_sections(text: str) -> dict[str, str]:
    """Split resume text into labelled sections using heading detection."""
    lines = [ln.rstrip() for ln in text.split("\n")]
    alias_map: dict[str, str] = {}
    for key, aliases in SECTION_ALIASES.items():
        for a in aliases:
            alias_map[a] = key

    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in lines:
        stripped = line.strip().strip(":").strip()
        candidate = re.sub(r"[^a-z &/]", "", stripped.lower()).strip()
        candidate = re.sub(r"\s+", " ", candidate)
        matched = alias_map.get(candidate)
        if not matched and 0 < len(candidate) <= 40:
            for alias, key in alias_map.items():
                if candidate == alias:
                    matched = key
                    break
        if matched:
            current = matched
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: normalize_whitespace("\n".join(v)) for k, v in sections.items()}


def parse_date(value: str) -> date | None:
    if not value:
        return None
    v = str(value).strip().lower()
    if v in {"present", "current", "now", "ongoing"}:
        return None
    m = re.search(r"(20\d{2}|19\d{2})[-/ ](\d{1,2})", v)
    if m:
        year, month = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12:
            return date(year, month, 1)
    m = re.search(r"(\d{1,2})[-/ ](20\d{2}|19\d{2})", v)
    if m:
        month, year = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12:
            return date(year, month, 1)
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*,?\s*(20\d{2}|19\d{2})", v)
    if m:
        return date(int(m.group(2)), _MONTHS[m.group(1)], 1)
    m = re.search(r"(20\d{2}|19\d{2})", v)
    if m:
        return date(int(m.group(1)), 1, 1)
    return None


def _find_name(text: str) -> str:
    for line in text.split("\n")[:8]:
        s = line.strip()
        if not s or len(s) > 60:
            continue
        if "@" in s or "http" in s.lower() or re.search(r"\d{3,}", s):
            continue
        words = s.split()
        if 1 < len(words) <= 5 and all(re.match(r"^[A-Za-z][A-Za-z.'\-]*$", w) for w in words):
            if s.lower() in {"curriculum vitae", "resume", "my resume", "profile"}:
                continue
            return s
    return ""


def _find_graduation_year(text: str) -> int | None:
    m = re.search(r"(?:graduat\w*|batch|passing|class of)[^\n]{0,40}?(20\d{2})", text, re.IGNORECASE)
    if m:
        return int(m.group(1))
    years = [int(y) for y in re.findall(r"\b(20[2-4]\d)\b", text)]
    if years:
        return max(years)
    return None


def _split_bullets(block: str) -> list[str]:
    out: list[str] = []
    for line in block.split("\n"):
        s = line.strip(" \t•·-–—*")
        if len(s) > 8:
            out.append(s)
    return out


def heuristic_parse(text: str) -> dict[str, Any]:
    text = sanitize_external(text, max_len=40000)
    sections = split_sections(text)
    header = sections.get("header", "")
    full = text

    skills = extract_skills(full)
    emails = extract_emails(full)
    urls = extract_urls(full)
    linkedin = next((u for u in urls if "linkedin.com" in u), "")
    github = next((u for u in urls if "github.com" in u), "")
    portfolio = next((u for u in urls if "linkedin.com" not in u and "github.com" not in u), "")

    phone = ""
    m = re.search(r"(\+?\d[\d\s\-()]{8,15}\d)", header or full[:800])
    if m:
        phone = re.sub(r"\s+", " ", m.group(1)).strip()

    education: list[dict[str, Any]] = []
    edu_text = sections.get("education", "")
    if edu_text:
        chunks = [c.strip() for c in re.split(r"\n{2,}", edu_text) if c.strip()]
        if len(chunks) == 1:
            chunks = [c.strip() for c in re.split(r"\n(?=[A-Z])", edu_text) if c.strip()]
        for chunk in chunks[:5]:
            inst = ""
            for line in chunk.split("\n"):
                if re.search(r"(university|institute|college|school|academy|iit|nit|vit|bits)", line, re.I):
                    inst = line.strip()
                    break
            degree = ""
            dm = re.search(
                r"(b\.?\s?tech|b\.?\s?e\.?|m\.?\s?tech|m\.?\s?e\.?|bachelor[^\n,]*|master[^\n,]*|bsc|b\.?sc|mba|ph\.?d)",
                chunk, re.I,
            )
            if dm:
                degree = dm.group(1).strip()
            years = [int(y) for y in re.findall(r"\b(19|20)\d{2}\b", chunk)]
            start_year = min(years) if years else None
            end_year = max(years) if years else None
            field = ""
            fm = re.search(r"(computer science[^\n,|]*|information technology|electronics[^\n,|]*|mechanical[^\n,|]*|data science)", chunk, re.I)
            if fm:
                field = fm.group(1).strip()
            if inst or degree:
                education.append(
                    {
                        "institution": inst,
                        "degree": degree,
                        "field_of_study": field,
                        "start_year": start_year,
                        "end_year": end_year,
                        "grade": "",
                    }
                )

    experiences: list[dict[str, Any]] = []
    exp_text = sections.get("experience", "")
    if exp_text:
        blocks = [b.strip() for b in re.split(r"\n{2,}", exp_text) if b.strip()]
        if len(blocks) == 1:
            blocks = [b.strip() for b in re.split(r"\n(?=[A-Z][^\n]{2,60}\n)", exp_text) if b.strip()]
        for block in blocks[:8]:
            lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
            if not lines:
                continue
            head = lines[0]
            title = head
            company = ""
            if " at " in head.lower():
                parts = re.split(r"\s+at\s+", head, flags=re.I)
                title, company = parts[0].strip(), parts[1].strip()
            elif "|" in head:
                parts = [p.strip() for p in head.split("|")]
                title, company = parts[0], parts[1] if len(parts) > 1 else ""
            elif " - " in head:
                parts = [p.strip() for p in head.split(" - ")]
                title, company = parts[0], parts[-1]
            if not company and len(lines) > 1:
                for ln in lines[1:3]:
                    if re.search(r"(pvt|ltd|inc|technologies|solutions|systems|labs|corp|company|infotech)", ln, re.I):
                        company = ln
                        break
            dates = re.findall(
                r"((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4})\s*[-–—to]+\s*((?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s*\d{4}|\d{1,2}/\d{4}|\d{4}|present|current)",
                block, re.I,
            )
            start_d = end_d = None
            is_current = False
            if dates:
                start_d = parse_date(dates[0][0])
                end_raw = dates[0][1].lower()
                if end_raw in {"present", "current"}:
                    is_current = True
                else:
                    end_d = parse_date(end_raw)
            emp_type = "internship" if re.search(r"intern", head, re.I) else "full_time"
            experiences.append(
                {
                    "company": company,
                    "title": title,
                    "employment_type": emp_type,
                    "location": "",
                    "start_date": start_d.isoformat() if start_d else "",
                    "end_date": end_d.isoformat() if end_d else "",
                    "is_current": is_current,
                    "description": normalize_whitespace("\n".join(lines[1:])),
                    "highlights": _split_bullets("\n".join(lines[1:]))[:6],
                    "technologies": extract_skills(block),
                }
            )

    projects: list[dict[str, Any]] = []
    proj_text = sections.get("projects", "")
    if proj_text:
        blocks = [b.strip() for b in re.split(r"\n{2,}", proj_text) if b.strip()]
        if len(blocks) <= 1:
            blocks = [b.strip() for b in re.split(r"\n(?=[A-Z][^\n]{2,50}\n)", proj_text) if b.strip()]
        for block in blocks[:10]:
            lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
            if not lines:
                continue
            projects.append(
                {
                    "name": lines[0][:150],
                    "description": normalize_whitespace("\n".join(lines[1:])),
                    "technologies": extract_skills(block),
                    "url": next((u for u in extract_urls(block)), ""),
                }
            )

    certifications = []
    for block in _split_bullets(sections.get("certifications", ""))[:10]:
        certifications.append({"name": block[:200], "issuer": "", "issue_date": "", "credential_url": ""})

    years_experience = 0.0
    for exp in experiences:
        sd, ed = parse_date(exp["start_date"]), parse_date(exp["end_date"])
        if sd:
            end = ed or date.today()
            months = max(0, (end.year - sd.year) * 12 + (end.month - sd.month))
            years_experience += months / 12.0

    return {
        "full_name": _find_name(header or full),
        "headline": "",
        "email": emails[0] if emails else "",
        "phone": phone,
        "location": "",
        "summary": truncate(sections.get("summary", ""), 1500),
        "graduation_year": _find_graduation_year(full),
        "years_experience": round(min(years_experience, 40), 1),
        "skills": [
            {"name": s, "category": skill_category(s), "evidence": "resume"} for s in skills
        ],
        "education": education,
        "experiences": experiences,
        "projects": projects,
        "certifications": certifications,
        "achievements": _split_bullets(sections.get("achievements", ""))[:8],
        "publications": _split_bullets(sections.get("publications", ""))[:5],
        "languages": _split_bullets(sections.get("languages", ""))[:6],
        "career_interests": [],
        "preferred_roles": [],
        "preferred_locations": [],
        "linkedin_url": linkedin,
        "github_url": github,
        "portfolio_url": portfolio,
    }


def parse_resume_text(text: str, github_hint: str = "") -> tuple[dict[str, Any], str, str]:
    """Return (data, ai_mode, model). Falls back to heuristics on any failure."""
    safe = sanitize_external(text, max_len=30000)
    provider = get_provider()
    result = provider.structured(
        system=CANDIDATE_SYSTEM,
        user=resume_prompt(safe, github_hint),
        fallback=lambda: heuristic_parse(text),
        temperature=0.1,
    )
    data = _normalise_candidate(result.data, text)
    return data, result.mode, result.model


def _normalise_candidate(data: dict[str, Any], raw_text: str) -> dict[str, Any]:
    """Coerce model output into the shape the DB layer expects."""
    base = heuristic_parse(raw_text)
    out: dict[str, Any] = {}
    out["full_name"] = str(data.get("full_name") or base["full_name"])[:200]
    out["headline"] = str(data.get("headline") or "")[:400]
    out["email"] = str(data.get("email") or base["email"])[:320]
    out["phone"] = str(data.get("phone") or base["phone"])[:60]
    out["location"] = str(data.get("location") or "")[:200]
    out["summary"] = str(data.get("summary") or base["summary"])[:2000]
    gy = data.get("graduation_year") or base["graduation_year"]
    out["graduation_year"] = int(gy) if isinstance(gy, (int, float, str)) and str(gy).isdigit() else base["graduation_year"]
    try:
        out["years_experience"] = float(data.get("years_experience") or base["years_experience"] or 0)
    except (TypeError, ValueError):
        out["years_experience"] = base["years_experience"]

    skills: dict[str, dict[str, Any]] = {}
    raw_skills = data.get("skills") or base["skills"]
    if isinstance(raw_skills, str):
        raw_skills = [{"name": s} for s in re.split(r"[,;|]", raw_skills)]
    for item in raw_skills if isinstance(raw_skills, list) else []:
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict):
            continue
        name = canonical_skill(str(item.get("name") or "").strip())
        if not name or len(name) > 60:
            continue
        skills.setdefault(
            name.lower(),
            {
                "name": name,
                "category": str(item.get("category") or skill_category(name))[:60],
                "evidence": str(item.get("evidence") or "")[:300],
            },
        )
    for s in base["skills"]:
        skills.setdefault(s["name"].lower(), s)
    out["skills"] = list(skills.values())[:80]

    out["education"] = _coerce_list(data.get("education"), base["education"], ["institution", "degree", "field_of_study"])
    out["experiences"] = _coerce_list(data.get("experiences"), base["experiences"], ["company", "title"])
    out["projects"] = _coerce_list(data.get("projects"), base["projects"], ["name"])
    out["certifications"] = _coerce_list(data.get("certifications"), base["certifications"], ["name"])
    out["achievements"] = _coerce_str_list(data.get("achievements"), base["achievements"])
    out["publications"] = _coerce_str_list(data.get("publications"), base["publications"])
    out["languages"] = _coerce_str_list(data.get("languages"), base["languages"])
    out["career_interests"] = _coerce_str_list(data.get("career_interests"), [])
    out["preferred_roles"] = _coerce_str_list(data.get("preferred_roles"), [])
    out["preferred_locations"] = _coerce_str_list(data.get("preferred_locations"), [])
    out["linkedin_url"] = base.get("linkedin_url", "")
    out["github_url"] = base.get("github_url", "")
    out["portfolio_url"] = base.get("portfolio_url", "")
    return out


def _coerce_list(raw: Any, fallback: list[dict], required_keys: list[str]) -> list[dict]:
    items: list[dict] = []
    if isinstance(raw, list):
        for item in raw[:15]:
            if not isinstance(item, dict):
                continue
            if not any(str(item.get(k) or "").strip() for k in required_keys):
                continue
            items.append(item)
    return items or fallback


def _coerce_str_list(raw: Any, fallback: list[str]) -> list[str]:
    if isinstance(raw, list):
        out = [str(x).strip() for x in raw if str(x).strip()]
        if out:
            return out[:20]
    return fallback


def parse_date_iso(value: str) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value)).date()
    except ValueError:
        return parse_date(str(value))
