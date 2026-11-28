from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, EmbeddingType, JSONType, TimestampMixin, UUIDMixin


class Job(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "jobs"
    __table_args__ = (
        UniqueConstraint("source", "external_id", name="uq_job_source_external"),
        Index("ix_job_status_verified", "status", "last_verified_at"),
        Index("ix_job_startup_status", "startup_id", "status"),
    )

    startup_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    external_id: Mapped[str] = mapped_column(String(240), nullable=False)
    job_title: Mapped[str] = mapped_column(String(400), nullable=False)
    company_name: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    job_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    department: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    required_skills: Mapped[list | None] = mapped_column(JSONType(), default=list)
    preferred_skills: Mapped[list | None] = mapped_column(JSONType(), default=list)
    experience_required: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    graduation_eligibility: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    salary_range: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    application_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # verified_active | hiring_announcement | historical | potential_opportunity | closed
    status: Mapped[str] = mapped_column(String(40), default="verified_active", nullable=False)
    verification_method: Mapped[str] = mapped_column(String(60), default="api_response", nullable=False)
    source: Mapped[str] = mapped_column(String(60), default="manual", nullable=False, index=True)
    source_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    seniority: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    embedding: Mapped[list | None] = mapped_column(EmbeddingType(), nullable=True)
    raw_data: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    seen_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    startup = relationship("StartupCompany", back_populates="jobs")
    job_matches = relationship("CandidateJobMatch", back_populates="job", cascade="all, delete-orphan")


class HiringSignal(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "hiring_signals"

    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    signal_type: Mapped[str] = mapped_column(String(60), default="job_posting", nullable=False)
    title: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    strength: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    evidence: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)

    startup = relationship("StartupCompany", back_populates="hiring_signals_rel")
