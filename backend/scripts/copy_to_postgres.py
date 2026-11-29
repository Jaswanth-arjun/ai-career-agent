"""Copy the development SQLite database into PostgreSQL and verify every table.

Usage (from backend/):
    python -m scripts.copy_to_postgres \
        --source "sqlite:///./data/career_agent.db" \
        --target "postgresql+psycopg://career:career@127.0.0.1:5432/career_agent" \
        [--dry-run]

The target schema must already exist (`alembic upgrade head`). Rows are inserted in
dependency order and the row count of every table is compared afterwards.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, func, select  # noqa: E402

import app.models  # noqa: F401,E402 - registers every table on Base.metadata
from app.db.base import Base  # noqa: E402

CHUNK = 500


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--target", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    src = create_engine(args.source, future=True)
    dst = create_engine(args.target, future=True)

    tables = list(Base.metadata.sorted_tables)
    totals: dict[str, tuple[int, int]] = {}

    if not args.dry_run:
        with dst.begin() as conn:
            for table in reversed(tables):
                conn.execute(table.delete())

    for table in tables:
        with src.connect() as sconn:
            rows = [dict(r._mapping) for r in sconn.execute(select(table))]
        if not args.dry_run and rows:
            with dst.begin() as dconn:
                for start in range(0, len(rows), CHUNK):
                    dconn.execute(table.insert(), rows[start : start + CHUNK])
        with dst.connect() as dconn:
            target_count = dconn.execute(select(func.count()).select_from(table)).scalar_one()
        totals[table.name] = (len(rows), target_count)
        flag = "" if target_count == len(rows) else "  <-- MISMATCH"
        print(f"{table.name:<32} source={len(rows):<7} target={target_count:<7}{flag}")

    mismatched = [name for name, (a, b) in totals.items() if a != b]
    print(f"\n{len(totals)} tables copied; mismatched: {mismatched or 'none'}")
    return 1 if mismatched else 0


if __name__ == "__main__":
    sys.exit(main())
