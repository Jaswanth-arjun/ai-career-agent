"""Seed the integration health table so the UI can show honest source status."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import IntegrationStatus
from app.services.pipeline import source_registry


def seed_integration_status(db: Session) -> int:
    created = 0
    existing = {row.name for row in db.execute(select(IntegrationStatus)).scalars()}
    for src in source_registry():
        if src["name"] in existing:
            row = db.execute(select(IntegrationStatus).where(IntegrationStatus.name == src["name"])).scalar_one()
            row.configured = src["configured"]
            row.requires_credentials = src["requires_credentials"]
            row.notes = src["notes"]
            continue
        db.add(
            IntegrationStatus(
                name=src["name"],
                category="source",
                state="ready" if src["configured"] else "not_configured",
                requires_credentials=src["requires_credentials"],
                configured=src["configured"],
                notes=src["notes"],
            )
        )
        created += 1
    db.flush()
    return created
