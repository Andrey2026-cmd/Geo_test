from pathlib import Path


def test_confirmation_flow_keeps_confirmation_state_and_region_helpers_outside_orchestrator() -> None:
    content = Path("src/services/geo_processing/confirmation_flow.py").read_text(encoding="utf-8")

    assert "def build_cancelled_job" not in content
    assert "def build_queued_job" not in content
    assert "def resolve_confirmed_region" not in content
