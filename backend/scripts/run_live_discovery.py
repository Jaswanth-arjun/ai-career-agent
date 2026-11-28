"""Trigger a real discovery run and print the persisted run record.

Usage:
    python -m scripts.run_live_discovery --research-limit 6 --search "AI"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.services.pipeline import run_discovery
from app.services.serializers import run_out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--research-limit", type=int, default=6)
    parser.add_argument("--search", type=str, default="")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        run = run_discovery(
            db,
            triggered_by="manual-script",
            research_limit=args.research_limit,
            search=args.search,
        )
        data = run_out(run)
        source_summary = data.get("source_summary") or []
        data["source_summary"] = [
            {
                "source": s.get("source"),
                "ok": s.get("ok"),
                "skipped": s.get("skipped"),
                "companies": s.get("companies"),
                "jobs": s.get("jobs"),
                "error": s.get("error"),
                "note": s.get("note"),
            }
            for s in source_summary
        ]
        print(json.dumps(data, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
