"""founder fetch log, extraction method and separate verification axes

Revision ID: 5f9c2a1b3d70
Revises: 4e8a1f6c2d90
Create Date: 2026-11-28 22:10:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5f9c2a1b3d70"
down_revision: Union[str, None] = "4e8a1f6c2d90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("startup_companies", sa.Column("founder_fetch_log", sa.JSON(), nullable=True))
    op.add_column(
        "startup_companies",
        sa.Column(
            "founder_extraction_method",
            sa.String(length=30),
            nullable=False,
            server_default="",
        ),
    )
    op.add_column(
        "founders",
        sa.Column(
            "designation_verification_status",
            sa.String(length=30),
            nullable=False,
            server_default="UNVERIFIED",
        ),
    )
    op.add_column(
        "founders",
        sa.Column(
            "profile_verification_status",
            sa.String(length=30),
            nullable=False,
            server_default="NOT_FOUND",
        ),
    )
    op.add_column(
        "founders",
        sa.Column(
            "extraction_method",
            sa.String(length=30),
            nullable=False,
            server_default="",
        ),
    )


def downgrade() -> None:
    op.drop_column("founders", "extraction_method")
    op.drop_column("founders", "profile_verification_status")
    op.drop_column("founders", "designation_verification_status")
    op.drop_column("startup_companies", "founder_extraction_method")
    op.drop_column("startup_companies", "founder_fetch_log")
