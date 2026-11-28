from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, EmbeddingType, JSONType, TimestampMixin, UUIDMixin


class StartupCompany(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "startup_companies"
    __table_args__ = (
        Index("ix_startup_industry", "industry"),
        Index("ix_startup_researched", "last_researched_at"),
    )

    slug: Mapped[str] = mapped_column(String(240), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    legal_name: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    website: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    domain: Mapped[str] = mapped_column(String(240), default="", nullable=False, index=True)
    logo_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    industry: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    product: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_market: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    country: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    company_size: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    company_stage: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    founded_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    technologies: Mapped[list | None] = mapped_column(JSONType(), default=list)
    funding_information: Mapped[list | None] = mapped_column(JSONType(), default=list)
    recent_launches: Mapped[list | None] = mapped_column(JSONType(), default=list)
    growth_signals: Mapped[list | None] = mapped_column(JSONType(), default=list)
    hiring_signals: Mapped[list | None] = mapped_column(JSONType(), default=list)
    careers_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    ats_type: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    ats_token: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    source_urls: Mapped[list | None] = mapped_column(JSONType(), default=list)
    discovery_source: Mapped[str] = mapped_column(String(80), default="manual", nullable=False, index=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="unverified", nullable=False)
    # ACTIVE_JOB_FOUND | HIRING_SIGNAL_FOUND | NO_PUBLIC_OPENING_FOUND | VERIFICATION_REQUIRED
    hiring_status: Mapped[str] = mapped_column(
        String(40), default="VERIFICATION_REQUIRED", server_default="VERIFICATION_REQUIRED", nullable=False, index=True
    )
    website_verified: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false(), nullable=False)
    last_job_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_researched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    research_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    embedding: Mapped[list | None] = mapped_column(EmbeddingType(), nullable=True)
    raw_data: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)

    sources = relationship("StartupSource", back_populates="startup", cascade="all, delete-orphan")
    products = relationship("StartupProduct", back_populates="startup", cascade="all, delete-orphan")
    technologies_rel = relationship("StartupTechnology", back_populates="startup", cascade="all, delete-orphan")
    founders = relationship("Founder", back_populates="startup", cascade="all, delete-orphan")
    jobs = relationship("Job", back_populates="startup", cascade="all, delete-orphan")
    hiring_signals_rel = relationship("HiringSignal", back_populates="startup", cascade="all, delete-orphan")
    startup_matches = relationship("CandidateStartupMatch", back_populates="startup", cascade="all, delete-orphan")


class StartupSource(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "startup_sources"

    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    source_type: Mapped[str] = mapped_column(String(60), default="website", nullable=False)
    url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    raw_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)

    startup = relationship("StartupCompany", back_populates="sources")


class StartupProduct(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "startup_products"

    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    launched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)

    startup = relationship("StartupCompany", back_populates="products")


class StartupTechnology(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "startup_technologies"
    __table_args__ = (UniqueConstraint("startup_id", "name", name="uq_startup_tech_name"),)

    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(60), default="general", nullable=False)
    evidence_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.4, nullable=False)

    startup = relationship("StartupCompany", back_populates="technologies_rel")


class Founder(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "founders"
    __table_args__ = (
        Index("ix_founder_startup_rank", "startup_id", "seniority_rank"),
        UniqueConstraint("startup_id", "name_normalized", name="uq_founder_startup_name"),
    )

    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    name_normalized: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    designation: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    company: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    public_profile_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    public_email: Mapped[str] = mapped_column(String(320), default="", nullable=False, index=True)
    email_verification_status: Mapped[str] = mapped_column(String(60), default="unavailable", nullable=False)
    email_source: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    seniority_rank: Mapped[int] = mapped_column(Integer, default=9, nullable=False)
    source_urls: Mapped[list | None] = mapped_column(JSONType(), default=list)
    research_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    location: Mapped[str] = mapped_column(String(240), default="", nullable=False)

    startup = relationship("StartupCompany", back_populates="founders")
    contacts = relationship("FounderContact", back_populates="founder", cascade="all, delete-orphan")


class FounderContact(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "founder_contacts"

    founder_id: Mapped[str] = mapped_column(GUID(), ForeignKey("founders.id", ondelete="CASCADE"), index=True)
    contact_type: Mapped[str] = mapped_column(String(40), default="email", nullable=False)
    value: Mapped[str] = mapped_column(String(600), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(60), default="unverified", nullable=False)
    source_url: Mapped[str] = mapped_column(String(800), default="", nullable=False)
    is_public: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    founder = relationship("Founder", back_populates="contacts")
