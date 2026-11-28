from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, false, text, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, JSONType, TimestampMixin, UUIDMixin


class CandidateStartupMatch(Base, UUIDMixin, TimestampMixin):
    """Startup-level fit (works with or without a published vacancy)."""

    __tablename__ = "candidate_startup_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "startup_id", name="uq_startup_match_user_startup"),
        Index("ix_startup_match_user_score", "user_id", "score"),
    )

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    subscores: Mapped[dict | None] = mapped_column(JSONType(), default=dict)
    opportunity_type: Mapped[str] = mapped_column(String(40), default="potential_fit", nullable=False)
    potential_role: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    relevant_skills: Mapped[list | None] = mapped_column(JSONType(), default=list)
    relevant_projects: Mapped[list | None] = mapped_column(JSONType(), default=list)
    potential_contributions: Mapped[list | None] = mapped_column(JSONType(), default=list)
    supporting_evidence: Mapped[list | None] = mapped_column(JSONType(), default=list)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    skill_gaps: Mapped[list | None] = mapped_column(JSONType(), default=list)
    has_active_job: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    active_job_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    # excellent | strong | moderate | weak | not_relevant
    quality_tier: Mapped[str] = mapped_column(
        String(30), default="unrated", server_default="unrated", nullable=False, index=True
    )
    quality_reasons: Mapped[list | None] = mapped_column(JSONType(), default=list)
    evidence_gaps: Mapped[list | None] = mapped_column(JSONType(), default=list)
    # new | saved | dismissed | contacted
    status: Mapped[str] = mapped_column(String(30), default="new", nullable=False, index=True)
    is_new: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    weights_version: Mapped[str] = mapped_column(String(40), default="v1", nullable=False)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="heuristic", nullable=False)

    startup = relationship("StartupCompany", back_populates="startup_matches")
    emails = relationship("EmailDraft", back_populates="startup_match")


class CandidateJobMatch(Base, UUIDMixin, TimestampMixin):
    """Job-level match for a specific verified vacancy."""

    __tablename__ = "candidate_job_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_job_match_user_job"),
        Index("ix_job_match_user_score", "user_id", "score"),
    )

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    job_id: Mapped[str] = mapped_column(GUID(), ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    subscores: Mapped[dict | None] = mapped_column(JSONType(), default=dict)
    matched_skills: Mapped[list | None] = mapped_column(JSONType(), default=list)
    missing_skills: Mapped[list | None] = mapped_column(JSONType(), default=list)
    relevant_projects: Mapped[list | None] = mapped_column(JSONType(), default=list)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    eligibility_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    has_vacancy: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    # recommended | caution | rejected
    recommendation_status: Mapped[str] = mapped_column(
        String(30), default="recommended", server_default="recommended", nullable=False, index=True
    )
    # excellent | strong | moderate | weak | not_relevant
    quality_tier: Mapped[str] = mapped_column(
        String(30), default="unrated", server_default="unrated", nullable=False
    )
    rejection_reasons: Mapped[list | None] = mapped_column(JSONType(), default=list)
    recommendation_reasons: Mapped[list | None] = mapped_column(JSONType(), default=list)
    seniority_level: Mapped[str] = mapped_column(
        String(40), default="", server_default=text("''"), nullable=False
    )
    role_family: Mapped[str] = mapped_column(
        String(40), default="other", server_default="other", nullable=False
    )
    required_experience_years: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_technical: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )
    is_fresher_friendly: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    graduation_eligible: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    location_eligible: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )
    employment_category: Mapped[str] = mapped_column(
        String(40), default="unknown", server_default="unknown", nullable=False
    )
    status: Mapped[str] = mapped_column(String(30), default="new", nullable=False, index=True)
    calculated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="heuristic", nullable=False)

    job = relationship("Job", back_populates="job_matches")
    emails = relationship("EmailDraft", back_populates="job_match")
