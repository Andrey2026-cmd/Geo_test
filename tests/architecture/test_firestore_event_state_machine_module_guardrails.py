from pathlib import Path


def test_event_state_machine_keeps_start_support_helpers_outside_public_entry_module() -> None:
    content = Path("src/adapters/database/firestore/event_state_machine.py").read_text(encoding="utf-8")

    assert "def build_start_payload" not in content
    assert "def build_retry_start_payload" not in content
    assert "def evaluate_existing_processing_state" not in content
    assert "def reclaim_stale_processing" not in content
