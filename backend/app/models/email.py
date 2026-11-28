from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, JSONType, TimestampMixin, UUIDMixin


class EmailDraft(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "email_drafts"
    __table_args__ = (
        UniqueConstraint("user_id", "startup_id", "founder_id", "mode", "dedupe_key", name="uq_email_dedupe"),
        Index("ix_email_user_status", "user_id", "status"),
    )

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    startup_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("startup_companies.id", ondelete="CASCADE"), index=True
    )
    founder_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("founders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    job_id: Mapped[str | None] = mapped_column(GUID(), ForeignKey("jobs.id", ondelete="SET NULL"), nullable=True)
    startup_match_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("candidate_startup_matches.id", ondelete="SET NULL"), nullable=True
    )
    job_match_id: Mapped[str | None] = mapped_column(
        GUID(), ForeignKey("candidate_job_matches.id", ondelete="SET NULL"), nullable=True
    )

    mode: Mapped[str] = mapped_column(String(40), default="founder_outreach", nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(320), default="", nullable=False, index=True)
    recipient_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    recipient_designation: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    company_name: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    job_title: Mapped[str] = mapped_column(String(400), default="", nullable=False)

    subject: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    original_subject: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    original_body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    personalization_rationale: Mapped[str] = mapped_column(Text, default="", nullable=False)
    supporting_sources: Mapped[list | None] = mapped_column(JSONType(), default=list)
    repository_links: Mapped[list | None] = mapped_column(JSONType(), default=list)
    match_explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    evidence_used: Mapped[list | None] = mapped_column(JSONType(), default=list)

    # draft | pending_approval | approved | sent | failed | rejected | suppressed
    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False, index=True)
    ai_mode: Mapped[str] = mapped_column(String(32), default="heuristic", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(40), default="v1", nullable=False)
    generation_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    gmail_message_id: Mapped[str] = mapped_column(String(200), default="", nullable=False, index=True)
    gmail_thread_id: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    gmail_draft_id: Mapped[str] = mapped_column(
        String(200), default="", server_default=text("''"), nullable=False
    )
    # email | contact_form | professional_profile | manual
    delivery_channel: Mapped[str] = mapped_column(
        String(40), default="email", server_default="email", nullable=False
    )
    contact_status: Mapped[str] = mapped_column(
        String(60), default="", server_default=text("''"), nullable=False
    )
    contact_page_url: Mapped[str] = mapped_column(
        String(800), default="", server_default=text("''"), nullable=False
    )
    contact_form_url: Mapped[str] = mapped_column(
        String(800), default="", server_default=text("''"), nullable=False
    )
    professional_profile_url: Mapped[str] = mapped_column(
        String(800), default="", server_default=text("''"), nullable=False
    )
    send_error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    replied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reply_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)

    startup_match = relationship("CandidateStartupMatch", back_populates="emails")
    job_match = relationship("CandidateJobMatch", back_populates="emails")
    logs = relationship("EmailLog", back_populates="draft", cascade="all, delete-orphan")


class EmailLog(Base, UUIDMixin):
    __tablename__ = "email_logs"

    draft_id: Mapped[str] = mapped_column(GUID(), ForeignKey("email_drafts.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="ok", nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    provider_response: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    draft = relationship("EmailDraft", back_populates="logs")


class GmailAccount(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "gmail_accounts"

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    email_address: Mapped[str] = mapped_column(String(320), default="", nullable=False)
    access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    refresh_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_expiry: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scopes: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    send_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="gmail_account")
