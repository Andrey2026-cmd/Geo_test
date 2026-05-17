from pathlib import Path


ACTIVE_RUNTIME_FILES = [
    Path("src/main.py"),
    Path("src/entrypoints/http_routes.py"),
    Path("src/entrypoints/runtime_dependencies.py"),
    Path("src/entrypoints/pubsub_routes.py"),
    Path("src/entrypoints/telegram_webhook_routes.py"),
]

FORBIDDEN_ACTIVE_RUNTIME_IMPORTS = [
    "memory_layer",
    "memory_summary",
    "runtime_agents.memory_agent",
    "daily_memory_agent",
    "rolling_memory_agent",
    "services.dialog",
    "services.crm",
    "use_cases.dialog",
    "use_cases.lead",
    "dialog_service",
]


def test_active_geo_runtime_does_not_import_legacy_assistant_runtime() -> None:
    for relative_path in ACTIVE_RUNTIME_FILES:
        content = relative_path.read_text(encoding="utf-8")
        for forbidden in FORBIDDEN_ACTIVE_RUNTIME_IMPORTS:
            assert forbidden not in content, f"{relative_path} still references {forbidden}"
