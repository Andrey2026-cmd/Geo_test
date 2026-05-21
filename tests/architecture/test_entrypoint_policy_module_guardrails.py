from pathlib import Path


def test_policies_module_is_only_a_compatibility_facade() -> None:
    content = Path("src/entrypoints/policies.py").read_text(encoding="utf-8")

    assert "Compatibility facade for entrypoint authorization and idempotency policies." in content
    assert "def has_valid_token" not in content
    assert "def verify_pubsub_oidc_jwt" not in content
    assert "def normalize_idempotency_key_parts" not in content
