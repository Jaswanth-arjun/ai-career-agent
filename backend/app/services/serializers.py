"""API serialisers. Single source of truth for response shapes."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from app.core.timeutils import utc_or_min
from app.core.timeutils import iso_or_none
from app.models import (
    CandidateJobMatch,
    CandidateProfile,
    CandidateStartupMatch,
    DiscoveryRun,
    EmailDraft,
    Founder,
    GitHubAccount,
    Job,
    Notification,
    ProjectIntelligence,
    Repository,
    StartupCompany,
    User,
    UserSettings,
)


def iso(value: datetime | date | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return iso_or_none(value)
    return value.isoformat()


def user_out(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "is_admin": user.is_admin,
        "onboarding_completed": user.onboarding_completed,
        "onboarding_step": user.onboarding_step,
        "created_at": iso(user.created_at),
        "last_login_at": iso(user.last_login_at),
    }


def settings_out(s: UserSettings | None) -> dict[str, Any]:
    if s is None:
        return {}
    return {
        "discovery_frequency": s.discovery_frequency,
        "min_match_score": s.min_match_score,
        "preferred_locations": s.preferred_locations or [],
        "preferred_roles": s.preferred_roles or [],
        "employment_types": s.employment_types or [],
        "remote_only": s.remote_only,
        "weights_job": s.weights_job,
        "weights_fit": s.weights_fit,
        "notify_high_match": s.notify_high_match,
        "notify_new_jobs": s.notify_new_jobs,
        "notify_email_ready": s.notify_email_ready,
        "notify_replies": s.notify_replies,
        "notify_email_channel": s.notify_email_channel,
        "auto_generate_emails": s.auto_generate_emails,
        "auto_send_outreach": s.auto_send_outreach,
        "auto_generate_min_score": s.auto_generate_min_score,
        "email_signature": s.email_signature,
        "timezone": s.timezone,
        "daily_scan_hour": s.daily_scan_hour,
        "daily_email_limit": s.daily_email_limit,
        "llm_temperature": s.llm_temperature,
    }


def skill_out(skill) -> dict[str, Any]:
    return {
        "id": skill.id,
        "name": skill.name,
        "category": skill.category,
        "proficiency": skill.proficiency,
        "years": skill.years,
        "verified": skill.verified,
        "confidence": skill.confidence,
        "evidence_sources": skill.evidence_sources or [],
    }


def profile_out(profile: CandidateProfile | None) -> dict[str, Any] | None:
    if profile is None:
        return None
    return {
        "id": profile.id,
        "full_name": profile.full_name,
        "headline": profile.headline,
        "summary": profile.summary,
        "about": profile.about,
        "location": profile.location,
        "country": profile.country,
        "linkedin_url": profile.linkedin_url,
        "linkedin_source": profile.linkedin_source,
        "linkedin_session_connected": bool((profile.linkedin_raw or {}).get("session")),
        "linkedin_last_scan_at": ((profile.linkedin_raw or {}).get("last_scan") or {}).get("scanned_at"),
        "linkedin_scan_ok": ((profile.linkedin_raw or {}).get("last_scan") or {}).get("ok"),
        "portfolio_url": profile.portfolio_url,
        "public_email": profile.public_email,
        "phone": profile.phone,
        "graduation_year": profile.graduation_year,
        "years_experience": profile.years_experience,
        "seniority": profile.seniority,
        "career_goal": profile.career_goal,
        "professional_interests": profile.professional_interests or [],
        "languages": profile.languages or [],
        "achievements": profile.achievements or [],
        "publications": profile.publications or [],
        "preferred_roles": profile.preferred_roles or [],
        "preferred_locations": profile.preferred_locations or [],
        "employment_types": profile.employment_types or [],
        "availability": profile.availability,
        "resume_filename": profile.resume_filename,
        "has_resume": bool(profile.resume_text),
        "data_sources": profile.data_sources or [],
        "profile_completeness": profile.profile_completeness,
        "analysis": profile.analysis,
        "ai_mode": profile.ai_mode,
        "embedding_updated_at": iso(profile.embedding_updated_at),
        "updated_at": iso(profile.updated_at),
        "skills": [skill_out(s) for s in sorted(profile.skills, key=lambda x: x.name.lower())],
        "education": [
            {
                "id": e.id,
                "institution": e.institution,
                "degree": e.degree,
                "field_of_study": e.field_of_study,
                "start_year": e.start_year,
                "end_year": e.end_year,
                "grade": e.grade,
                "source": e.source,
            }
            for e in profile.education
        ],
        "experiences": [
            {
                "id": e.id,
                "company": e.company,
                "title": e.title,
                "employment_type": e.employment_type,
                "location": e.location,
                "start_date": iso(e.start_date),
                "end_date": iso(e.end_date),
                "is_current": e.is_current,
                "description": e.description,
                "highlights": e.highlights or [],
                "technologies": e.technologies or [],
                "source": e.source,
            }
            for e in sorted(profile.experiences, key=lambda x: (x.start_date or date.min), reverse=True)
        ],
        "certifications": [
            {
                "id": c.id,
                "name": c.name,
                "issuer": c.issuer,
                "issue_date": iso(c.issue_date),
                "credential_url": c.credential_url,
            }
            for c in profile.certifications
        ],
    }


def project_intel_out(intel: ProjectIntelligence | None) -> dict[str, Any] | None:
    if intel is None:
        return None
    return {
        "project_name": intel.project_name,
        "description": intel.description,
        "purpose": intel.purpose,
        "technologies": intel.technologies or [],
        "architecture": intel.architecture,
        "features": intel.features or [],
        "technical_contributions": intel.technical_contributions or [],
        "business_relevance": intel.business_relevance,
        "verified_claims": intel.verified_claims or [],
        "unverified_claims": intel.unverified_claims or [],
        "ownership_type": intel.ownership_type,
        "quality_score": intel.quality_score,
        "relevance_score": intel.relevance_score,
        "ai_mode": intel.ai_mode,
    }


def repo_out(repo: Repository, include_intel: bool = True) -> dict[str, Any]:
    return {
        "id": repo.id,
        "name": repo.name,
        "full_name": repo.full_name,
        "description": repo.description,
        "html_url": repo.html_url,
        "homepage": repo.homepage,
        "demo_url": repo.demo_url,
        "language": repo.language,
        "languages": repo.languages or {},
        "topics": repo.topics or [],
        "stars": repo.stars,
        "forks": repo.forks,
        "is_fork": repo.is_fork,
        "is_archived": repo.is_archived,
        "size_kb": repo.size_kb,
        "commit_count": repo.commit_count,
        "user_commit_count": repo.user_commit_count,
        "pr_count": repo.pr_count,
        "issue_count": repo.issue_count,
        "releases": repo.releases or [],
        "dependencies": repo.dependencies or [],
        "structure": repo.structure or [],
        "readme_excerpt": repo.readme_excerpt,
        "ownership_type": repo.ownership_type,
        "analysis_status": repo.analysis_status,
        "is_excluded": bool(repo.is_excluded),
        "excluded_at": iso(repo.excluded_at),
        "detail_synced": bool((repo.evidence or {}).get("detail_synced_at")),
        "last_pushed_at": iso(repo.last_pushed_at),
        "analyzed_at": iso(repo.analyzed_at),
        "intelligence": project_intel_out(repo.intelligence) if include_intel else None,
    }


def github_out(account: GitHubAccount | None, include_excluded: bool = False) -> dict[str, Any]:
    if account is None:
        return {"connected": False, "account": None, "repositories": []}
    repositories = [r for r in account.repositories if include_excluded or not r.is_excluded]
    return {
        "connected": True,
        "account": {
            "id": account.id,
            "login": account.login,
            "avatar_url": account.avatar_url,
            "profile_url": account.profile_url,
            "bio": account.bio,
            "company": account.company,
            "location": account.location,
            "public_repos": account.public_repos,
            "followers": account.followers,
            "scopes": account.scopes,
            "connected_at": iso(account.connected_at),
            "last_synced_at": iso(account.last_synced_at),
            "sync_status": account.sync_status,
            "sync_error": account.sync_error,
        },
        "repositories": [
            repo_out(r)
            for r in sorted(repositories, key=lambda r: (r.stars or 0, utc_or_min(r.last_pushed_at)), reverse=True)
        ],
    }


def startup_out(company: StartupCompany, detail: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": company.id,
        "name": company.name,
        "slug": company.slug,
        "website": company.website,
        "domain": company.domain,
        "logo_url": company.logo_url,
        "public_email": company.public_email,
        "email_source": company.email_source,
        "industry": company.industry,
        "description": company.description,
        "product": company.product,
        "location": company.location,
        "company_stage": company.company_stage,
        "company_size": company.company_size,
        "technologies": company.technologies or [],
        "careers_url": company.careers_url,
        "ats_type": company.ats_type,
        "discovery_source": company.discovery_source,
        "verification_status": company.verification_status,
        "hiring_status": company.hiring_status,
        "website_verified": company.website_verified,
        "last_job_check_at": iso(company.last_job_check_at),
        "source_urls": company.source_urls or [],
        "last_researched_at": iso(company.last_researched_at),
        "created_at": iso(company.created_at),
        "founder_count": len(company.founders),
        "founder_discovery_status": company.founder_discovery_status or "",
        "founder_checked_at": iso(company.founder_checked_at),
        "founder_checked_urls": company.founder_checked_urls or [],
        "founder_fetch_log": company.founder_fetch_log or [],
        "founder_extraction_method": company.founder_extraction_method or "",
        "verified_contact_count": len([f for f in company.founders if f.public_email]),
        "active_job_count": len([j for j in company.jobs if j.is_active and j.status == "verified_active"]),
        "opening_checks": company.opening_checks or [],
    }
    if detail:
        data.update(
            {
                "target_market": company.target_market,
                "funding_information": company.funding_information or [],
                "recent_launches": company.recent_launches or [],
                "growth_signals": company.growth_signals or [],
                "hiring_signals": company.hiring_signals or [],
                "verification_notes": company.verification_notes,
                "country": company.country,
                "founded_year": company.founded_year,
                "sources": [
                    {
                        "id": s.id,
                        "source_type": s.source_type,
                        "url": s.url,
                        "title": s.title,
                        "retrieved_at": iso(s.retrieved_at),
                        "verified": s.verified,
                    }
                    for s in sorted(company.sources, key=lambda x: utc_or_min(x.retrieved_at), reverse=True)[:20]
                ],
                "founders": [founder_out(f) for f in sorted(company.founders, key=lambda f: f.seniority_rank)],
                "jobs": [job_out(j) for j in sorted(company.jobs, key=lambda j: utc_or_min(j.posted_at), reverse=True)],
            }
        )
    return data


def founder_contact_out(founder: Founder) -> dict[str, Any]:
    """Compact, UI-facing contact card for a matched startup.

    Only addresses stored with a public/user verification status are exposed.
    An unverified or role mailbox is never returned as ``email``.
    """
    email_available = bool(founder.public_email) and founder.email_verification_status in {
        "public_listed",
        "user_verified",
    }
    return {
        "id": founder.id,
        "name": founder.name,
        "designation": founder.designation,
        "email": founder.public_email if email_available else "",
        "email_available": email_available,
        "email_verification_status": founder.email_verification_status or "unavailable",
        "contact_status": founder.contact_status
        or ("VERIFIED_PUBLIC_EMAIL" if email_available else "CONTACT_NOT_FOUND"),
        "profile_url": founder.public_profile_url or "",
        "contact_page_url": founder.contact_page_url or "",
        "contact_form_url": founder.contact_form_url or "",
    }


def startup_contacts_out(company: StartupCompany) -> dict[str, Any]:
    """Every published address attached to a company, in priority order.

    This is what the daily match cards use so the founder email is visible
    alongside the startup instead of only behind a detail page.
    """
    founders = sorted(company.founders, key=lambda f: (f.seniority_rank, f.name.lower()))
    contacts = [founder_contact_out(f) for f in founders]
    verified_emails = [c["email"] for c in contacts if c["email"]]
    company_email = (company.public_email or "").strip()
    return {
        "founders": contacts,
        "company_email": company_email,
        "company_email_source": company.email_source or "",
        "verified_emails": verified_emails,
        "contactable_founder_count": len(verified_emails),
        "has_contact": bool(verified_emails or company_email),
        "contact_page_url": next((c["contact_page_url"] for c in contacts if c["contact_page_url"]), ""),
        "contact_form_url": next((c["contact_form_url"] for c in contacts if c["contact_form_url"]), ""),
    }


def founder_out(founder: Founder) -> dict[str, Any]:
    email_available = founder.email_verification_status in {"public_listed", "user_verified"}
    contact_status = founder.contact_status or ("VERIFIED_PUBLIC_EMAIL" if email_available else "CONTACT_NOT_FOUND")
    startup = founder.startup
    return {
        "id": founder.id,
        "startup_id": founder.startup_id,
        "company_id": founder.startup_id,
        "startup_name": startup.name if startup else founder.company,
        "startup_website": (startup.website if startup else "") or founder.official_website,
        "discovery_source": startup.discovery_source if startup else "",
        "name": founder.name,
        "designation": founder.designation,
        "company": founder.company,
        "company_name": founder.company,
        "official_website": founder.official_website or (startup.website if startup else ""),
        "evidence_url": founder.evidence_url or ((founder.source_urls or [""])[0] if founder.source_urls else ""),
        "source_url": founder.evidence_url or ((founder.source_urls or [""])[0] if founder.source_urls else ""),
        "evidence_excerpt": founder.evidence_excerpt,
        "verification_status": founder.verification_status,
        "identity_verification_status": founder.verification_status,
        "designation_verification_status": founder.designation_verification_status,
        "profile_verification_status": founder.profile_verification_status,
        "extraction_method": founder.extraction_method,
        "discovered_at": iso(founder.discovered_at),
        "last_verified_at": iso(founder.last_verified_at),
        "public_profile_url": founder.public_profile_url,
        "public_email": founder.public_email if email_available else "",
        "email_verification_status": founder.email_verification_status,
        "email_source": founder.email_source,
        "email_available": email_available,
        "contact_status": contact_status,
        "contact_page_url": founder.contact_page_url,
        "contact_form_url": founder.contact_form_url,
        "unverified_email": founder.unverified_email,
        "seniority_rank": founder.seniority_rank,
        "source_urls": founder.source_urls or [],
        "verified": founder.verified,
        "research_notes": founder.research_notes,
    }


def job_out(job: Job, include_description: bool = False) -> dict[str, Any]:
    data = {
        "id": job.id,
        "startup_id": job.startup_id,
        "external_id": job.external_id,
        "job_title": job.job_title,
        "company_name": job.company_name,
        "department": job.department,
        "required_skills": job.required_skills or [],
        "preferred_skills": job.preferred_skills or [],
        "experience_required": job.experience_required,
        "employment_type": job.employment_type,
        "location": job.location,
        "is_remote": job.is_remote,
        "graduation_eligibility": job.graduation_eligibility,
        "application_url": job.application_url,
        "posted_at": iso(job.posted_at),
        "last_verified_at": iso(job.last_verified_at),
        "status": job.status,
        "verification_method": job.verification_method,
        "source": job.source,
        "source_url": job.source_url,
        "is_active": job.is_active,
    }
    if include_description:
        data["job_description"] = job.job_description
    return data


def startup_match_out(match: CandidateStartupMatch, include_startup: bool = True) -> dict[str, Any]:
    data = {
        "id": match.id,
        "startup_id": match.startup_id,
        "score": match.score,
        "subscores": match.subscores or {},
        "opportunity_type": match.opportunity_type,
        "potential_role": match.potential_role,
        "relevant_skills": match.relevant_skills or [],
        "relevant_projects": match.relevant_projects or [],
        "potential_contributions": match.potential_contributions or [],
        "supporting_evidence": match.supporting_evidence or [],
        "skill_gaps": match.skill_gaps or [],
        "explanation": match.explanation,
        "has_active_job": match.has_active_job,
        "active_job_count": match.active_job_count,
        "confidence": match.confidence,
        "status": match.status,
        "is_new": match.is_new,
        "quality_tier": match.quality_tier,
        "quality_reasons": match.quality_reasons or [],
        "evidence_gaps": match.evidence_gaps or [],
        "calculated_at": iso(match.calculated_at),
        "ai_mode": match.ai_mode,
    }
    if include_startup and match.startup is not None:
        data["startup"] = startup_out(match.startup)
        data["contacts"] = startup_contacts_out(match.startup)
    return data


def job_match_out(match: CandidateJobMatch, include_job: bool = True) -> dict[str, Any]:
    data = {
        "id": match.id,
        "job_id": match.job_id,
        "startup_id": match.startup_id,
        "score": match.score,
        "subscores": match.subscores or {},
        "matched_skills": match.matched_skills or [],
        "missing_skills": match.missing_skills or [],
        "relevant_projects": match.relevant_projects or [],
        "explanation": match.explanation,
        "eligibility_notes": match.eligibility_notes,
        "has_vacancy": match.has_vacancy,
        "confidence": match.confidence,
        "recommendation_status": match.recommendation_status,
        "quality_tier": match.quality_tier,
        "rejection_reasons": match.rejection_reasons or [],
        "recommendation_reasons": match.recommendation_reasons or [],
        "seniority_level": match.seniority_level,
        "role_family": match.role_family,
        "required_experience_years": match.required_experience_years,
        "is_technical": match.is_technical,
        "is_fresher_friendly": match.is_fresher_friendly,
        "graduation_eligible": match.graduation_eligible,
        "location_eligible": match.location_eligible,
        "employment_category": match.employment_category,
        "status": match.status,
        "calculated_at": iso(match.calculated_at),
        "ai_mode": match.ai_mode,
    }
    if include_job and match.job is not None:
        data["job"] = job_out(match.job)
        data["startup"] = startup_out(match.job.startup) if match.job.startup else None
    return data


def email_out(draft: EmailDraft, include_bodies: bool = True) -> dict[str, Any]:
    data = {
        "id": draft.id,
        "startup_id": draft.startup_id,
        "founder_id": draft.founder_id,
        "job_id": draft.job_id,
        "mode": draft.mode,
        "recipient_email": draft.recipient_email,
        "recipient_name": draft.recipient_name,
        "recipient_designation": draft.recipient_designation,
        "company_name": draft.company_name,
        "job_title": draft.job_title,
        "subject": draft.subject,
        "status": draft.status,
        "ai_mode": draft.ai_mode,
        "model": draft.model,
        "generation_count": draft.generation_count,
        "personalization_rationale": draft.personalization_rationale,
        "supporting_sources": draft.supporting_sources or [],
        "repository_links": draft.repository_links or [],
        "match_explanation": draft.match_explanation,
        "evidence_used": draft.evidence_used or [],
        "created_at": iso(draft.created_at),
        "approved_at": iso(draft.approved_at),
        "sent_at": iso(draft.sent_at),
        "replied_at": iso(draft.replied_at),
        "follow_up_due_at": iso(draft.follow_up_due_at),
        "send_error": draft.send_error,
        "is_simulated": (draft.gmail_message_id or "").startswith("simulated:"),
        "gmail_draft_id": draft.gmail_draft_id,
        "delivery_channel": draft.delivery_channel,
        "contact_status": draft.contact_status,
        "contact_page_url": draft.contact_page_url,
        "contact_form_url": draft.contact_form_url,
        "professional_profile_url": draft.professional_profile_url,
        "reply_excerpt": draft.reply_excerpt,
        "can_send": draft.status == "approved" and bool(draft.recipient_email),
    }
    if include_bodies:
        data["body"] = draft.body
        data["original_subject"] = draft.original_subject
        data["original_body"] = draft.original_body
    return data


def notification_out(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "type": n.type,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "severity": n.severity,
        "is_read": n.is_read,
        "meta": n.meta,
        "created_at": iso(n.created_at),
    }


def run_out(run: DiscoveryRun) -> dict[str, Any]:
    return {
        "id": run.id,
        "run_type": run.run_type,
        "status": run.status,
        "triggered_by": run.triggered_by,
        "started_at": iso(run.started_at),
        "finished_at": iso(run.finished_at),
        "duration_seconds": run.duration_seconds,
        "sources_checked": run.sources_checked,
        "sources_failed": run.sources_failed,
        "sources_skipped": run.sources_skipped,
        "companies_discovered": run.companies_discovered,
        "companies_created": run.companies_created,
        "companies_updated": run.companies_updated,
        "jobs_discovered": run.jobs_discovered,
        "jobs_created": run.jobs_created,
        "jobs_updated": run.jobs_updated,
        "stats": run.stats or {},
        "source_summary": run.source_summary or [],
        "errors": run.errors or [],
        "log_excerpt": run.log_excerpt,
    }
