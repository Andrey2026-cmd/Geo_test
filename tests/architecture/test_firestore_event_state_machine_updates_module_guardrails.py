from pathlib import Path


def test_event_state_machine_updates_keeps_update_payload_helpers_outside_transition_module() -> None:
    content = Path("src/adapters/database/firestore/event_state_machine_updates.py").read_text(encoding="utf-8")

    assert "def can_update_processing_state" not in content
    assert "def build_lease_renewal_payload" not in content
    assert "def build_completed_step_payload" not in content
    assert "def build_completed_processing_payload" not in content
    assert "def build_failed_processing_payload" not in content
