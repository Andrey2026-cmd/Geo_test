"""Support helpers for Firestore event processing update transitions."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .event_state_machine_support import EVENT_STATE_COMPLETED, EVENT_STATE_FAILED, EVENT_STATE_PROCESSING, lease_expires_at, valid_owner_token


def can_update_processing_state(data: dict[str, Any], *, owner_token: str) -> bool:
    """Return True when the document is actively processing under the given owner."""
    if data.get("status") != EVENT_STATE_PROCESSING:
        return False
    return valid_owner_token(data, owner_token)


def build_lease_renewal_payload(*, now: datetime) -> dict[str, Any]:
    """Build the Firestore payload for processing lease renewal."""
    return {
        "processing_expires_at": lease_expires_at(now),
        "updated_at": now,
    }


def build_completed_step_payload(
    *,
    data: dict[str, Any],
    step_key: str,
    now: datetime,
    metadata: dict[str, Any] | None,
) -> dict[str, Any]:
    """Build the Firestore payload for one completed processing step."""
    completed_steps = data.get("completed_steps") if isinstance(data.get("completed_steps"), dict) else {}
    completed_steps = dict(completed_steps)
    completed_steps[step_key] = {
        "completed_at": now,
        "metadata": metadata or {},
    }
    return {
        "completed_steps": completed_steps,
        "updated_at": now,
    }


def build_completed_processing_payload(*, now: datetime) -> dict[str, Any]:
    """Build the Firestore payload for a completed processing record."""
    return {
        "status": EVENT_STATE_COMPLETED,
        "completed_at": now,
        "processing_started_at": None,
        "processing_expires_at": None,
        "processing_owner": None,
        "processing_owner_token": None,
        "updated_at": now,
        "last_error": None,
    }


def build_failed_processing_payload(*, now: datetime, error: str) -> dict[str, Any]:
    """Build the Firestore payload for a failed processing record."""
    return {
        "status": EVENT_STATE_FAILED,
        "failed_at": now,
        "processing_started_at": None,
        "processing_expires_at": None,
        "processing_owner": None,
        "processing_owner_token": None,
        "updated_at": now,
        "last_error": error[:500],
    }
