from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import GUID, Base, EmbeddingType, JSONType, TimestampMixin, UUIDMixin


class GitHubAccount(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "github_accounts"

    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    login: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    github_user_id: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    avatar_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    profile_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    public_repos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    access_token_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    token_type: Mapped[str] = mapped_column(String(40), default="bearer", nullable=False)
    scopes: Mapped[str] = mapped_column(String(400), default="", nullable=False)
    connected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sync_status: Mapped[str] = mapped_column(String(40), default="never", nullable=False)
    sync_error: Mapped[str] = mapped_column(Text, default="", nullable=False)

    user = relationship("User", back_populates="github_account")
    repositories = relationship("Repository", back_populates="account", cascade="all, delete-orphan")


class Repository(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "repositories"
    __table_args__ = (
        UniqueConstraint("github_account_id", "repo_id", name="uq_repo_account_repo"),
        Index("ix_repo_account_pushed", "github_account_id", "last_pushed_at"),
    )

    github_account_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("github_accounts.id", ondelete="CASCADE"), index=True
    )
    repo_id: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    full_name: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    html_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    homepage: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    demo_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    language: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    languages: Mapped[dict | None] = mapped_column(JSONType(), default=dict)
    topics: Mapped[list | None] = mapped_column(JSONType(), default=list)
    stars: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    forks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    watchers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    open_issues: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    size_kb: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_fork: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(120), default="main", nullable=False)
    readme_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    dependencies: Mapped[list | None] = mapped_column(JSONType(), default=list)
    structure: Mapped[list | None] = mapped_column(JSONType(), default=list)
    commit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    user_commit_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pr_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    issue_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    releases: Mapped[list | None] = mapped_column(JSONType(), default=list)
    owner_login: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    ownership_type: Mapped[str] = mapped_column(String(40), default="owner", nullable=False)
    last_pushed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Users choose which repositories belong to their portfolio; excluded ones are
    # kept in the catalogue but never used as profile/project evidence.
    is_excluded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    excluded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    analysis_status: Mapped[str] = mapped_column(String(40), default="pending", nullable=False)
    evidence: Mapped[dict | None] = mapped_column(JSONType(), nullable=True)

    account = relationship("GitHubAccount", back_populates="repositories")
    intelligence = relationship(
        "ProjectIntelligence", back_populates="repository", uselist=False, cascade="all, delete-orphan"
    )


class ProjectIntelligence(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "project_intelligence"
    __table_args__ = (UniqueConstraint("repository_id", name="uq_project_repo"),)

    repository_id: Mapped[str] = mapped_column(
        GUID(), ForeignKey("repositories.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[str] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    project_name: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    purpose: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technologies: Mapped[list | None] = mapped_column(JSONType(), default=list)
    architecture: Mapped[str] = mapped_column(Text, default="", nullable=False)
    features: Mapped[list | None] = mapped_column(JSONType(), default=list)
    technical_contributions: Mapped[list | None] = mapped_column(JSONType(), default=list)
    business_relevance: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified_claims: Mapped[list | None] = mapped_column(JSONType(), default=list)
    unverified_claims: Mapped[list | None] = mapped_column(JSONType(), default=list)
    ownership_type: Mapped[str] = mapped_column(String(40), default="owner", nullable=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    relevance_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence: Mapped[list | None] = mapped_column(JSONType(), default=list)
    ai_mode: Mapped[str] = mapped_column(String(32), default="heuristic", nullable=False)
    embedding: Mapped[list | None] = mapped_column(EmbeddingType(), nullable=True)

    repository = relationship("Repository", back_populates="intelligence")
