"""Alembic environment.

The database URL and metadata come from the application itself, so migrations
always match the models. Custom portable column types (GUID / JSONType /
EmbeddingType) are rendered by name rather than expanded, keeping a single
migration valid on both PostgreSQL and SQLite.
"""
from __future__ import annotations

import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

# Make the backend package importable when Alembic is invoked from backend/.
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.core.config import settings  # noqa: E402
from app.db.base import Base, EmbeddingType, GUID, JSONType  # noqa: E402
import app.models  # noqa: E402,F401  (registers every table)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Escape % because ConfigParser treats it specially.
config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))

target_metadata = Base.metadata


def render_item(type_: str, obj, autogen_context) -> str | bool:
    if type_ == "type":
        if isinstance(obj, GUID):
            return "app.db.base.GUID()"
        if isinstance(obj, EmbeddingType):
            return f"app.db.base.EmbeddingType(dim={obj.dim})"
        if isinstance(obj, JSONType):
            return "app.db.base.JSONType()"
    return False


def _configure(**kwargs) -> None:
    context.configure(
        target_metadata=target_metadata,
        render_item=render_item,
        compare_type=True,
        compare_server_default=True,
        **kwargs,
    )


def run_migrations_offline() -> None:
    _configure(
        url=settings.database_url,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = create_engine(settings.database_url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        if settings.is_postgres and settings.pgvector_enabled:
            from sqlalchemy import text

            try:
                connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                connection.commit()
            except Exception:  # noqa: BLE001 - pgvector is optional
                connection.rollback()
                print("pgvector extension unavailable; embeddings will use JSONB")
        _configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
