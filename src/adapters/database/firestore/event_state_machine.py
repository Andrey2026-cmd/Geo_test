"""Event/idempotency processing state machine backed by Firestore."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .storage_primitives import AlreadyExists, require_client_for_write, safe_execute
from .event_state_machine_start_support import (
    build_retry_start_payload,
    build_start_payload,
    build_started_result,
    evaluate_existing_processing_state,
    reclaim_stale_processing,
)
from .event_state_machine_updates import (
    complete_normalized_event_processing,
    fail_normalized_event_processing,
    is_processing_step_completed,
    mark_processing_step_completed,
    renew_normalized_event_processing_lease,
)
from .event_state_machine_support import (
    EVENT_STATE_COMPLETED,
    EVENT_STATE_PROCESSING,
    EVENT_STATE_RECEIVED,
    START_DECISION_ALREADY_COMPLETED,
    START_DECISION_ALREADY_PROCESSING,
    START_DECISION_STARTED,
    EventProcessingStartResult,
    attempt_count_from_state,
    is_duplicate_create_error,
    next_owner_token,
    processing_renew_interval_seconds,
)


def start_normalized_event_processing(
    update_key: str,
    channel: str,
    conversation_identity: Any,
    event_identity: Any,
    source: str = "pubsub",
    owner: str | None = None,
) -> EventProcessingStartResult:
    client = require_client_for_write()
    now = datetime.now(timezone.utc)
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)
    owner_token = next_owner_token()

    payload = build_start_payload(
        now=now,
        channel=channel,
        conversation_identity=conversation_identity,
        event_identity=event_identity,
        source=source,
        owner=owner,
        attempt_count=1,
        owner_token=owner_token,
    )

    try:
        doc_ref.create(payload)
        return build_started_result(attempt_count=1, owner_token=owner_token)
    except Exception as exc:
        if not is_duplicate_create_error(exc, already_exists_type=AlreadyExists):
            raise
        snapshot = safe_execute(doc_ref.get)

    data = snapshot.to_dict() or {}
    attempt_count = attempt_count_from_state(data)
    decision = evaluate_existing_processing_state(data=data, now=now)
    if decision is not None:
        return decision

    current_status = data.get("status") or EVENT_STATE_RECEIVED
    if current_status == EVENT_STATE_PROCESSING:
        return reclaim_stale_processing(doc_ref=doc_ref, now=now, owner=owner)

    next_attempt_count = attempt_count + 1
    owner_token = next_owner_token()
    safe_execute(
        doc_ref.set,
        build_retry_start_payload(
            now=now,
            channel=channel,
            conversation_identity=conversation_identity,
            event_identity=event_identity,
            source=source,
            owner=owner,
            attempt_count=next_attempt_count,
            owner_token=owner_token,
        ),
        merge=True,
    )
    return build_started_result(attempt_count=next_attempt_count, owner_token=owner_token)
