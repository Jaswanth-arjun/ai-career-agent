from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, JSONType, TimestampMixin, UUIDMixin


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    onboarding_step: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    profile = relationship("CandidateProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    settings = relationship("UserSettings", back_populates="user", uselist=False, cascade="all, delete-orphan")
    github_account = relationship("GitHubAccount", back_populates="user", uselist=False, cascade="all, delete-orphan")
    gmail_account = relationship("GmailAccount", back_populates="user", uselist=False, cascade="all, delete-orphan")


class UserSettings(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "user_settings"

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)

    discovery_frequency: Mapped[str] = mapped_column(String(32), default="daily", nullable=False)
    min_match_score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    preferred_locations: Mapped[list | None] = mapped_column(JSONType(), default=list)
    preferred_roles: Mapped[list | None] = mapped_column(JSONType(), default=list)
    employment_types: Mapped[list | None] = mapped_column(JSONType(), default=list)
    remote_only: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    weights_job: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    weights_fit: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)

    notify_high_match: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_new_jobs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email_ready: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_replies: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notify_email_channel: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    auto_generate_emails: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Opt-in: the daily run approves and sends its own drafts to published
    # addresses. Off by default; the approval gate stays for manual drafts.
    auto_send_outreach: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false(), nullable=False
    )
    auto_generate_min_score: Mapped[int] = mapped_column(Integer, default=70, nullable=False)
    email_signature: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    daily_scan_hour: Mapped[int] = mapped_column(Integer, default=8, nullable=False)
    daily_email_limit: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    llm_temperature: Mapped[float] = mapped_column(Float, default=0.6, nullable=False)

    user = relationship("User", back_populates="settings")


class AuditLog(Base, UUIDMixin):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_user_created", "user_id", "created_at"),)

    user_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(300), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SuppressionEntry(Base, UUIDMixin, TimestampMixin):
    """Opt-out / do-not-contact list. Checked before every send."""

    __tablename__ = "suppression_list"
    __table_args__ = (UniqueConstraint("user_id", "email", name="uq_suppression_user_email"),)

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(320), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(200), default="manual", nullable=False)
