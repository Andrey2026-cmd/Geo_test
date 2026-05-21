from pathlib import Path


def test_runtime_dependencies_stays_a_thin_public_facade() -> None:
    content = Path("src/entrypoints/runtime_dependencies.py").read_text(encoding="utf-8")

    assert "class RuntimeContainer" not in content
    assert "def runtime_container" not in content
    assert "build_messaging_channel" not in content
    assert "build_task_repository" not in content
