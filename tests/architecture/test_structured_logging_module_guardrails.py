from pathlib import Path


def test_structured_logging_keeps_formatter_and_handler_builders_outside_config_module() -> None:
    content = Path("src/utils/structured_logging.py").read_text(encoding="utf-8")

    assert "class CloudJsonFormatter" not in content
    assert "def build_managed_structured_handler" not in content
    assert "def find_managed_structured_handler" not in content
