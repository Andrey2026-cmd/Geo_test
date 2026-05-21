"""Compatibility facade for ingress payload contracts.

This module remains as the stable import surface for existing callers, while the
actual transport-specific contracts now live in dedicated modules:

- `telegram_payloads.py`
- `pubsub_payloads.py`
- `ingress_payload_support.py`
- `internal_task_payloads.py`
"""
from __future__ import annotations

from src.entrypoints.ingress_payload_support import (
    IngressBodyTooLargeError,
    IngressValidationError,
    MAX_INGRESS_BODY_BYTES,
    parse_json_model,
    read_request_body_with_limit,
)
from src.entrypoints.internal_task_payloads import MemorySummaryTaskRequest
from src.entrypoints.pubsub_payloads import (
    MAX_PUBSUB_DATA_LENGTH,
    PubSubDocumentMedia,
    PubSubNormalizedPayload,
    PubSubPhotoMedia,
    PubSubPhotoSize,
    PubSubPushMessage,
    PubSubPushRequest,
    PubSubVoiceMedia,
    decode_pubsub_payload,
)
from src.entrypoints.telegram_payloads import (
    MAX_IDENTIFIER_LENGTH,
    MAX_TELEGRAM_TEXT_LENGTH,
    TelegramChat,
    TelegramDocument,
    TelegramMessage,
    TelegramPhotoSize,
    TelegramUser,
    TelegramVoice,
    TelegramWebhookRequest,
)

__all__ = [
    "IngressBodyTooLargeError",
    "IngressValidationError",
    "MAX_IDENTIFIER_LENGTH",
    "MAX_INGRESS_BODY_BYTES",
    "MAX_PUBSUB_DATA_LENGTH",
    "MAX_TELEGRAM_TEXT_LENGTH",
    "MemorySummaryTaskRequest",
    "PubSubDocumentMedia",
    "PubSubNormalizedPayload",
    "PubSubPhotoMedia",
    "PubSubPhotoSize",
    "PubSubPushMessage",
    "PubSubPushRequest",
    "PubSubVoiceMedia",
    "TelegramChat",
    "TelegramDocument",
    "TelegramMessage",
    "TelegramPhotoSize",
    "TelegramUser",
    "TelegramVoice",
    "TelegramWebhookRequest",
    "decode_pubsub_payload",
    "parse_json_model",
    "read_request_body_with_limit",
]
