from src.settings import load_settings


def test_load_settings_accepts_external_agent_service_urls(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    monkeypatch.setenv("GEO_INTAKE_AGENT_SERVICE_URL", "https://intake.run.app")
    monkeypatch.setenv("GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL", "https://planning.run.app")
    monkeypatch.setenv("GEO_VISION_ANALYSIS_AGENT_SERVICE_URL", "https://vision.run.app")
    monkeypatch.setenv("GEO_VISION_CALLBACK_AUDIENCE", "https://backend.run.app/agent-callback/vision")
    monkeypatch.setenv(
        "GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS",
        "vision-agent@project.iam.gserviceaccount.com",
    )

    load_settings.cache_clear()
    settings = load_settings()

    assert settings.geo_intake_agent_service_url == "https://intake.run.app"
    assert settings.geo_spatial_planning_agent_service_url == "https://planning.run.app"
    assert settings.geo_vision_analysis_agent_service_url == "https://vision.run.app"
    assert settings.geo_vision_agent_caller_service_accounts == "vision-agent@project.iam.gserviceaccount.com"
