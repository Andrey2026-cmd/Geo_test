import json

from src.services.pubsub.payload_builder import build_normalized_pubsub_message
from src.services.pubsub.pubsub_service import publish_normalized_update


def test_build_normalized_pubsub_message_serializes_valid_payload() -> None:
    payload = {
        "channel": "telegram",
        "source_identity": "1001",
        "conversation_identity": "1001",
        "event_identity": "evt-1",
        "content_type": "text",
        "text": "/start",
    }

    data_bytes, source = build_normalized_pubsub_message(payload)

    assert json.loads(data_bytes.decode("utf-8"))["text"] == "/start"
    assert source == "telegram-webhook"


def test_publish_normalized_update_uses_built_message_and_topic(monkeypatch) -> None:
    published = {}

    class _Future:
        def result(self) -> str:
            return "pubsub-message-1"

    class _Publisher:
        def topic_path(self, project: str, topic: str) -> str:
            return f"projects/{project}/topics/{topic}"

        def publish(self, topic_path: str, *, data: bytes, source: str):
            published["topic_path"] = topic_path
            published["payload"] = json.loads(data.decode("utf-8"))
            published["source"] = source
            return _Future()

    monkeypatch.setattr("src.services.pubsub.pubsub_service.publisher_client", lambda: _Publisher())

    message_id = publish_normalized_update(
        {
            "channel": "telegram",
            "source_identity": "1001",
            "conversation_identity": "1001",
            "event_identity": "evt-1",
            "content_type": "text",
            "text": "Carrara",
        },
        topic="geo-topic",
        project_id="geo-project",
    )

    assert message_id == "pubsub-message-1"
    assert published["topic_path"] == "projects/geo-project/topics/geo-topic"
    assert published["payload"]["text"] == "Carrara"
    assert published["source"] == "telegram-webhook"
