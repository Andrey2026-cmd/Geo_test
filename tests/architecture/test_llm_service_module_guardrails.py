from pathlib import Path


def test_llm_service_keeps_runtime_and_error_shaping_helpers_outside_orchestrator() -> None:
    content = Path("src/llm/llm_service.py").read_text(encoding="utf-8")

    assert "def build_runtime_config" not in content
    assert "def build_stub_result" not in content
    assert "def build_routing_error_result" not in content
    assert "def build_provider_error_result" not in content
    assert "def resolve_task_provider" not in content
