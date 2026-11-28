"""Print the live database state used as verification evidence."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "career_agent.db"

QUERIES: list[tuple[str, str]] = [
    ("companies", "select count(*) from startup_companies"),
    ("startup_sources", "select count(*) from startup_sources"),
    ("jobs", "select count(*) from jobs"),
    ("founders", "select count(*) from founders"),
    ("discovery_runs", "select count(*) from discovery_runs"),
    ("users", "select count(*) from users"),
    ("email_drafts", "select count(*) from email_drafts"),
    ("candidate_startup_matches", "select count(*) from candidate_startup_matches"),
    ("candidate_job_matches", "select count(*) from candidate_job_matches"),
]


def main() -> int:
    if not DB.exists():
        print(f"missing database: {DB}")
        return 1
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    cur = conn.cursor()

    print("== row counts ==")
    for label, sql in QUERIES:
        try:
            print(f"  {label:30s} {cur.execute(sql).fetchone()[0]}")
        except sqlite3.Error as exc:
            print(f"  {label:30s} ERROR {exc}")

    print("\n== companies by hiring status ==")
    for row in cur.execute(
        "select hiring_status, count(*) from startup_companies group by hiring_status order by 2 desc"
    ):
        print(f"  {row[0]}: {row[1]}")

    print("\n== companies by discovery source ==")
    for row in cur.execute(
        "select discovery_source, count(*) from startup_companies group by discovery_source order by 2 desc"
    ):
        print(f"  {row[0]}: {row[1]}")

    print("\n== jobs by status ==")
    for row in cur.execute("select status, count(*) from jobs group by status order by 2 desc"):
        print(f"  {row[0]}: {row[1]}")

    print("\n== founders by email verification status ==")
    for row in cur.execute(
        "select email_verification_status, count(*) from founders group by email_verification_status"
    ):
        print(f"  {row[0]}: {row[1]}")

    print("\n== discovery runs (last 6) ==")
    cols = [r[1] for r in cur.execute("pragma table_info(discovery_runs)")]
    print("  columns:", ", ".join(cols))
    for row in cur.execute(
        "select id, status, triggered_by, started_at, finished_at from discovery_runs "
        "order by started_at desc limit 6"
    ):
        print(" ", row)

    print("\n== match scores by user ==")
    for row in cur.execute(
        "select user_id, round(avg(score),2), count(*) from candidate_startup_matches group by user_id"
    ):
        print(" ", row)
    for row in cur.execute(
        "select user_id, round(avg(score),2), count(*) from candidate_job_matches group by user_id"
    ):
        print("  jobs:", row)

    print("\n== opportunity types ==")
    for row in cur.execute(
        "select opportunity_type, count(*) from candidate_startup_matches group by opportunity_type"
    ):
        print(" ", row)

    print("\n== email drafts by status/mode ==")
    for row in cur.execute(
        "select status, mode, count(*) from email_drafts group by status, mode order by 1,2"
    ):
        print(" ", row)

    print("\n== drafts with a verified recipient ==")
    print(
        "  ",
        cur.execute(
            "select count(*) from email_drafts where recipient_email is not null and recipient_email != ''"
        ).fetchone()[0],
    )

    print("\n== audit trail sample ==")
    for row in cur.execute(
        "select action, status, detail from email_logs order by id desc limit 5"
    ):
        print(" ", row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
