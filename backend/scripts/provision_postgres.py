"""Provision the local PostgreSQL role, database and pgvector extension.

Safe and idempotent: it never drops data. It connects with the PostgreSQL admin
account supplied via PG_ADMIN_URL (default postgres/postgres on localhost).
"""
from __future__ import annotations

import os
import sys

import psycopg
from psycopg import sql


def main() -> None:
    admin_url = os.environ.get("PG_ADMIN_URL", "postgresql://postgres:postgres@127.0.0.1:5432/postgres")
    role = os.environ.get("PG_APP_USER", "career")
    password = os.environ.get("PG_APP_PASSWORD", "career")
    database = os.environ.get("PG_APP_DB", "career_agent")

    with psycopg.connect(admin_url, connect_timeout=5, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("select 1 from pg_roles where rolname = %s", (role,))
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("create role {} login password {}").format(
                        sql.Identifier(role), sql.Literal(password)
                    )
                )
                print(f"created role {role}")
            else:
                print(f"role {role} already exists")

            cur.execute("select 1 from pg_database where datname = %s", (database,))
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("create database {} owner {}").format(
                        sql.Identifier(database), sql.Identifier(role)
                    )
                )
                print(f"created database {database}")
            else:
                print(f"database {database} already exists")

    app_url = f"postgresql://{role}:{password}@127.0.0.1:5432/{database}"
    with psycopg.connect(app_url, connect_timeout=5, autocommit=True) as conn:
        with conn.cursor() as cur:
            try:
                cur.execute("create extension if not exists vector")
                print("pgvector extension ready")
            except Exception as exc:
                print(f"pgvector extension unavailable: {exc}")
                raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
