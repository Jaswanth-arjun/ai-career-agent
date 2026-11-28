"""Timezone-safe helpers for datetimes read back from the database.

SQLite (dev/test) returns naive datetimes even for ``DateTime(timezone=True)``
columns, while PostgreSQL returns timezone-aware values. Comparisons between the
two raise ``TypeError``, so every ordering/age calculation goes through these
helpers.
"""
from __future__ import annotations

from datetime import datetime, timezone

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def ensure_utc(value: datetime | None) -> datetime | None:
    """Return an aware UTC datetime, treating naive values as UTC."""
    if value is None:
        return None
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def utc_or_epoch(value: datetime | None) -> datetime:
    """Sortable aware datetime; ``None`` becomes the epoch."""
    return ensure_utc(value) or _EPOCH


def utc_or_min(value: datetime | None) -> datetime:
    """Sortable aware datetime; ``None`` becomes the smallest possible value."""
    return ensure_utc(value) or datetime.min.replace(tzinfo=timezone.utc)


def iso_or_none(value: datetime | None) -> str | None:
    """ISO-8601 string with an explicit offset, so browsers never guess local time."""
    dt = ensure_utc(value)
    return dt.isoformat() if dt else None
