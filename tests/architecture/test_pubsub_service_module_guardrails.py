from pathlib import Path


def test_pubsub_service_stays_a_thin_orchestration_module() -> None:
    content = Path("src/services/pubsub/pubsub_service.py").read_text(encoding="utf-8")

    assert "Pub/Sub publishing orchestration helpers." in content
    assert "PubSubNormalizedPayload.model_validate" not in content
    assert "json.dumps" not in content
    assert "PublisherClient()" not in content
