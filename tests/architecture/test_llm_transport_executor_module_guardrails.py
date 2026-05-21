from pathlib import Path


def test_llm_transport_executor_keeps_prompt_and_sanitize_helpers_outside_orchestrator() -> None:
    content = Path("src/llm/transport/executor.py").read_text(encoding="utf-8")

    assert "def _build_soft_prompt" not in content
    assert "def _sanitize" not in content
    assert "def _truncate_raw" not in content
