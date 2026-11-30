"""repository portfolio selection (exclude from evidence)

Revision ID: a3d8f1c6b204
Revises: 5f9c2a1b3d70
Create Date: 2026-11-30 10:20:00.000000
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a3d8f1c6b204"
down_revision: Union[str, None] = "5f9c2a1b3d70"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "repositories",
        sa.Column("is_excluded", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column("repositories", sa.Column("excluded_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("repositories", "excluded_at")
    op.drop_column("repositories", "is_excluded")
