from pathlib import Path


def test_vision_prompt_config_provider_keeps_fetch_and_parse_helpers_outside_adapter_orchestrator() -> None:
    content = Path("src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py").read_text(encoding="utf-8")

    assert "def get_sheet_values" not in content
    assert "def load_access_token" not in content
    assert "def build_vision_prompt_config" not in content
    assert "def parse_features" not in content
