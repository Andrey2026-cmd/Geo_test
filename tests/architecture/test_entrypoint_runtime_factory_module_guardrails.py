from pathlib import Path


def test_runtime_dependency_factories_module_is_only_a_compatibility_facade() -> None:
    content = Path("src/entrypoints/runtime_dependency_factories.py").read_text(encoding="utf-8")

    assert "Compatibility facade for runtime dependency factory helpers." in content
    assert "def build_messaging_channel" not in content
    assert "def build_task_repository" not in content
    assert "def build_ingress_rate_limiter" not in content
