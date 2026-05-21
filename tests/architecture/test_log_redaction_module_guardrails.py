from pathlib import Path


def test_log_redaction_module_is_only_a_compatibility_facade() -> None:
    content = Path("src/utils/log_redaction.py").read_text(encoding="utf-8")

    assert "Compatibility facade for log redaction helpers." in content
    assert "def redact(" not in content
    assert "class RedactingLogFilter" not in content
    assert "def hash_chat_id(" not in content
