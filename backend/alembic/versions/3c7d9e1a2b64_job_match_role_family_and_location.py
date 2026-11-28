"""job match role family and location eligibility

Revision ID: 3c7d9e1a2b64
Revises: 9b1f2c7d4a55
Create Date: 2026-11-28 18:30:05.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "3c7d9e1a2b64"
down_revision: Union[str, None] = "9b1f2c7d4a55"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "candidate_job_matches",
        sa.Column("role_family", sa.String(length=40), nullable=False, server_default="other"),
    )
    op.add_column(
        "candidate_job_matches",
        sa.Column("location_eligible", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("candidate_job_matches", "location_eligible")
    op.drop_column("candidate_job_matches", "role_family")
