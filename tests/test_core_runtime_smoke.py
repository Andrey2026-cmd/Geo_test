import base64
import json

from fastapi.testclient import TestClient

from src.domain.pipeline_status import PipelineResult
from src.main import app
from src.services.rate_limit.contracts import RateLimitDecision


def _pubsub_request_payload(data: dict) -> dict:
    encoded = base64.b64encode(json.dumps(data).encode("utf-8")).decode("utf-8")
    return {"message": {"data": encoded}}


def test_webhook_publish_failure_returns_non_200(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.telegram_webhook_routes.has_valid_token", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "src.entrypoints.telegram_webhook_routes.ingress_rate_limiter",
        lambda _settings: type("AllowAll", (), {"allow": lambda *_args, **_kwargs: RateLimitDecision(status="allowed")})(),
    )
    monkeypatch.setattr(
        "src.entrypoints.telegram_webhook_routes.ingress_global_safety_limiter",
        lambda _settings: type("AllowAll", (), {"allow": lambda *_args, **_kwargs: RateLimitDecision(status="allowed")})(),
    )
    monkeypatch.setattr(
        "src.entrypoints.telegram_webhook_routes.publish_normalized_update",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("boom")),
    )

    response = client.post(
        "/webhook/telegram",
        json={
            "update_id": 1,
            "message": {"message_id": 10, "date": 1710000000, "from": {"id": 1}, "chat": {"id": 1}, "text": "Carrara"},
        },
    )

    assert response.status_code == 503
    assert response.json()["pipeline_status"] == "failed"


def test_webhook_publish_success_returns_200(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.telegram_webhook_routes.has_valid_token", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "src.entrypoints.telegram_webhook_routes.ingress_rate_limiter",
        lambda _settings: type("AllowAll", (), {"allow": lambda *_args, **_kwargs: RateLimitDecision(status="allowed")})(),
    )
    monkeypatch.setattr(
        "src.entrypoints.telegram_webhook_routes.ingress_global_safety_limiter",
        lambda _settings: type("AllowAll", (), {"allow": lambda *_args, **_kwargs: RateLimitDecision(status="allowed")})(),
    )
    monkeypatch.setattr("src.entrypoints.telegram_webhook_routes.publish_normalized_update", lambda *_args, **_kwargs: "id")

    response = client.post(
        "/webhook/telegram",
        json={
            "update_id": 1,
            "message": {"message_id": 10, "date": 1710000000, "from": {"id": 1}, "chat": {"id": 1}, "text": "Carrara"},
        },
    )

    assert response.status_code == 200
    assert response.json()["pipeline_status"] == "success"


def test_pubsub_success_marks_completed(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.pubsub_routes.verify_pubsub_oidc_jwt", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.start_normalized_event_processing",
        lambda **_kwargs: type("S", (), {"decision": "started", "should_process": True, "status": "processing"})(),
    )
    completed = {"called": False}
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.complete_normalized_event_processing",
        lambda *_args, **_kwargs: completed.__setitem__("called", True),
    )
    monkeypatch.setattr("src.entrypoints.pubsub_pipeline.fail_normalized_event_processing", lambda *_args, **_kwargs: None)

    class _Svc:
        async def handle_normalized_message(self, _normalized):
            return PipelineResult(status="success", reply_text="ok")

    monkeypatch.setattr("src.entrypoints.pubsub_routes.geo_ingress_orchestrator", lambda _settings=None: _Svc())

    response = client.post(
        "/pubsub",
        json=_pubsub_request_payload(
            {"channel": "telegram", "source_identity": "1", "event_identity": "1", "conversation_identity": "1", "text": "Carrara"}
        ),
    )

    assert response.status_code == 200
    assert completed["called"] is True


def test_pubsub_processing_error_marks_failed(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.pubsub_routes.verify_pubsub_oidc_jwt", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.start_normalized_event_processing",
        lambda **_kwargs: type("S", (), {"decision": "started", "should_process": True, "status": "processing"})(),
    )
    failed = {"called": False}
    monkeypatch.setattr("src.entrypoints.pubsub_pipeline.complete_normalized_event_processing", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.fail_normalized_event_processing",
        lambda *_args, **_kwargs: failed.__setitem__("called", True),
    )

    class _Svc:
        async def handle_normalized_message(self, _normalized):
            raise RuntimeError("geo processing")

    monkeypatch.setattr("src.entrypoints.pubsub_routes.geo_ingress_orchestrator", lambda _settings=None: _Svc())

    response = client.post(
        "/pubsub",
        json=_pubsub_request_payload(
            {"channel": "telegram", "source_identity": "1", "event_identity": "1", "conversation_identity": "1", "text": "Carrara"}
        ),
    )

    assert response.status_code == 500
    assert response.json()["error"] == "geo_processing_failed"
    assert failed["called"] is True


def test_pubsub_deterministic_failure_returns_200_without_retry(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.pubsub_routes.verify_pubsub_oidc_jwt", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.start_normalized_event_processing",
        lambda **_kwargs: type("S", (), {"decision": "started", "should_process": True, "status": "processing"})(),
    )
    completed = {"called": False}
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.complete_normalized_event_processing",
        lambda *_args, **_kwargs: completed.__setitem__("called", True),
    )
    monkeypatch.setattr("src.entrypoints.pubsub_pipeline.fail_normalized_event_processing", lambda *_args, **_kwargs: None)

    class _Svc:
        async def handle_normalized_message(self, _normalized):
            return PipelineResult(
                status="failed",
                reply_text="Chunk processing failed",
                error_type="deterministic_planner_failure",
            )

    monkeypatch.setattr("src.entrypoints.pubsub_routes.geo_ingress_orchestrator", lambda _settings=None: _Svc())

    response = client.post(
        "/pubsub",
        json=_pubsub_request_payload(
            {"channel": "telegram", "source_identity": "1", "event_identity": "1", "conversation_identity": "1", "text": "Carrara"}
        ),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["pipeline_status"] == "failed"
    assert completed["called"] is True


def test_pubsub_duplicate_in_progress_returns_200(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr("src.entrypoints.pubsub_routes.verify_pubsub_oidc_jwt", lambda *_args, **_kwargs: True)

    async def _process(*_args, **_kwargs):
        return type("Outcome", (), {"kind": "already_processing", "pipeline_status": "partial"})()

    monkeypatch.setattr("src.entrypoints.pubsub_routes.process_pubsub_normalized_event", _process)

    response = client.post(
        "/pubsub",
        json=_pubsub_request_payload(
            {"channel": "telegram", "source_identity": "1", "event_identity": "1", "conversation_identity": "1", "text": "Carrara"}
        ),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "already_processing"
    assert response.json()["pipeline_status"] == "success"
