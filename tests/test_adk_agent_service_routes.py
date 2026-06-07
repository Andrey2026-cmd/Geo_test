from fastapi.testclient import TestClient

from src.domain.agent_runtime import AgentCallMetadata, GeoAgentServiceRequest


def test_geo_intake_agent_service_health_route():
    from src.adk_agents.geo_intake_agent.main import app

    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_geo_intake_agent_service_rejects_unauthorized_request(monkeypatch):
    from src.adk_agents.geo_intake_agent.main import app

    monkeypatch.setattr("src.adk_agents.shared_runtime_http.verify_internal_oidc_bearer", lambda *args, **kwargs: False)
    client = TestClient(app)

    response = client.post(
        "/invoke",
        json=GeoAgentServiceRequest(
            contract_version="v1",
            correlation_id="corr-1",
            payload={"raw_text": "Carrara"},
            metadata=AgentCallMetadata(source_service="backend", operation="geo_intake"),
        ).model_dump(mode="json"),
    )

    assert response.status_code == 401


def test_geo_intake_agent_service_returns_structured_result(monkeypatch):
    from src.adk_agents.geo_intake_agent.main import app

    monkeypatch.setattr("src.adk_agents.shared_runtime_http.verify_internal_oidc_bearer", lambda *args, **kwargs: True)
    app.state.runner = lambda request, settings: {
        "intent": "show_chunk_map",
        "raw_text": "Carrara",
        "region_candidates": [
            {
                "display_name": "Carrara",
                "official_name": "Carrara",
                "state": "QLD",
                "confidence": 0.88,
                "source": "geo_intake_agent",
            }
        ],
        "chunk_ids": [],
        "selection_mode": None,
        "selected_fragment_index": None,
        "selected_parcel_query": None,
        "needs_clarification": False,
        "confirmation_text": "Carrara",
    }
    client = TestClient(app)

    response = client.post(
        "/invoke",
        headers={"Authorization": "Bearer test"},
        json=GeoAgentServiceRequest(
            contract_version="v1",
            correlation_id="corr-1",
            payload={"raw_text": "Carrara"},
            metadata=AgentCallMetadata(source_service="backend", operation="geo_intake"),
        ).model_dump(mode="json"),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["result"]["intent"] == "show_chunk_map"


def test_geo_spatial_planning_agent_service_returns_structured_result(monkeypatch):
    from src.adk_agents.geo_spatial_planning_agent.main import app

    monkeypatch.setattr("src.adk_agents.shared_runtime_http.verify_internal_oidc_bearer", lambda *args, **kwargs: True)
    app.state.runner = lambda request, settings: {
        "planning_mode": "region_chunk_planning",
        "chunks": [
            {
                "chunk_id": "chunk_001",
                "fragment_id": None,
                "assigned_parcel_ids": ["parcel-1"],
                "reason": "Grouped together.",
            }
        ],
        "fragments": [],
        "unassigned_parcel_ids": [],
        "warnings": [],
    }
    client = TestClient(app)

    response = client.post(
        "/invoke",
        headers={"Authorization": "Bearer test"},
        json=GeoAgentServiceRequest(
            contract_version="v1",
            correlation_id="corr-2",
            payload={
                "planning_mode": "region_chunk_planning",
                "scope_id": "region-1",
                "scope_name": "Carrara",
                "image_bytes_base64": "aW1hZ2U=",
                "image_mime_type": "image/png",
                "parcel_catalog": [],
                "constraints": {},
                "validation_errors": [],
            },
            metadata=AgentCallMetadata(source_service="backend", operation="geo_spatial_planning"),
        ).model_dump(mode="json"),
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["result"]["planning_mode"] == "region_chunk_planning"
