from __future__ import annotations

from datetime import datetime, timezone

from src.adapters.database.firestore.event_state_machine_support import EVENT_STATE_PROCESSING
from src.adapters.database.firestore.event_state_machine_update_support import (
    build_completed_processing_payload,
    build_completed_step_payload,
    build_failed_processing_payload,
    build_lease_renewal_payload,
    can_update_processing_state,
)


def test_update_support_builders_preserve_transition_payload_contracts() -> None:
    now = datetime.now(timezone.utc)

    renew_payload = build_lease_renewal_payload(now=now)
    completed_step_payload = build_completed_step_payload(
        data={"completed_steps": {"ingress": {"completed_at": now}}},
        step_key="preview",
        now=now,
        metadata={"rows": 8},
    )
    completed_payload = build_completed_processing_payload(now=now)
    failed_payload = build_failed_processing_payload(now=now, error="x" * 900)

    assert renew_payload["updated_at"] == now
    assert completed_step_payload["completed_steps"]["preview"]["metadata"] == {"rows": 8}
    assert completed_payload["status"] == "completed"
    assert completed_payload["processing_owner_token"] is None
    assert failed_payload["status"] == "failed"
    assert len(failed_payload["last_error"]) == 500


def test_can_update_processing_state_requires_processing_status_and_owner_match() -> None:
    active = {"status": EVENT_STATE_PROCESSING, "processing_owner_token": "token-1"}
    wrong_owner = {"status": EVENT_STATE_PROCESSING, "processing_owner_token": "token-2"}
    completed = {"status": "completed", "processing_owner_token": "token-1"}

    assert can_update_processing_state(active, owner_token="token-1") is True
    assert can_update_processing_state(wrong_owner, owner_token="token-1") is False
    assert can_update_processing_state(completed, owner_token="token-1") is False
