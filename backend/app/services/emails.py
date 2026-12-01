"""Personalised outreach generation with evidence grounding and strict validation."""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import (
    CandidateJobMatch,
    CandidateStartupMatch,
    EmailDraft,
    EmailLog,
    Founder,
    Job,
    StartupCompany,
    SuppressionEntry,
    User,
)
from app.core.timeutils import utc_or_min
from app.services.ai.guard import sanitize_external
from app.services.ai.prompts import EMAIL_SCHEMA, EMAIL_SYSTEM, email_prompt
from app.services.ai.provider import get_provider
from app.services.matching import rank_projects_for_target
from app.services.text import content_hash, truncate

logger = logging.getLogger(__name__)

BANNED_PHRASES = [
    "i hope this email finds you well",
    "i hope this finds you well",
    "i am writing to express my interest",
    "i am a passionate",
    "passionate and hardworking",
    "hardworking individual",
    "i came across your profile",
    "i came across your company",
    "to whom it may concern",
    "leverage my skills",
    "synergy",
    "rockstar",
    "ninja",
    "please find attached my resume",
    "i would be a great fit",
    "dream company",
    "esteemed organization",
]

PLACEHOLDER_RE = re.compile(r"\[(?:company|name|role|position|recipient|founder)[^\]]*\]|\{\{?[a-z_]+\}?\}", re.IGNORECASE)


def _first_name(name: str) -> str:
    parts = [p for p in (name or "").split() if p]
    return parts[0] if parts else "there"


def _verified_email(founder: Founder | None) -> str:
    if not founder:
        return ""
    if founder.email_verification_status in {"public_listed", "user_verified"} and founder.public_email:
        return founder.public_email
    return ""


def _company_email(company: StartupCompany | None) -> str:
    """The company's own published address, if discovery recorded one."""
    if company is None:
        return ""
    email = (company.public_email or "").strip().lower()
    if "@" not in email or "." not in email.split("@")[-1]:
        return ""
    return email


def _delivery_channel(
    recipient_email: str,
    contact_form: str,
    contact_page: str,
    professional_profile: str,
    founder_email: str = "",
    company_email: str = "",
) -> str:
    if recipient_email:
        if not founder_email and company_email:
            # Reachable, but it is the company's mailbox, not the founder's.
            return "company_email"
        return "email"
    if contact_form:
        return "contact_form"
    if contact_page:
        return "contact_page"
    if professional_profile:
        return "professional_profile"
    return "manual"


def _pick_founder(db: Session, company: StartupCompany, job: Job | None) -> Founder | None:
    founders = list(company.founders)
    if not founders:
        return None
    email_ready = [f for f in founders if _verified_email(f)]
    pool = email_ready or founders
    return sorted(pool, key=lambda f: (f.seniority_rank, not bool(_verified_email(f))))[0]


def _pick_job(company: StartupCompany) -> Job | None:
    jobs = [j for j in company.jobs if j.is_active and j.status == "verified_active"]
    if not jobs:
        return None
    return sorted(jobs, key=lambda j: utc_or_min(j.posted_at), reverse=True)[0]


def _top_projects(match: CandidateStartupMatch | CandidateJobMatch | None, limit: int = 2) -> list[dict]:
    if match and match.relevant_projects:
        return list(match.relevant_projects)[:limit]
    return []


def _select_projects(
    user: User,
    company: StartupCompany,
    job: Job | None,
    match: CandidateStartupMatch | CandidateJobMatch | None,
    limit: int = 2,
) -> list[dict]:
    """Pick projects for this company or posting, freshly ranked by relevance.

    Reusing the projects stored on a match made every email cite the same
    favourite repository. Ranking again against the live repository set, with
    the posting's requirements when there is one, keeps each email about work
    that actually relates to the company being contacted.
    """
    profile = user.profile
    refs: list[dict] = []
    if profile is not None:
        if job is not None:
            skills = [str(s) for s in (job.required_skills or [])] + [
                str(t) for t in (company.technologies or [])
            ]
            text = " ".join(
                filter(
                    None,
                    [
                        job.job_title,
                        truncate(job.job_description, 2500),
                        company.description,
                        company.product,
                    ],
                )
            )
        else:
            skills = [str(t) for t in (company.technologies or [])]
            text = " ".join(
                filter(
                    None,
                    [
                        company.name,
                        company.description,
                        company.product,
                        company.target_market,
                        " ".join(str(t) for t in (company.technologies or [])),
                    ],
                )
            )
        refs = rank_projects_for_target(profile, text, skills, limit=limit)
    if not refs:
        refs = _top_projects(match, limit)
    return refs


def _candidate_bits(user: User) -> dict[str, Any]:
    profile = user.profile
    education = profile.education[0] if profile and profile.education else None
    return {
        "name": (profile.full_name if profile else "") or user.full_name or "",
        "first": _first_name((profile.full_name if profile else "") or user.full_name or ""),
        "college": education.institution if education else "",
        "degree": education.degree if education else "",
        "grad_year": profile.graduation_year if profile else None,
        "skills": [s.name for s in (profile.skills if profile else [])][:12],
        "experiences": [f"{e.title} at {e.company}" for e in (profile.experiences if profile else [])][:4],
        "employment": list(profile.employment_types or []) if profile else [],
        "availability": profile.availability if profile else "",
        "github": (profile.user.github_account.profile_url if profile and profile.user and profile.user.github_account else ""),
        "location": profile.location if profile else "",
    }


def _build_context(user: User, company: StartupCompany, founder: Founder | None, job: Job | None, projects: list[dict]) -> str:
    bits = _candidate_bits(user)
    lines = [
        "CANDIDATE",
        f"Name: {bits['name']}",
        f"Education: {bits['degree']} at {bits['college']} (graduating {bits['grad_year'] or 'unknown'})" if bits["college"] else "",
        f"Experience: {'; '.join(bits['experiences']) or 'no formal experience listed'}",
        f"Core skills: {', '.join(bits['skills'])}",
        f"Employment preference: {', '.join(bits['employment']) or 'internship'}",
        f"Availability: {bits['availability'] or 'immediately'}",
        f"GitHub: {bits['github']}",
        "",
        "CANDIDATE PROJECTS (verified from GitHub, ranked best fit for this company first)",
    ]
    for index, p in enumerate(projects, start=1):
        shared = list(p.get("shared_technologies") or [])
        stack = ", ".join(shared or (p.get("technologies") or [])[:6])
        lines.append(
            f"{index}. {p.get('name')} — built with {stack}"
            + (" (overlaps with this company)" if shared else "")
            + f". {p.get('why', '')} URL: {p.get('url')}"
        )
    if not projects:
        lines.append("- none available")

    lines += [
        "",
        "STARTUP",
        f"Name: {company.name}",
        f"Website: {company.website}",
        f"Product: {truncate(company.product or company.description, 700)}",
        f"Technology signals: {', '.join((company.technologies or [])[:12]) or 'unknown'}",
        f"Recent launches: {'; '.join((company.recent_launches or [])[:3]) or 'none recorded'}",
        f"Stage: {company.company_stage or 'unknown'}",
        "",
        "RECIPIENT",
        f"Name: {founder.name if founder else 'unknown'}",
        f"Role: {founder.designation if founder else 'unknown'}",
        "",
    ]
    if job:
        lines += [
            "JOB POSTING (verified active)",
            f"Title: {job.job_title}",
            f"Location: {job.location}",
            f"Employment type: {job.employment_type}",
            f"Requirements: {', '.join((job.required_skills or [])[:12])}",
            f"Description excerpt: {truncate(job.job_description, 1600)}",
        ]
    else:
        lines.append("JOB POSTING: none — no advertised vacancy was found for this company.")
    return "\n".join(l for l in lines if l is not None)


def _heuristic_email(
    user: User,
    company: StartupCompany,
    founder: Founder | None,
    job: Job | None,
    projects: list[dict],
    mode: str,
) -> dict[str, Any]:
    bits = _candidate_bits(user)
    first = _first_name(founder.name if founder else "")
    greeting = f"Hi {first}," if founder else "Hi,"
    project = projects[0] if projects else None
    project_line = ""
    if project:
        shared = list(project.get("shared_technologies") or [])
        tech = ", ".join((shared or project.get("technologies") or [])[:3])
        project_line = f"Recently I built {project['name']}" + (f" using {tech}" if tech else "")
        if shared:
            project_line += ", the same tools you work with"
        project_line = project_line.rstrip(".") + "."
        if project.get("url"):
            project_line += f" The code is here: {project['url']}."
    skills = ", ".join(bits["skills"][:4]) or "Python and JavaScript"
    signature = _signature(user)
    availability = bits["availability"] or "immediately"
    grad = f"graduating {bits['grad_year']}" if bits["grad_year"] else "a final-year student"

    if mode == "job_opening" and job:
        subject = f"{job.job_title} at {company.name}"[:200]
        body = f"""{greeting}

I saw {company.name} is hiring a {job.job_title}{f" in {job.location}" if job.location else ""}, and I'd like to apply.

I'm {grad} in Computer Science{f" at {bits['college']}" if bits['college'] else ""}. {project_line} {_job_connection(job, bits, company)}

I'm looking for a 3-month internship and can start {availability}. Would a 15-minute call this week be useful?

{signature}"""
    else:
        product = truncate(company.product or company.description, 220).strip()
        product = re.sub(r"\s+", " ", product).rstrip(". ")
        # Descriptions are full sentences; keeping the trailing period produced
        # "...production processes.." once the template's own '.' was appended.
        tech = (company.technologies or [])[:3]
        subject = f"Quick note for {company.name}"[:200]
        body = f"""{greeting}

I've been reading about {company.name}{f" and {product[:140]}" if product else ""}. {_company_hook(company)}

{project_line} Day to day I work with {skills}.

{_fit_connection(company, bits, tech)}

I'm looking for a 3-month internship (open to a full-time offer later if it works out) and can start {availability}. Happy to do a small task first so you can see how I work.

Worth a short chat?

{signature}"""

    return {
        "subject": subject,
        "body": body.strip(),
        "personalization_rationale": _rationale(company, founder, job, project),
        "evidence_used": [
            f"Company product: {truncate(company.product or company.description, 160)}",
            *([f"Verified job: {job.job_title} ({job.application_url})"] if job else []),
            *([f"Project: {project['name']} ({project.get('url')})"] if project else []),
            *([f"Founder page: {founder.source_urls[0]}"] if founder and founder.source_urls else []),
        ],
    }


def _job_connection(job: Job, bits: dict, company: StartupCompany) -> str:
    reqs = [r for r in (job.required_skills or []) if r.lower() in {s.lower() for s in bits["skills"]}]
    if reqs:
        return (
            f"The posting asks for {', '.join(reqs[:3])}, which is exactly what I used on that project, "
            f"so I could pick up real tickets at {company.name} in the first week or two."
        )
    return (
        "I haven't used every item in the posting, but I've built and shipped the same kind of product "
        "end to end, so the rest should come quickly."
    )


def _company_hook(company: StartupCompany) -> str:
    if company.recent_launches:
        launch = truncate(str(company.recent_launches[0]), 160)
        return f"I saw the work on {launch} and wanted to write."
    if company.technologies:
        return f"You work with {', '.join((company.technologies or [])[:3])}, which is close to what I use every day."
    return "It looks like a small team that ships fast, which is where I learn best."


def _fit_connection(company: StartupCompany, bits: dict, tech: list[str]) -> str:
    shared = [t for t in tech if t.lower() in {s.lower() for s in bits["skills"]}]
    if shared:
        return (
            f"Since you use {', '.join(shared[:2])}, I think I could help with "
            f"{_contribution_area(shared)} without much hand-holding."
        )
    return "I'd be most useful on the build side — APIs, integrations and the front end around them."


def _contribution_area(shared: list[str]) -> str:
    joined = " ".join(shared).lower()
    if "react" in joined or "next" in joined:
        return "the frontend and the API contracts behind it"
    if "spring" in joined or "java" in joined:
        return "service-side work and integrations"
    if "python" in joined or "fastapi" in joined:
        return "API endpoints and data plumbing"
    return "product engineering work"


def _rationale(company: StartupCompany, founder: Founder | None, job: Job | None, project: dict | None) -> str:
    parts = [f"Opens with {company.name}'s actual product, not a generic introduction."]
    if job:
        parts.append(f"References the verified '{job.job_title}' posting and its stated requirements.")
    else:
        parts.append("Explicitly avoids implying a vacancy exists; framed as a speculative fit.")
    if project:
        parts.append(f"Cites {project['name']} and the specific technologies that overlap with the company stack.")
    if founder:
        parts.append(f"Addressed to {founder.name} ({founder.designation}) by first name.")
    return " ".join(parts)


def _signature(user: User) -> str:
    profile = user.profile
    name = (profile.full_name if profile else "") or user.full_name
    lines = [name]
    if profile:
        if profile.headline:
            lines.append(profile.headline)
        contact = profile.public_email or ""
        if contact:
            lines.append(contact)
        account = profile.user.github_account if profile.user else None
        if account:
            lines.append(account.profile_url)
        if profile.linkedin_url:
            lines.append(profile.linkedin_url)
    signature_extra = user.settings.email_signature if user.settings else ""
    if signature_extra:
        lines.append(signature_extra)
    return "\n".join(l for l in lines if l)


def validate_email(subject: str, body: str, company: StartupCompany, job: Job | None, projects: list[dict]) -> tuple[str, str, list[str]]:
    """Return (subject, body, issues). Repairs what it can, reports the rest."""
    issues: list[str] = []
    subject = re.sub(r"\s+", " ", (subject or "").strip())
    body = (body or "").strip()

    for phrase in BANNED_PHRASES:
        if phrase in body.lower():
            issues.append(f"removed generic phrase: '{phrase}'")
            body = re.sub(re.escape(phrase), "", body, flags=re.IGNORECASE)

    if PLACEHOLDER_RE.search(body) or PLACEHOLDER_RE.search(subject):
        issues.append("placeholders detected and removed")
        subject = PLACEHOLDER_RE.sub("", subject).strip()
        body = PLACEHOLDER_RE.sub("", body).strip()

    body = re.sub(r"[ \t]+\n", "\n", body)
    body = re.sub(r"\n{3,}", "\n\n", body)

    if company.name.lower() not in body.lower() and company.name.lower() not in subject.lower():
        issues.append("company name was missing; added to opening line")
        salutation = re.match(r"\s*hi\b[^,\n]*,\s*", body, re.IGNORECASE)
        if salutation:
            # Keep the model's own greeting and insert the sentence after it,
            # even when the whole draft is a single line.
            body = (
                body[: salutation.end()].rstrip()
                + f"\n\nI've been following {company.name}.\n\n"
                + body[salutation.end():].lstrip()
            )
        else:
            body = f"Hi,\n\nI've been following {company.name}.\n\n" + body

    if not subject:
        subject = f"{company.name} — a quick note from a {projects[0]['name'] if projects else 'software'} builder"
    if len(subject) > 200:
        subject = subject[:197].rstrip() + "..."

    if projects and not any(p.get("name", "").lower() in body.lower() for p in projects if p.get("name")):
        issues.append("no project reference found")
    if job and job.job_title.lower() not in body.lower():
        issues.append("job title not referenced")

    word_count = len(body.split())
    if word_count > 260:
        issues.append(f"body is long ({word_count} words)")
    if word_count < 40:
        issues.append("body is very short")

    if not re.search(
        r"(call|conversation|chat|reply|speak|talk|discuss|useful|interested|worth a)",
        body,
        re.IGNORECASE,
    ):
        issues.append("no clear call to action")

    return subject, body, issues


def _enforce_greeting(body: str, founder: Founder | None, company_name: str = "") -> str:
    """Force the salutation to match a verified founder, never an invented name.

    When the draft goes to the company's published mailbox, the greeting names
    the company team instead of a founder who may not read it.
    """
    if company_name:
        expected = f"Hi {company_name} team,"
    else:
        first = _first_name(founder.name) if founder else ""
        expected = f"Hi {first}," if first else "Hi,"
    return re.sub(r"^\s*hi\b[^,\n]*,", expected, body, count=1, flags=re.IGNORECASE)


def _repair_draft(body: str, issues: list[str], projects: list[dict]) -> str:
    """Apply the smallest fix that clears each validation issue, keeping the draft."""
    if any("no project reference" in issue for issue in issues) and projects:
        project = projects[0]
        link = f" ({project['url']})" if project.get("url") else ""
        body = body.rstrip() + f"\n\nThe closest thing I've built is {project['name']}{link}."
    if any("no clear call to action" in issue for issue in issues):
        body = body.rstrip() + "\n\nWould a short call be useful?"
    return body


def _dedupe_key(startup_id: str, founder_id: str | None, mode: str, job_id: str | None) -> str:
    return content_hash(startup_id, founder_id or "any", mode, job_id or "none")[:64]


def is_suppressed(db: Session, user_id: str, email: str) -> bool:
    if not email:
        return False
    return (
        db.execute(
            select(SuppressionEntry.id).where(
                SuppressionEntry.user_id == user_id,
                SuppressionEntry.email == email.lower(),
            )
        ).first()
        is not None
    )


def generate_email(
    db: Session,
    user: User,
    startup_id: str,
    founder_id: str | None = None,
    job_id: str | None = None,
    mode: str | None = None,
    regenerate: bool = False,
    use_company_email: bool = False,
) -> EmailDraft:
    company = db.get(StartupCompany, startup_id)
    if company is None:
        raise ValueError("Startup not found")

    job = db.get(Job, job_id) if job_id else None
    if job is None:
        job = _pick_job(company)
    founder = None if use_company_email else (db.get(Founder, founder_id) if founder_id else _pick_founder(db, company, job))
    if founder and founder.startup_id != company.id:
        raise ValueError("Founder does not belong to this company")

    resolved_mode = mode or ("job_opening" if job else "founder_outreach")
    if resolved_mode == "job_opening" and job is None:
        resolved_mode = "founder_outreach"

    match = db.execute(
        select(CandidateStartupMatch).where(
            CandidateStartupMatch.user_id == user.id, CandidateStartupMatch.startup_id == company.id
        )
    ).scalar_one_or_none()
    job_match = None
    if job:
        job_match = db.execute(
            select(CandidateJobMatch).where(
                CandidateJobMatch.user_id == user.id, CandidateJobMatch.job_id == job.id
            )
        ).scalar_one_or_none()

    projects = _select_projects(user, company, job, job_match or match, 2)
    # ``use_company_email`` asks for a draft to the company's own mailbox even
    # when a founder's personal address exists (used by the daily run, which
    # writes to every published address once).
    founder_email = "" if use_company_email else _verified_email(founder)
    company_email = _company_email(company)
    # A founder's own verified address wins; otherwise the company's published
    # contact address is used and labelled as such, never as a personal email.
    recipient_email = founder_email or company_email
    using_company_email = bool(recipient_email) and not founder_email
    recipient_name = (company.name or "") if using_company_email else (founder.name if founder else "")
    recipient_designation = "Company contact" if using_company_email else (founder.designation if founder else "")
    contact_page = (founder.contact_page_url if founder else "") or ""
    contact_form = (founder.contact_form_url if founder else "") or ""
    professional_profile = (founder.public_profile_url if founder else "") or ""
    if not recipient_email and not (contact_page or contact_form or professional_profile):
        # No contact page was discovered; the official company website is the
        # only legitimate fallback channel. It is not claimed to be an email.
        contact_page = company.website or ""

    key = _dedupe_key(company.id, founder.id if founder else None, resolved_mode, job.id if job else None)
    existing = db.execute(
        select(EmailDraft).where(
            EmailDraft.user_id == user.id,
            EmailDraft.startup_id == company.id,
            EmailDraft.founder_id == (founder.id if founder else None),
            EmailDraft.mode == resolved_mode,
            EmailDraft.dedupe_key == key,
        )
    ).scalar_one_or_none()

    if existing and existing.status == "sent" and not regenerate:
        raise ValueError("An email has already been sent to this contact for this opportunity")
    if existing and not regenerate:
        existing.recipient_email = recipient_email or existing.recipient_email
        if recipient_email:
            existing.recipient_name = recipient_name
            existing.recipient_designation = recipient_designation
        existing.delivery_channel = _delivery_channel(
            recipient_email, contact_form, contact_page, professional_profile, founder_email, company_email
        )
        existing.contact_status = founder.contact_status if founder else "CONTACT_NOT_FOUND"
        existing.contact_page_url = contact_page
        existing.contact_form_url = contact_form
        existing.professional_profile_url = professional_profile
        db.flush()
        return existing

    context = _build_context(user, company, founder, job, projects)
    provider = get_provider()
    heuristic = _heuristic_email(user, company, founder, job, projects, resolved_mode)
    temperature = (user.settings.llm_temperature if user.settings else 0.6) or 0.6
    result = provider.structured(
        system=EMAIL_SYSTEM,
        user=email_prompt(context, resolved_mode),
        fallback=lambda: heuristic,
        temperature=temperature,
    )
    data = result.data if result.is_llm and result.data else heuristic
    subject = str(data.get("subject") or heuristic["subject"])
    body = str(data.get("body") or heuristic["body"])

    subject, body, issues = validate_email(subject, body, company, job, projects)
    if issues and result.is_llm:
        # Repair the model's own draft. Replacing it with the shared heuristic
        # template made different companies receive near-identical letters.
        body = _repair_draft(body, issues, projects)
        subject, body, issues = validate_email(subject, body, company, job, projects)
        if PLACEHOLDER_RE.search(body) or len(body.split()) < 40:
            subject_h, body_h, _ = validate_email(heuristic["subject"], heuristic["body"], company, job, projects)
            if len(body_h.split()) >= 40 and not PLACEHOLDER_RE.search(body_h):
                subject, body = subject_h, body_h

    draft = existing or EmailDraft(user_id=user.id, startup_id=company.id)
    draft.founder_id = founder.id if founder else None
    draft.job_id = job.id if job else None
    draft.startup_match_id = match.id if match else None
    draft.job_match_id = job_match.id if job_match else None
    draft.mode = resolved_mode
    draft.dedupe_key = key
    draft.recipient_email = recipient_email
    draft.recipient_name = recipient_name
    draft.recipient_designation = recipient_designation
    draft.delivery_channel = _delivery_channel(
        recipient_email, contact_form, contact_page, professional_profile, founder_email, company_email
    )
    draft.contact_status = founder.contact_status if founder else "CONTACT_NOT_FOUND"
    draft.contact_page_url = contact_page
    draft.contact_form_url = contact_form
    draft.professional_profile_url = professional_profile
    draft.company_name = company.name
    draft.job_title = job.job_title if job else ""
    body = _enforce_greeting(body, founder, company.name if using_company_email else "")
    full_name = ((user.profile.full_name if user.profile else "") or user.full_name or "").strip()
    if full_name and full_name.lower() not in body[-300:].lower():
        # Model-written drafts often stop at the ask; a letter must be signed.
        body = body.rstrip() + "\n\n" + _signature(user)
    draft.subject = subject[:400]
    draft.body = body
    if regenerate:
        draft.generation_count = (draft.generation_count or 1) + 1
    else:
        draft.original_subject = subject[:400]
        draft.original_body = body
    draft.personalization_rationale = str(data.get("personalization_rationale") or heuristic["personalization_rationale"])[:2000]
    draft.supporting_sources = [str(s)[:800] for s in (company.source_urls or [])][:8]
    draft.repository_links = [
        {"name": p.get("name"), "url": p.get("url"), "technologies": (p.get("shared_technologies") or p.get("technologies") or [])[:6]}
        for p in projects
    ]
    draft.match_explanation = (match.explanation if match else "")[:4000]
    draft.evidence_used = [str(e)[:400] for e in (data.get("evidence_used") or heuristic["evidence_used"])][:10]
    draft.ai_mode = result.mode
    draft.model = result.model
    draft.prompt_version = "v1"
    draft.send_error = ""

    if not recipient_email:
        draft.status = "draft"
    elif is_suppressed(db, user.id, recipient_email):
        draft.status = "suppressed"
    else:
        draft.status = "pending_approval"

    if draft.status == "draft" and founder is None:
        draft.recipient_name = ""
        draft.recipient_designation = ""

    db.add(draft)
    db.flush()
    db.add(
        EmailLog(
            draft_id=draft.id,
            user_id=user.id,
            action="regenerate" if regenerate else "generate",
            status="ok",
            detail=f"mode={resolved_mode} ai_mode={result.mode} issues={len(issues)}",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.flush()
    return draft


def approve_email(db: Session, user: User, draft: EmailDraft) -> EmailDraft:
    if draft.user_id != user.id:
        raise PermissionError("not your draft")
    if draft.status == "sent":
        raise ValueError("Email already sent")
    if draft.status == "rejected":
        raise ValueError("This draft was rejected; regenerate it before approving")
    if not draft.recipient_email:
        raise ValueError("No verified recipient email on this draft")
    if is_suppressed(db, user.id, draft.recipient_email):
        draft.status = "suppressed"
        db.flush()
        raise ValueError("Recipient is on the suppression list")
    draft.status = "approved"
    draft.approved_at = datetime.now(timezone.utc)
    db.add(
        EmailLog(
            draft_id=draft.id,
            user_id=user.id,
            action="approve",
            status="ok",
            detail="approved by user",
            created_at=datetime.now(timezone.utc),
        )
    )
    db.flush()
    return draft


def schedule_followup(draft: EmailDraft, days: int = 5) -> None:
    draft.follow_up_due_at = datetime.now(timezone.utc) + timedelta(days=days)


def count_sent_today(db: Session, user_id: str) -> int:
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(
        select(EmailDraft.id).where(
            EmailDraft.user_id == user_id,
            EmailDraft.status == "sent",
            EmailDraft.sent_at >= start,
        )
    ).all()
    return len(rows)
