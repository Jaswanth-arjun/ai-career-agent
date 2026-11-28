"""The migration chain must produce exactly the schema the models declare.

The rest of the suite builds tables with ``Base.metadata.create_all``, which
cannot catch a model field that no migration adds. This test applies the real
Alembic chain to a throwaway database and compares every table's columns.
"""
from __future__ import annotations

import os
import pathlib
import sqlite3
import subprocess
import sys

from app.db.base import Base
from app import models  # noqa: F401  (register every table on Base.metadata)

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[1]


def test_alembic_upgrade_head_matches_models(tmp_path):
    database = tmp_path / "migrations.sqlite"
    env = {
        **os.environ,
        "DATABASE_URL": f"sqlite:///{database.as_posix()}",
        "ENVIRONMENT": "test",
    }
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"alembic upgrade failed:\n{result.stdout}\n{result.stderr}"

    conn = sqlite3.connect(database)
    try:
        tables = {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}
        problems: list[str] = []
        for table_name, table in Base.metadata.tables.items():
            if table_name not in tables:
                problems.append(f"missing table {table_name}")
                continue
            actual = {row[1] for row in conn.execute(f"pragma table_info('{table_name}')")}
            for column in sorted({c.name for c in table.columns} - actual):
                problems.append(f"missing column {table_name}.{column}")
    finally:
        conn.close()

    assert not problems, "migration chain is out of date with the models:\n" + "\n".join(problems)
