"""System clock adapter for testable time access."""
from __future__ import annotations

from datetime import datetime, timezone

from src.domain.contracts.geo_ports import ClockPort


class SystemClock(ClockPort):
    """Return UTC timestamps in a stable ISO-8601 format."""

    def now_iso(self) -> str:
        """Return the current UTC time as ISO-8601."""
        return datetime.now(timezone.utc).isoformat()
