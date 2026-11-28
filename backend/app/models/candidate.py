from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, EmbeddingType, JSONType, TimestampMixin, UUIDMixin


class CandidateProfile(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "candidate_profiles"

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    full_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    headline: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    about: Mapped[str] = mapped_column(Text, default="", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    country: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    linkedin_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    portfolio_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    public_email: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(60), default="", nullable=False)

    graduation_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    years_experience: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    seniority: Mapped[str] = mapped_column(String(60), default="student", nullable=False)
    career_goal: Mapped[str] = mapped_column(Text, default="", nullable=False)
    professional_interests: Mapped[list | None] = mapped_column(JSONType(), default=list)
    languages: Mapped[list | None] = mapped_column(JSONType(), default=list)
    achievements: Mapped[list | None] = mapped_column(JSONType(), default=list)
    publications: Mapped[list | None] = mapped_column(JSONType(), default=list)
    interests: Mapped[list | None] = mapped_column(JSONType(), default=list)

    preferred_roles: Mapped[list | None] = mapped_column(JSONType(), default=list)
    preferred_locations: Mapped[list | None] = mapped_column(JSONType(), default=list)
    employment_types: Mapped[list | None] = mapped_column(JSONType(), default=list)
    salary_expectation: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    availability: Mapped[str] = mapped_column(String(120), default="", nullable=False)

    resume_filename: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    linkedin_source: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    linkedin_raw: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    manual_overrides: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    data_sources: Mapped[list | None] = mapped_column(JSONType(), default=list)

    profile_completeness: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding: Mapped[list | None] = mapped_column(EmbeddingType(), nullable=True)
    embedding_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analysis: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="heuristic", nullable=False)

    user = relationship("User", back_populates="profile")
    skills = relationship("CandidateSkill", back_populates="profile", cascade="all, delete-orphan")
    education = relationship("Education", back_populates="profile", cascade="all, delete-orphan")
    experiences = relationship("Experience", back_populates="profile", cascade="all, delete-orphan")
    certifications = relationship("Certification", back_populates="profile", cascade="all, delete-orphan")


class CandidateSkill(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "candidate_skills"
    __table_args__ = (UniqueConstraint("profile_id", "name_normalized", name="uq_skill_profile_name"),)

    profile_id: Mapped[str] = mapped_column(GUID(), ForeignKey("candidate_profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_normalized: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(60), default="general", nullable=False)
    proficiency: Mapped[str] = mapped_column(String(30), default="working", nullable=False)
    years: Mapped[float | None] = mapped_column(Float, nullable=True)
    evidence_sources: Mapped[list | None] = mapped_column(JSONType(), default=list)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)

    profile = relationship("CandidateProfile", back_populates="skills")


class Education(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "education"

    profile_id: Mapped[str] = mapped_column(GUID(), ForeignKey("candidate_profiles.id", ondelete="CASCADE"), index=True)
    institution: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    degree: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    field_of_study: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    start_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    grade: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)

    profile = relationship("CandidateProfile", back_populates="education")


class Experience(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "experiences"
    __table_args__ = (Index("ix_experience_profile_start", "profile_id", "start_date"),)

    profile_id: Mapped[str] = mapped_column(GUID(), ForeignKey("candidate_profiles.id", ondelete="CASCADE"), index=True)
    company: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    title: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(60), default="internship", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    highlights: Mapped[list | None] = mapped_column(JSONType(), default=list)
    technologies: Mapped[list | None] = mapped_column(JSONType(), default=list)
    source: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)

    profile = relationship("CandidateProfile", back_populates="experiences")


class Certification(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "certifications"

    profile_id: Mapped[str] = mapped_column(GUID(), ForeignKey("candidate_profiles.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    issuer: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    credential_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(40), default="manual", nullable=False)

    profile = relationship("CandidateProfile", back_populates="certifications")
