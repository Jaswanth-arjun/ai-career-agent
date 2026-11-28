"""Compare ORM models against the live SQLite columns to find real drift."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.base import Base  # noqa: E402
from app import models  # noqa: F401,E402  (register all tables on Base.metadata)

DB = Path(__file__).resolve().parents[1] / "data" / "career_agent.db"


def main() -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    existing_tables = {
        r[0] for r in conn.execute("select name from sqlite_master where type='table'")
    }
    problems = 0
    for table_name, table in Base.metadata.tables.items():
        if table_name not in existing_tables:
            print(f"MISSING TABLE {table_name}")
            problems += 1
            continue
        actual = {row[1] for row in conn.execute(f"pragma table_info('{table_name}')")}
        expected = {c.name for c in table.columns}
        missing = sorted(expected - actual)
        for column in missing:
            print(f"MISSING COLUMN {table_name}.{column}")
            problems += 1
    if problems == 0:
        print("schema matches models")
    else:
        print(f"{problems} schema difference(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
