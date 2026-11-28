"""contact, match-quality and opening-check columns

Adds columns that the ORM models already declared but no migration created, so
`alembic upgrade head` produces a schema that matches the models. Without this,
every discovery upsert failed with "no such column: startup_companies.opening_checks".

Revision ID: 9b1f2c7d4a55
Revises: 122f0d06dc57
Create Date: 2026-11-28 18:30:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.db.base


revision: str = "9b1f2c7d4a55"
down_revision: Union[str, None] = "122f0d06dc57"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ---- email_drafts: delivery channel and contact fallbacks ----
    op.add_column(
        "email_drafts",
        sa.Column("delivery_channel", sa.String(length=40), nullable=False, server_default="email"),
    )
    op.add_column(
        "email_drafts",
        sa.Column("contact_status", sa.String(length=60), nullable=False, server_default=""),
    )
    op.add_column(
        "email_drafts",
        sa.Column("contact_page_url", sa.String(length=800), nullable=False, server_default=""),
    )
    op.add_column(
        "email_drafts",
        sa.Column("contact_form_url", sa.String(length=800), nullable=False, server_default=""),
    )
    op.add_column(
        "email_drafts",
        sa.Column("professional_profile_url", sa.String(length=800), nullable=False, server_default=""),
    )
    op.add_column(
        "email_drafts",
        sa.Column("gmail_draft_id", sa.String(length=200), nullable=False, server_default=""),
    )

    # ---- candidate_startup_matches: quality tier and evidence gaps ----
    op.add_column(
        "candidate_startup_matches",
        sa.Column("quality_tier", sa.String(length=30), nullable=False, server_default="unrated"),
    )
    op.add_column(
        "candidate_startup_matches", sa.Column("quality_reasons", app.db.base.JSONType(), nullable=True)
    )
    op.add_column(
        "candidate_startup_matches", sa.Column("evidence_gaps", app.db.base.JSONType(), nullable=True)
    )
    op.create_index(
        op.f("ix_candidate_startup_matches_quality_tier"),
        "candidate_startup_matches",
        ["quality_tier"],
        unique=False,
    )

    # ---- candidate_job_matches: eligibility and recommendation states ----
    op.add_column(
        "candidate_job_matches",
        sa.Column("recommendation_status", sa.String(length=30), nullable=False, server_default="recommended"),
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("quality_tier", sa.String(length=30), nullable=False, server_default="unrated"),
    )
    op.add_column(
        "candidate_job_matches", sa.Column("rejection_reasons", app.db.base.JSONType(), nullable=True)
    )
    op.add_column(
        "candidate_job_matches", sa.Column("recommendation_reasons", app.db.base.JSONType(), nullable=True)
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("seniority_level", sa.String(length=40), nullable=False, server_default=""),
    )
    op.add_column(
        "candidate_job_matches", sa.Column("required_experience_years", sa.Float(), nullable=True)
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("is_technical", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("is_fresher_friendly", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "candidate_job_matches", sa.Column("graduation_eligible", sa.Boolean(), nullable=True)
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("employment_category", sa.String(length=40), nullable=False, server_default="unknown"),
    )
    op.create_index(
        op.f("ix_candidate_job_matches_recommendation_status"),
        "candidate_job_matches",
        ["recommendation_status"],
        unique=False,
    )

    # ---- startup_companies: per-run opening checks evidence ----
    op.add_column(
        "startup_companies", sa.Column("opening_checks", app.db.base.JSONType(), nullable=True)
    )

    # ---- founders: contact status and fallback channels ----
    op.add_column(
        "founders",
        sa.Column("contact_status", sa.String(length=60), nullable=False, server_default="CONTACT_NOT_FOUND"),
    )
    op.add_column(
        "founders",
        sa.Column("contact_page_url", sa.String(length=800), nullable=False, server_default=""),
    )
    op.add_column(
        "founders",
        sa.Column("contact_form_url", sa.String(length=800), nullable=False, server_default=""),
    )
    op.add_column(
        "founders",
        sa.Column("unverified_email", sa.String(length=320), nullable=False, server_default=""),
    )
    op.create_index(
        op.f("ix_founders_contact_status"), "founders", ["contact_status"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_founders_contact_status"), table_name="founders")
    op.drop_column("founders", "unverified_email")
    op.drop_column("founders", "contact_form_url")
    op.drop_column("founders", "contact_page_url")
    op.drop_column("founders", "contact_status")

    op.drop_column("startup_companies", "opening_checks")

    op.drop_index(op.f("ix_candidate_job_matches_recommendation_status"), table_name="candidate_job_matches")
    op.drop_column("candidate_job_matches", "employment_category")
    op.drop_column("candidate_job_matches", "graduation_eligible")
    op.drop_column("candidate_job_matches", "is_fresher_friendly")
    op.drop_column("candidate_job_matches", "is_technical")
    op.drop_column("candidate_job_matches", "required_experience_years")
    op.drop_column("candidate_job_matches", "seniority_level")
    op.drop_column("candidate_job_matches", "recommendation_reasons")
    op.drop_column("candidate_job_matches", "rejection_reasons")
    op.drop_column("candidate_job_matches", "quality_tier")
    op.drop_column("candidate_job_matches", "recommendation_status")

    op.drop_index(op.f("ix_candidate_startup_matches_quality_tier"), table_name="candidate_startup_matches")
    op.drop_column("candidate_startup_matches", "evidence_gaps")
    op.drop_column("candidate_startup_matches", "quality_reasons")
    op.drop_column("candidate_startup_matches", "quality_tier")

    op.drop_column("email_drafts", "gmail_draft_id")
    op.drop_column("email_drafts", "professional_profile_url")
    op.drop_column("email_drafts", "contact_form_url")
    op.drop_column("email_drafts", "contact_page_url")
    op.drop_column("email_drafts", "contact_status")
    op.drop_column("email_drafts", "delivery_channel")
