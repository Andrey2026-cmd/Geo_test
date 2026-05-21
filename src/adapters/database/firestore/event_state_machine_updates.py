"""Update operations for Firestore-backed event processing state."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .event_state_machine_update_support import (
    build_completed_processing_payload,
    build_completed_step_payload,
    build_failed_processing_payload,
    build_lease_renewal_payload,
    can_update_processing_state,
)
from .storage_primitives import require_client_for_write, run_in_transaction, safe_execute


def renew_normalized_event_processing_lease(update_key: str, *, owner_token: str) -> bool:
    """Renew the active processing lease when the current owner still holds it."""
    client = require_client_for_write()
    now = datetime.now(timezone.utc)
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)

    def _transactional_renew(transaction: Any) -> bool:
        snapshot = safe_execute(doc_ref.get, transaction=transaction)
        data = snapshot.to_dict() or {}
        if not can_update_processing_state(data, owner_token=owner_token):
            return False
        safe_execute(
            transaction.set,
            doc_ref,
            build_lease_renewal_payload(now=now),
            merge=True,
        )
        return True

    return run_in_transaction(_transactional_renew)


def is_processing_step_completed(update_key: str, *, step_key: str) -> bool:
    """Return True when the given processing step was already marked complete."""
    client = require_client_for_write()
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)
    snapshot = safe_execute(doc_ref.get)
    data = snapshot.to_dict() or {}
    completed_steps = data.get("completed_steps")
    return isinstance(completed_steps, dict) and step_key in completed_steps


def mark_processing_step_completed(
    update_key: str,
    *,
    owner_token: str,
    step_key: str,
    metadata: dict[str, Any] | None = None,
) -> bool:
    """Mark one processing step complete for the active processing owner."""
    client = require_client_for_write()
    now = datetime.now(timezone.utc)
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)

    def _transactional_mark(transaction: Any) -> bool:
        snapshot = safe_execute(doc_ref.get, transaction=transaction)
        data = snapshot.to_dict() or {}
        if not can_update_processing_state(data, owner_token=owner_token):
            return False
        safe_execute(
            transaction.set,
            doc_ref,
            build_completed_step_payload(data=data, step_key=step_key, now=now, metadata=metadata),
            merge=True,
        )
        return True

    return run_in_transaction(_transactional_mark)


def complete_normalized_event_processing(update_key: str, *, owner_token: str) -> bool:
    """Mark an event as completed for the active processing owner."""
    client = require_client_for_write()
    now = datetime.now(timezone.utc)
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)

    def _transactional_complete(transaction: Any) -> bool:
        snapshot = safe_execute(doc_ref.get, transaction=transaction)
        data = snapshot.to_dict() or {}
        if not can_update_processing_state(data, owner_token=owner_token):
            return False
        safe_execute(
            transaction.set,
            doc_ref,
            build_completed_processing_payload(now=now),
            merge=True,
        )
        return True

    return run_in_transaction(_transactional_complete)


def fail_normalized_event_processing(update_key: str, *, owner_token: str, error: str) -> bool:
    """Mark an event as failed for the active processing owner."""
    client = require_client_for_write()
    now = datetime.now(timezone.utc)
    doc_ref = client.collection("processed_pubsub_updates").document(update_key)

    def _transactional_fail(transaction: Any) -> bool:
        snapshot = safe_execute(doc_ref.get, transaction=transaction)
        data = snapshot.to_dict() or {}
        if not can_update_processing_state(data, owner_token=owner_token):
            return False
        safe_execute(
            transaction.set,
            doc_ref,
            build_failed_processing_payload(now=now, error=error),
            merge=True,
        )
        return True

    return run_in_transaction(_transactional_fail)
