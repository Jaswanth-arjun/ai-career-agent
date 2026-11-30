"""Engine + session management. Sync SQLAlchemy 2.0 (works for API and Celery)."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.base import Base

connect_args: dict = {}
if settings.database_url.startswith("sqlite"):
    db_path = settings.database_url.split("///", 1)[-1]
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False, "timeout": 30}

engine = create_engine(
    settings.database_url,
    echo=settings.db_echo,
    future=True,
    pool_pre_ping=True,
    connect_args=connect_args,
)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _record):  # pragma: no cover
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Iterator[Session]:
    """FastAPI dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for workers and scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db() -> None:
    """Create tables (dev / first run). Alembic owns production schema."""
    import app.models  # noqa: F401  (register metadata)

    if settings.is_postgres and settings.pgvector_enabled:
        from sqlalchemy import text

        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        except Exception:  # noqa: BLE001 - pgvector is optional
            # Embeddings fall back to JSONB on servers without the extension.
            pass
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()


def _add_missing_columns() -> None:
    """``create_all`` never alters an existing table.

    Columns introduced after a database was first created are added here so an
    existing dev/SQLite or PostgreSQL database keeps working without a manual
    Alembic history repair. Additive, nullable/defaulted columns only.
    """
    from sqlalchemy import inspect, text

    additions: dict[str, dict[str, str]] = {
        "repositories": {
            "is_excluded": "BOOLEAN NOT NULL DEFAULT FALSE",
            "excluded_at": "TIMESTAMP",
        },
        "startup_companies": {
            "public_email": "VARCHAR(320) NOT NULL DEFAULT ''",
            "email_source": "VARCHAR(300) NOT NULL DEFAULT ''",
        },
        "user_settings": {
            "auto_send_outreach": "BOOLEAN NOT NULL DEFAULT FALSE",
        },
    }
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    for table_name, columns in additions.items():
        if table_name not in existing_tables:
            continue
        present = {column["name"] for column in inspector.get_columns(table_name)}
        for column_name, ddl in columns.items():
            if column_name in present:
                continue
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}"))
