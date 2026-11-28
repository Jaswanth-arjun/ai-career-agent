"""founder identity evidence + company-level discovery verdict

Revision ID: 4e8a1f6c2d90
Revises: 3c7d9e1a2b64
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "4e8a1f6c2d90"
down_revision = "3c7d9e1a2b64"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "founders",
        sa.Column("verification_status", sa.String(30), nullable=False, server_default="UNVERIFIED"),
    )
    op.add_column(
        "founders", sa.Column("official_website", sa.String(600), nullable=False, server_default="")
    )
    op.add_column(
        "founders", sa.Column("evidence_url", sa.String(800), nullable=False, server_default="")
    )
    op.add_column(
        "founders", sa.Column("evidence_excerpt", sa.Text(), nullable=False, server_default="")
    )
    op.add_column("founders", sa.Column("discovered_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "founders", sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.create_index("ix_founders_verification_status", "founders", ["verification_status"])

    op.add_column(
        "startup_companies",
        sa.Column("founder_discovery_status", sa.String(40), nullable=False, server_default=""),
    )
    op.add_column(
        "startup_companies", sa.Column("founder_checked_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("startup_companies", sa.Column("founder_checked_urls", sa.JSON(), nullable=True))
    op.create_index(
        "ix_startup_companies_founder_discovery_status",
        "startup_companies",
        ["founder_discovery_status"],
    )

    # Rename the contact status so identity and email verification share one
    # vocabulary (PROFESSIONAL_PROFILE_AVAILABLE -> PROFILE_ONLY).
    op.execute(
        "UPDATE founders SET contact_status = 'PROFILE_ONLY' "
        "WHERE contact_status = 'PROFESSIONAL_PROFILE_AVAILABLE'"
    )
    # Existing rows predate evidence grading: call them UNVERIFIED until the
    # discovery pipeline re-checks them.
    op.execute("UPDATE founders SET verification_status = 'UNVERIFIED' WHERE verification_status = ''")


def downgrade() -> None:
    op.drop_index("ix_startup_companies_founder_discovery_status", table_name="startup_companies")
    op.drop_column("startup_companies", "founder_checked_urls")
    op.drop_column("startup_companies", "founder_checked_at")
    op.drop_column("startup_companies", "founder_discovery_status")
    op.drop_index("ix_founders_verification_status", table_name="founders")
    op.drop_column("founders", "last_verified_at")
    op.drop_column("founders", "discovered_at")
    op.drop_column("founders", "evidence_excerpt")
    op.drop_column("founders", "evidence_url")
    op.drop_column("founders", "official_website")
    op.drop_column("founders", "verification_status")
