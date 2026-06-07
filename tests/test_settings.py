import logging

import pytest

from src.settings import load_settings
from src.utils.log_redaction import RedactingLogFilter


REQUIRED_ENV_KEYS = [
    "TELEGRAM_BOT_TOKEN",
    "GCP_PROJECT_ID",
    "PUBSUB_TOPIC_NAME",
    "VERTEX_PROJECT",
]


def _set_minimal_valid_vertex_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("LLM_PROVIDER", "vertex")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")
    monkeypatch.setenv("VERTEX_LOCATION", "us-central1")
    monkeypatch.setenv("VERTEX_TEXT_MODEL", "gemini-2.5-flash")
    monkeypatch.setenv("VERTEX_VISION_MODEL", "gemini-2.5-flash")


@pytest.fixture(autouse=True)
def _clear_settings_cache(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    keys = REQUIRED_ENV_KEYS + [
        "LLM_PROVIDER",
        "VERTEX_LOCATION",
        "VERTEX_TEXT_MODEL",
        "VERTEX_VISION_MODEL",
        "ENV",
        "DEBUG",
        "LOG_LEVEL",
        "MESSAGING_PROVIDER",
    ]
    for key in keys:
        monkeypatch.delenv(key, raising=False)
    yield
    load_settings.cache_clear()


def test_load_settings_vertex_mode(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)

    settings = load_settings()

    assert settings.llm_provider == "vertex"
    assert settings.vertex_text_model == "gemini-2.5-flash"
    assert settings.vertex_vision_model == "gemini-2.5-flash"


def test_load_settings_strips_secret_and_url_whitespace(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-with-crlf\r\n")
    monkeypatch.setenv("TELEGRAM_WEBHOOK_SECRET", "secret-value\r\n")
    monkeypatch.setenv("STATUS_ENDPOINT_TOKEN", "status-token\r\n")
    monkeypatch.setenv("PUBSUB_PUSH_AUDIENCE", "https://service.example.test/pubsub\r\n")
    monkeypatch.setenv("TELEGRAM_API_BASE", "https://api.telegram.org/\r\n")

    settings = load_settings()

    assert settings.telegram_bot_token == "token-with-crlf"
    assert settings.telegram_webhook_secret == "secret-value"
    assert settings.status_endpoint_token == "status-token"
    assert settings.pubsub_push_audience == "https://service.example.test/pubsub"
    assert settings.telegram_api_base == "https://api.telegram.org/"


def test_load_settings_fake_mode_does_not_require_vertex_project(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.delenv("VERTEX_PROJECT", raising=False)

    settings = load_settings()

    assert settings.llm_provider == "fake"


def test_load_settings_gemini_structured_requires_vertex_project(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini_structured")
    monkeypatch.delenv("VERTEX_PROJECT", raising=False)

    with pytest.raises(ValueError) as exc:
        load_settings()

    assert "VERTEX_PROJECT" in str(exc.value)


def test_load_settings_external_agent_mode_does_not_require_vertex_project(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("LLM_PROVIDER", "gemini_structured")
    monkeypatch.delenv("VERTEX_PROJECT", raising=False)
    monkeypatch.setenv("GEO_INTAKE_AGENT_SERVICE_URL", "https://intake.run.app")
    monkeypatch.setenv("GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL", "https://planning.run.app")
    monkeypatch.setenv("GEO_VISION_ANALYSIS_AGENT_SERVICE_URL", "https://vision.run.app")

    settings = load_settings()

    assert settings.geo_intake_agent_service_url == "https://intake.run.app"


def test_load_settings_drive_folder_requires_google_oauth_refresh_credentials(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_DRIVE_FOLDER_ID", "drive-folder-id")
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_CLIENT_SECRET", raising=False)
    monkeypatch.delenv("GOOGLE_OAUTH_REFRESH_TOKEN", raising=False)

    with pytest.raises(ValueError) as exc:
        load_settings()

    assert "GOOGLE_OAUTH_CLIENT_ID" in str(exc.value)
    assert "GOOGLE_OAUTH_CLIENT_SECRET" in str(exc.value)
    assert "GOOGLE_OAUTH_REFRESH_TOKEN" in str(exc.value)


def test_load_settings_accepts_google_drive_folder_id_alias(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("GOOGLE_DRIVE_FOLDER_ID", "drive-folder-id")
    monkeypatch.delenv("GOOGLE_DRIVE_OUTPUT_FOLDER_ID", raising=False)
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "client-id")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "client-secret")
    monkeypatch.setenv("GOOGLE_OAUTH_REFRESH_TOKEN", "refresh-token")

    settings = load_settings()

    assert settings.google_drive_folder_id == "drive-folder-id"
    assert settings.google_drive_output_folder_id is None


def test_load_settings_sets_httpx_warning_in_prod(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "prod")
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    load_settings()

    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_load_settings_allows_httpx_info_in_dev(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    monkeypatch.setenv("ENVIRONMENT", "dev")
    monkeypatch.setenv("LOG_LEVEL", "INFO")

    load_settings()

    assert logging.getLogger("httpx").level == logging.INFO
    assert logging.getLogger("httpcore").level == logging.INFO


def test_load_settings_installs_redaction_enforcement_on_root_pipeline(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)
    root = logging.getLogger()
    temp_handler = logging.StreamHandler()
    root.addHandler(temp_handler)
    try:
        load_settings()
        assert any(isinstance(flt, RedactingLogFilter) for flt in root.filters)
        assert any(isinstance(flt, RedactingLogFilter) for flt in temp_handler.filters)
    finally:
        root.removeHandler(temp_handler)


def test_load_settings_configures_cloud_json_formatter(monkeypatch):
    _set_minimal_valid_vertex_env(monkeypatch)

    load_settings()

    root = logging.getLogger()
    assert root.handlers
    assert any(handler.formatter.__class__.__name__ == "CloudJsonFormatter" for handler in root.handlers)


def test_cloud_json_formatter_serializes_extra_fields(monkeypatch):
    import json

    from src.utils.structured_logging import CloudJsonFormatter

    _set_minimal_valid_vertex_env(monkeypatch)

    formatter = CloudJsonFormatter()
    record = logging.getLogger("test").makeRecord(
        "test",
        logging.INFO,
        __file__,
        1,
        "GEO_INTAKE_INPUT_SHAPE",
        args=(),
        exc_info=None,
        extra={
            "top_level_keys": ["raw_text"],
            "top_level_key_count": 1,
            "shape_fingerprint": "abc",
            "job_id": "job-1",
            "correlation_id": "corr-1",
        },
    )

    payload = json.loads(formatter.format(record))

    assert payload["message"] == "GEO_INTAKE_INPUT_SHAPE"
    assert payload["top_level_keys"] == ["raw_text"]
    assert payload["top_level_key_count"] == 1
    assert payload["shape_fingerprint"] == "abc"
    assert payload["job_id"] == "job-1"
    assert payload["correlation_id"] == "corr-1"
