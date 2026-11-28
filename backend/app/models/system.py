from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, JSONType, TimestampMixin, UUIDMixin


class Notification(Base, UUIDMixin):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notification_user_read", "user_id", "is_read", "created_at"),)

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    link: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SavedStartup(Base, UUIDMixin):
    __tablename__ = "saved_startups"
    __table_args__ = (UniqueConstraint("user_id", "startup_id", name="uq_saved_user_startup"),)

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DismissedMatch(Base, UUIDMixin):
    __tablename__ = "dismissed_matches"
    __table_args__ = (UniqueConstraint("user_id", "startup_id", name="uq_dismissed_user_startup"),)

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DiscoveryRun(Base, UUIDMixin):
    __tablename__ = "discovery_runs"

    run_type: Mapped[str] = mapped_column(String(60), default="daily", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="running", nullable=False, index=True)
    triggered_by: Mapped[str] = mapped_column(String(60), default="scheduler", nullable=False)
    user_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sources_checked: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sources_failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sources_skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    companies_discovered: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    companies_created: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    companies_updated: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    jobs_discovered: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    jobs_created: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    jobs_updated: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    stats: Mapped[dict | None] = mapped_column(JSONType(), default=dict)
    source_summary: Mapped[list | None] = mapped_column(JSONType(), default=list)
    errors: Mapped[list | None] = mapped_column(JSONType(), default=list)
    log_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)


class IntegrationStatus(Base, UUIDMixin, TimestampMixin):
    """Operational health of each external data source, surfaced in the UI."""

    __tablename__ = "integration_status"
    __table_args__ = (UniqueConstraint("name", name="uq_integration_name"),)

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="source", nullable=False)
    state: Mapped[str] = mapped_column(String(30), default="unknown", nullable=False)
    requires_credentials: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    configured: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    items_last_run: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
