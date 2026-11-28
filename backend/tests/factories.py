"""Synthetic data builders for service-level tests."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    CandidateProfile,
    CandidateSkill,
    Founder,
    GitHubAccount,
    Job,
    ProjectIntelligence,
    Repository,
    StartupCompany,
    User,
)
from app.services.text import hashing_embedding, normalize_skill, skill_category


def get_user(db: Session, email: str) -> User:
    return db.execute(select(User).where(User.email == email)).scalar_one()


def make_profile(
    db: Session,
    user_id: str,
    skills: list[str] | None = None,
    *,
    preferred_roles: list[str] | None = None,
    preferred_locations: list[str] | None = None,
    employment_types: list[str] | None = None,
    graduation_year: int = 2027,
    years_experience: float = 0.6,
) -> CandidateProfile:
    profile = db.execute(select(CandidateProfile).where(CandidateProfile.user_id == user_id)).scalar_one_or_none()
    if profile is None:
        profile = CandidateProfile(user_id=user_id)
        db.add(profile)
        db.flush()
    profile.full_name = "Nelluru Jaswanth"
    profile.headline = "Full stack developer building with Java, Spring Boot and React"
    profile.summary = "Computer Science student building REST APIs and AI-powered web apps."
    profile.location = "Hyderabad, India"
    profile.graduation_year = graduation_year
    profile.years_experience = years_experience
    profile.preferred_roles = preferred_roles or ["Full Stack Developer", "Software Engineering Intern"]
    profile.preferred_locations = preferred_locations or ["Bangalore", "Hyderabad", "Remote"]
    profile.employment_types = employment_types or ["Internship", "Remote"]
    profile.profile_completeness = 80
    for name in skills or []:
        key = normalize_skill(name)
        exists = db.execute(
            select(CandidateSkill).where(CandidateSkill.profile_id == profile.id, CandidateSkill.name_normalized == key)
        ).scalar_one_or_none()
        if exists:
            continue
        db.add(
            CandidateSkill(
                profile_id=profile.id,
                name=name,
                name_normalized=key,
                category=skill_category(name),
                evidence_sources=["resume", "github"],
                verified=True,
                confidence=0.9,
            )
        )
    db.flush()
    profile.embedding = hashing_embedding(
        " ".join([profile.summary or "", " ".join(skills or []), " ".join(profile.preferred_roles or [])])
    )
    db.flush()
    return profile


def add_project(
    db: Session,
    user_id: str,
    name: str,
    technologies: list[str],
    description: str = "",
    url: str = "https://github.com/example/project",
    quality: float = 78.0,
    is_fork: bool = False,
) -> Repository:
    account = db.execute(select(GitHubAccount).where(GitHubAccount.user_id == user_id)).scalar_one_or_none()
    if account is None:
        account = GitHubAccount(user_id=user_id, login="test-dev", connected_at=datetime.now(timezone.utc))
        db.add(account)
        db.flush()
    repo = Repository(
        github_account_id=account.id,
        repo_id=f"{name}-{len(account.repositories)}",
        name=name,
        full_name=f"test-dev/{name}",
        description=description,
        html_url=url,
        language=technologies[0] if technologies else "",
        languages={t: 100 for t in technologies},
        topics=[],
        is_fork=is_fork,
        ownership_type="forked" if is_fork else "owner",
        readme_excerpt=description,
        dependencies=[],
        structure=["README.md"],
        analysis_status="analyzed",
        analyzed_at=datetime.now(timezone.utc),
        last_pushed_at=datetime.now(timezone.utc),
    )
    db.add(repo)
    db.flush()
    intel = ProjectIntelligence(
        repository_id=repo.id,
        user_id=user_id,
        project_name=name,
        description=description or f"{name} project",
        purpose=description,
        technologies=technologies,
        architecture="React frontend + REST backend (inferred)",
        features=["feature one", "feature two"],
        technical_contributions=[f"Built the {name} service end to end"],
        business_relevance="Relevant to full-stack product engineering roles.",
        verified_claims=["Repository exists", "Languages detected via API"],
        unverified_claims=["README claims not individually verified"],
        ownership_type="forked" if is_fork else "owner",
        quality_score=quality,
        relevance_score=70.0,
        ai_mode="heuristic",
        embedding=hashing_embedding(f"{name} {description} {' '.join(technologies)}"),
    )
    db.add(intel)
    db.flush()
    return repo


def make_company(
    db: Session,
    name: str,
    technologies: list[str] | None = None,
    description: str = "AI-powered automation platform for operations teams.",
    location: str = "Bangalore, India",
    website: str = "https://example-startup.test",
    stage: str = "YC S24",
) -> StartupCompany:
    from app.services.text import slugify

    company = db.execute(select(StartupCompany).where(StartupCompany.slug == slugify(name))).scalar_one_or_none()
    if company:
        return company
    company = StartupCompany(
        slug=slugify(name),
        name=name,
        website=website,
        domain=website.replace("https://", ""),
        industry="artificial intelligence",
        description=description,
        product=description,
        location=location,
        company_stage=stage,
        technologies=technologies or ["Python", "FastAPI", "React", "PostgreSQL"],
        source_urls=[website],
        discovery_source="test",
        verification_status="verified_live",
        is_active=True,
        last_researched_at=datetime.now(timezone.utc),
        embedding=hashing_embedding(f"{name} {description} {' '.join(technologies or [])}"),
    )
    db.add(company)
    db.flush()
    return company


def make_job(
    db: Session,
    company: StartupCompany,
    title: str = "Software Engineer Intern",
    required: list[str] | None = None,
    status: str = "verified_active",
    location: str = "Bangalore, India",
    description: str = "",
) -> Job:
    reqs = required or ["Python", "React", "REST API", "SQL"]
    body = description or (
        f"We are looking for a {title} to build product features. Requirements: {', '.join(reqs)}. "
        "You will work with our engineering team on customer-facing features."
    )
    job = Job(
        startup_id=company.id,
        external_id=f"test-{company.slug}-{title}-{len(company.jobs)}",
        job_title=title,
        company_name=company.name,
        job_description=body,
        required_skills=reqs,
        preferred_skills=[],
        experience_required="0-1 years",
        employment_type="Internship",
        location=location,
        is_remote=False,
        application_url=f"{company.website}/careers/1",
        last_verified_at=datetime.now(timezone.utc),
        status=status,
        verification_method="ats_api",
        source="greenhouse",
        source_url=f"{company.website}/careers/1",
        is_active=status in {"verified_active", "hiring_announcement"},
        embedding=hashing_embedding(f"{title} {body}"),
    )
    db.add(job)
    db.flush()
    return job


def make_founder(
    db: Session,
    company: StartupCompany,
    name: str = "Asha Rao",
    designation: str = "Co-founder & CTO",
    email: str = "",
    rank: int = 2,
) -> Founder:
    founder = Founder(
        startup_id=company.id,
        name=name,
        name_normalized=name.lower(),
        designation=designation,
        company=company.name,
        public_email=email,
        email_verification_status="public_listed" if email else "unavailable",
        email_source="listed on company about page" if email else "",
        seniority_rank=rank,
        source_urls=[company.website or ""],
        verified=bool(email),
    )
    db.add(founder)
    db.flush()
    return founder
