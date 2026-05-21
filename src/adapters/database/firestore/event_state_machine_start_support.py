"""Start/reclaim support helpers for Firestore-backed event processing state."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from .event_state_machine_support import (
    EVENT_STATE_COMPLETED,
    EVENT_STATE_PROCESSING,
    START_DECISION_ALREADY_COMPLETED,
    START_DECISION_ALREADY_PROCESSING,
    START_DECISION_RECLAIMED,
    START_DECISION_STARTED,
    EventProcessingStartResult,
    attempt_count_from_state,
    is_processing_lease_alive,
    lease_expires_at,
    next_owner_token,
)
from .storage_primitives import run_in_transaction, safe_execute


def build_start_payload(
    *,
    now: datetime,
    channel: str,
    conversation_identity: Any,
    event_identity: Any,
    source: str,
    owner: str | None,
    attempt_count: int,
    owner_token: str,
) -> dict[str, Any]:
    """Build the Firestore event-state payload for a fresh processing start."""
    return {
        "conversation_identity": conversation_identity,
        "event_identity": event_identity,
        "channel": channel,
        "source": source,
        "status": EVENT_STATE_PROCESSING,
        "attempt_count": attempt_count,
        "processing_started_at": now,
        "processing_expires_at": lease_expires_at(now),
        "processing_owner": owner,
        "processing_owner_token": owner_token,
        "first_received_at": now,
        "updated_at": now,
        "last_error": None,
    }


def build_retry_start_payload(
    *,
    now: datetime,
    channel: str,
    conversation_identity: Any,
    event_identity: Any,
    source: str,
    owner: str | None,
    attempt_count: int,
    owner_token: str,
) -> dict[str, Any]:
    """Build the Firestore event-state payload for a restarted processing attempt."""
    return {
        "conversation_identity": conversation_identity,
        "event_identity": event_identity,
        "channel": channel,
        "source": source,
        "status": EVENT_STATE_PROCESSING,
        "attempt_count": attempt_count,
        "processing_started_at": now,
        "processing_expires_at": lease_expires_at(now),
        "processing_owner": owner,
        "processing_owner_token": owner_token,
        "updated_at": now,
        "last_error": None,
    }


def evaluate_existing_processing_state(*, data: dict[str, Any], now: datetime) -> EventProcessingStartResult | None:
    """Return a terminal start decision when the current state should not be reopened."""
    current_status = data.get("status") or "received"
    attempt_count = attempt_count_from_state(data)

    if current_status == EVENT_STATE_COMPLETED:
        return EventProcessingStartResult(
            decision=START_DECISION_ALREADY_COMPLETED,
            status=EVENT_STATE_COMPLETED,
            should_process=False,
            attempt_count=attempt_count,
        )

    if current_status == EVENT_STATE_PROCESSING and is_processing_lease_alive(data, now):
        return EventProcessingStartResult(
            decision=START_DECISION_ALREADY_PROCESSING,
            status=EVENT_STATE_PROCESSING,
            should_process=False,
            attempt_count=attempt_count,
        )
    return None


def reclaim_stale_processing(
    *,
    doc_ref: Any,
    now: datetime,
    owner: str | None,
) -> EventProcessingStartResult:
    """Reclaim a stale processing document in one Firestore transaction."""
    owner_token = next_owner_token()

    def _transactional_reclaim(transaction: Any) -> EventProcessingStartResult:
        snapshot = safe_execute(doc_ref.get, transaction=transaction)
        data = snapshot.to_dict() or {}
        decision = evaluate_existing_processing_state(data=data, now=now)
        if decision is not None:
            return decision

        next_attempt_count = attempt_count_from_state(data) + 1
        safe_execute(
            transaction.set,
            doc_ref,
            {
                "status": EVENT_STATE_PROCESSING,
                "processing_started_at": now,
                "processing_expires_at": lease_expires_at(now),
                "processing_owner": owner,
                "processing_owner_token": owner_token,
                "attempt_count": next_attempt_count,
                "updated_at": now,
                "last_error": None,
            },
            merge=True,
        )
        return EventProcessingStartResult(
            decision=START_DECISION_RECLAIMED,
            status=EVENT_STATE_PROCESSING,
            should_process=True,
            attempt_count=next_attempt_count,
            owner_token=owner_token,
        )

    return run_in_transaction(_transactional_reclaim)


def build_started_result(*, attempt_count: int, owner_token: str) -> EventProcessingStartResult:
    """Return the success result for a processing start."""
    return EventProcessingStartResult(
        decision=START_DECISION_STARTED,
        status=EVENT_STATE_PROCESSING,
        should_process=True,
        attempt_count=attempt_count,
        owner_token=owner_token,
    )
