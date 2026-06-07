from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.entrypoints.agent_callback_routes import router


def _build_app():
    app = FastAPI()
    app.state.settings = SimpleNamespace(
        geo_vision_callback_audience="https://backend.run.app/agent-callback/vision",
        geo_vision_agent_caller_service_accounts="vision-agent@project.iam.gserviceaccount.com",
    )
    app.include_router(router)
    return app


def test_vision_agent_callback_rejects_unauthorized_request(monkeypatch):
    monkeypatch.setattr("src.entrypoints.agent_callback_routes.verify_internal_oidc_bearer", lambda *args, **kwargs: False)
    client = TestClient(_build_app())

    response = client.post("/agent-callback/vision", json={})

    assert response.status_code == 401


def test_vision_agent_callback_accepts_valid_payload(monkeypatch):
    monkeypatch.setattr("src.entrypoints.agent_callback_routes.verify_internal_oidc_bearer", lambda *args, **kwargs: True)
    client = TestClient(_build_app())

    response = client.post(
        "/agent-callback/vision",
        headers={"Authorization": "Bearer test"},
        json={
            "contract_version": "v1",
            "job_id": "job-123",
            "correlation_id": "corr-vision-1",
            "status": "completed",
            "result": {"fragment_id": "frag-1", "analysis_status": "ok", "parcels": []},
            "error": None,
        },
    )

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"
    assert response.json()["job_id"] == "job-123"
