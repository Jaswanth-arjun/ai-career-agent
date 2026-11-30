"""opt-in automatic sending of the daily drafts

Revision ID: d2a6f8c01b47
Revises: c7b1e4a95d32
Create Date: 2026-11-30
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "d2a6f8c01b47"
down_revision = "c7b1e4a95d32"
branch_labels = None
depends_on = None


def _columns() -> set[str]:
    return {column["name"] for column in inspect(op.get_bind()).get_columns("user_settings")}


def upgrade() -> None:
    # init_db may have added the column already; stay idempotent.
    if "auto_send_outreach" not in _columns():
        op.add_column(
            "user_settings",
            sa.Column("auto_send_outreach", sa.Boolean(), nullable=False, server_default=sa.false()),
        )


def downgrade() -> None:
    if "auto_send_outreach" in _columns():
        op.drop_column("user_settings", "auto_send_outreach")
