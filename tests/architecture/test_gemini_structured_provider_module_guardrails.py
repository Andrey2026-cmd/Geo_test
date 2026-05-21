from pathlib import Path


def test_gemini_structured_provider_keeps_contract_resolution_outside_orchestrator() -> None:
    content = Path("src/llm/providers/gemini_structured_provider.py").read_text(encoding="utf-8")

    assert "def _resolve_response_schema" not in content
    assert "def _resolve_contract_kind" not in content
