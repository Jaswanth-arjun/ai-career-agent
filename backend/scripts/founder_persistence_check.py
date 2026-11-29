"""Re-read every founder ID from the validation JSON in a fresh process.

Proves the validation rows are durable database records rather than in-memory
objects: a brand-new interpreter, engine and session are used.

Usage:
    python -m scripts.founder_persistence_check [path-to-json]
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Founder, StartupCompany

DEFAULT_JSON = Path(__file__).resolve().parents[1] / "evidence" / "founder_validation_20.json"
OUT_JSON = Path(__file__).resolve().parents[1] / "evidence" / "founder_persistence_check.json"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_JSON
    payload = json.loads(path.read_text(encoding="utf-8"))
    expected: dict[str, dict] = {}
    for row in payload["startups"]:
        for f in row["final"]["founders"]:
            expected[f["id"]] = {
                "startup": row["name"],
                "name": f["name"],
                "evidence_url": f["evidence_url"],
                "last_verified_at": f["last_verified_at"],
            }

    db = SessionLocal()
    try:
        rows = list(db.execute(select(Founder).where(Founder.id.in_(list(expected)))).scalars())
        found = {r.id: r for r in rows}
        missing = sorted(set(expected) - set(found))
        mismatched = []
        for fid, exp in expected.items():
            got = found.get(fid)
            if got is None:
                continue
            if got.name != exp["name"] or (got.evidence_url or "") != (exp["evidence_url"] or ""):
                mismatched.append(
                    {
                        "id": fid,
                        "expected": exp,
                        "actual": {"name": got.name, "evidence_url": got.evidence_url},
                    }
                )
        orphans = [
            r.id
            for r in found.values()
            if r.startup_id and db.get(StartupCompany, r.startup_id) is None
        ]
        result = {
            "json": str(path),
            "checked_at": datetime.now(timezone.utc).isoformat(),
            "expected": len(expected),
            "found": len(found),
            "missing": missing,
            "mismatched": mismatched,
            "orphans": orphans,
            "persisted": not missing and not mismatched and not orphans,
            "details": [
                {
                    "id": r.id,
                    "name": r.name,
                    "startup_id": r.startup_id,
                    "startup_name": expected[r.id]["startup"],
                    "identity": r.verification_status,
                    "contact_status": r.contact_status,
                    "evidence_url": r.evidence_url,
                    "last_verified_at": r.last_verified_at.isoformat() if r.last_verified_at else None,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ],
        }
        OUT_JSON.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
        print(f"json={path}")
        print(f"expected founder rows: {len(expected)}")
        print(f"re-read from a new process/session: {len(found)}")
        print(f"missing: {missing}")
        print(f"mismatched: {mismatched}")
        print(f"rows without a parent startup: {orphans}")
        print(f"RESULT: {'PERSISTED' if result['persisted'] else 'FAILED'}")
        print(f"wrote {OUT_JSON}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
