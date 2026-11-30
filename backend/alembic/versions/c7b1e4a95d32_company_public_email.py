"""company published contact email

Revision ID: c7b1e4a95d32
Revises: a3d8f1c6b204
Create Date: 2026-11-30

A company's own published address (contact/imprint page) is stored on the
company, not on a founder, so a shared mailbox is never presented as a named
person's email.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy import inspect

revision = "c7b1e4a95d32"
down_revision = "a3d8f1c6b204"
branch_labels = None
depends_on = None


def _columns() -> set[str]:
    return {column["name"] for column in inspect(op.get_bind()).get_columns("startup_companies")}


def upgrade() -> None:
    # ``init_db`` tops up missing columns on a dev database, so this migration
    # must not assume the columns are absent.
    present = _columns()
    if "public_email" not in present:
        op.add_column(
            "startup_companies",
            sa.Column("public_email", sa.String(length=320), nullable=False, server_default=""),
        )
    if "email_source" not in present:
        op.add_column(
            "startup_companies",
            sa.Column("email_source", sa.String(length=300), nullable=False, server_default=""),
        )


def downgrade() -> None:
    present = _columns()
    if "email_source" in present:
        op.drop_column("startup_companies", "email_source")
    if "public_email" in present:
        op.drop_column("startup_companies", "public_email")
