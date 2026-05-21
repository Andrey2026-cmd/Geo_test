from pathlib import Path


def test_payloads_module_is_only_a_compatibility_facade() -> None:
    content = Path("src/entrypoints/payloads.py").read_text(encoding="utf-8")

    assert "Compatibility facade for ingress payload contracts." in content
    assert "class TelegramWebhookRequest" not in content
    assert "class PubSubPushRequest" not in content
    assert "def decode_pubsub_payload" not in content
