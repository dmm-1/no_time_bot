"""Clock: one small function for 'now', so tests can replace it."""

from datetime import datetime, timezone


def current_utc_time() -> datetime:
    return datetime.now(timezone.utc)
