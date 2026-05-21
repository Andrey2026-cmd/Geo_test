"""Support models and helpers for Firestore-backed event processing state."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

from src.settings import load_settings

EVENT_STATE_RECEIVED = "received"
EVENT_STATE_PROCESSING = "processing"
EVENT_STATE_COMPLETED = "completed"
EVENT_STATE_FAILED = "failed"

PROCESSING_LEASE_SECONDS = 300
DEFAULT_LEASE_RENEW_INTERVAL_SECONDS = 60
DEFAULT_STALE_RECLAIM_SECONDS = 300

START_DECISION_STARTED = "started"
START_DECISION_RECLAIMED = "reclaimed"
START_DECISION_ALREADY_PROCESSING = "already_processing"
START_DECISION_ALREADY_COMPLETED = "already_completed"


@dataclass
class EventProcessingStartResult:
    decision: Literal["started", "reclaimed", "already_processing", "already_completed"]
    status: str
    should_process: bool
    attempt_count: int
    owner_token: str | None = None


def is_duplicate_create_error(exc: Exception, *, already_exists_type: type[Exception]) -> bool:
    """Return True when a Firestore create conflict means the marker already exists."""
    if isinstance(exc, already_exists_type):
        return True

    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if status_code == 409:
        return True

    class_name = type(exc).__name__.lower()
    if class_name in {"conflict", "alreadyexists"}:
        return True

    return "already exists" in str(exc).lower()


def lease_duration_seconds() -> int:
    """Return the configured processing lease duration in seconds."""
    settings = load_settings()
    return int(getattr(settings, "processing_lease_duration_seconds", PROCESSING_LEASE_SECONDS))


def stale_reclaim_seconds() -> int:
    """Return the configured stale-processing reclaim threshold in seconds."""
    settings = load_settings()
    return int(getattr(settings, "processing_stale_reclaim_seconds", DEFAULT_STALE_RECLAIM_SECONDS))


def processing_renew_interval_seconds() -> int:
    """Return the configured processing-lease renewal interval in seconds."""
    settings = load_settings()
    return int(getattr(settings, "processing_lease_renew_interval_seconds", DEFAULT_LEASE_RENEW_INTERVAL_SECONDS))


def lease_expires_at(now: datetime) -> datetime:
    """Return the lease expiry timestamp for a processing record."""
    return now + timedelta(seconds=lease_duration_seconds())


def attempt_count_from_state(data: dict[str, Any]) -> int:
    """Read attempt count from a Firestore event state document."""
    return int(data.get("attempt_count") or data.get("attempts") or 0)


def is_processing_lease_alive(data: dict[str, Any], now: datetime) -> bool:
    """Return True when a processing lease is still active."""
    lease_expiry = data.get("processing_expires_at")
    if isinstance(lease_expiry, datetime):
        return lease_expiry > now

    started_at = data.get("processing_started_at")
    if isinstance(started_at, datetime):
        return now < (started_at + timedelta(seconds=stale_reclaim_seconds()))

    return False


def valid_owner_token(data: dict[str, Any], owner_token: str) -> bool:
    """Return True when the given owner token matches the active processing owner."""
    return str(data.get("processing_owner_token") or "") == str(owner_token or "")


def next_owner_token() -> str:
    """Return a new processing owner token."""
    return uuid4().hex
