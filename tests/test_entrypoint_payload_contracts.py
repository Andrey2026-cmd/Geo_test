import base64
import json

import pytest

from src.entrypoints.ingress_payload_support import IngressValidationError
from src.entrypoints.payloads import TelegramWebhookRequest
from src.entrypoints.pubsub_payloads import PubSubPushRequest, decode_pubsub_payload


def test_telegram_webhook_request_reports_update_kind() -> None:
    payload = TelegramWebhookRequest.model_validate(
        {
            "update_id": 101,
            "message": {
                "message_id": 1,
                "date": 1716000000,
                "chat": {"id": 42},
                "from": {"id": 99},
                "text": "/new_task Carrara",
            },
        }
    )

    assert payload.update_kind == "message"


def test_decode_pubsub_payload_returns_normalized_dict() -> None:
    normalized = {
        "channel": "telegram",
        "source_identity": "42",
        "conversation_identity": "42",
        "event_identity": "evt-1",
        "content_type": "text",
        "text": "/start",
    }
    push_request = PubSubPushRequest.model_validate(
        {
            "message": {
                "data": base64.b64encode(json.dumps(normalized).encode("utf-8")).decode("utf-8"),
            }
        }
    )

    decoded = decode_pubsub_payload(push_request)

    assert decoded["channel"] == "telegram"
    assert decoded["text"] == "/start"


def test_decode_pubsub_payload_rejects_invalid_base64() -> None:
    push_request = PubSubPushRequest.model_validate({"message": {"data": "###not-base64###"}})

    with pytest.raises(IngressValidationError, match="invalid_pubsub_base64"):
        decode_pubsub_payload(push_request)
