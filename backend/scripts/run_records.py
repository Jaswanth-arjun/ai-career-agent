"""Dump discovery run records including their stats (verification evidence)."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "career_agent.db"


def main(limit: int = 8) -> int:
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "select * from discovery_runs order by started_at desc limit ?", (limit,)
    ).fetchall()
    for row in rows:
        print("=" * 70)
        print("run", row["id"], "|", row["status"], "|", row["triggered_by"])
        print(
            "  started", row["started_at"], "finished", row["finished_at"],
            "duration", row["duration_seconds"],
        )
        print(
            "  sources_checked", row["sources_checked"], "failed", row["sources_failed"],
            "skipped", row["sources_skipped"],
        )
        print(
            "  companies:", row["companies_discovered"], "discovered /",
            row["companies_created"], "created /", row["companies_updated"], "updated",
        )
        print(
            "  jobs:", row["jobs_discovered"], "discovered /",
            row["jobs_created"], "created /", row["jobs_updated"], "updated",
        )
        try:
            stats = json.loads(row["stats"] or "{}")
            print("  stats keys:", list(stats)[:8])
            if isinstance(stats, dict) and stats.get("skipped_reason"):
                print("  SKIPPED:", stats["skipped_reason"])
        except Exception as exc:
            print("  stats parse error", exc)
        errors = row["errors"] or "[]"
        if errors not in ("[]", "", None):
            print("  errors:", str(errors)[:400])
    return 0


if __name__ == "__main__":
    sys.exit(main())
