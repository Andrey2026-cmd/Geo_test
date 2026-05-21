"""Pub/Sub ingress DTOs and decoding helpers."""
from __future__ import annotations

import base64
import binascii
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from src.entrypoints.ingress_payload_support import IngressValidationError
from src.entrypoints.telegram_payloads import MAX_IDENTIFIER_LENGTH, MAX_TELEGRAM_TEXT_LENGTH

MAX_PUBSUB_DATA_LENGTH = 200_000


class PubSubPushMessage(BaseModel):
    """Pub/Sub push envelope message contract."""

    model_config = ConfigDict(extra="allow")

    data: str = Field(min_length=1, max_length=MAX_PUBSUB_DATA_LENGTH)
    attributes: dict[str, str] | None = None
    message_id: str | None = Field(default=None, alias="messageId", max_length=MAX_IDENTIFIER_LENGTH)
    publish_time: str | None = Field(default=None, alias="publishTime", max_length=64)


class PubSubPushRequest(BaseModel):
    """Pub/Sub push request contract received by the backend."""

    model_config = ConfigDict(extra="allow")

    message: PubSubPushMessage
    subscription: str | None = Field(default=None, max_length=MAX_IDENTIFIER_LENGTH)
    delivery_attempt: int | None = Field(default=None, alias="deliveryAttempt")


class PubSubVoiceMedia(BaseModel):
    """Normalized voice media payload forwarded from Telegram ingress."""

    model_config = ConfigDict(extra="forbid")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    duration: int | None = None
    mime_type: str | None = Field(default=None, max_length=128)
    file_size: int | None = None


class PubSubPhotoSize(BaseModel):
    """Normalized Telegram photo-size payload forwarded through Pub/Sub."""

    model_config = ConfigDict(extra="forbid")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)


class PubSubPhotoMedia(BaseModel):
    """Normalized photo media payload forwarded through Pub/Sub."""

    model_config = ConfigDict(extra="forbid")

    sizes: list[PubSubPhotoSize] = Field(min_length=1)


class PubSubDocumentMedia(BaseModel):
    """Normalized document media payload forwarded through Pub/Sub."""

    model_config = ConfigDict(extra="forbid")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    file_name: str | None = Field(default=None, max_length=255)
    mime_type: str | None = Field(default=None, max_length=128)
    file_size: int | None = None


class PubSubNormalizedPayload(BaseModel):
    """Backend-normalized ingress payload delivered through Pub/Sub."""

    model_config = ConfigDict(extra="forbid")

    channel: str = Field(min_length=1, max_length=32)
    source_identity: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    conversation_identity: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    event_identity: str | int
    external_user_id: str | int | None = None
    content_type: Literal["text", "voice", "photo", "document"] = "text"
    text: str | None = Field(default=None, max_length=MAX_TELEGRAM_TEXT_LENGTH)
    timestamp: str | None = Field(default=None, max_length=64)
    username: str | None = Field(default=None, max_length=64)
    media: PubSubVoiceMedia | PubSubPhotoMedia | PubSubDocumentMedia | None = None

    @model_validator(mode="after")
    def validate_content_media_contract(self) -> "PubSubNormalizedPayload":
        """Ensure media shape matches the declared normalized content type."""
        if self.content_type == "text":
            if self.media is not None:
                raise ValueError("text_content_must_not_include_media")
            return self
        if self.media is None:
            raise ValueError("media_payload_required_for_non_text_content")
        if self.content_type == "voice" and not isinstance(self.media, PubSubVoiceMedia):
            raise ValueError("voice_content_requires_voice_media")
        if self.content_type == "photo" and not isinstance(self.media, PubSubPhotoMedia):
            raise ValueError("photo_content_requires_photo_media")
        if self.content_type == "document" and not isinstance(self.media, PubSubDocumentMedia):
            raise ValueError("document_content_requires_document_media")
        return self


def decode_pubsub_payload(body: PubSubPushRequest) -> dict[str, Any]:
    """Decode and validate one normalized Pub/Sub ingress payload."""
    try:
        decoded_bytes = base64.b64decode(body.message.data)
    except (ValueError, binascii.Error) as exc:
        raise IngressValidationError("invalid_pubsub_base64") from exc

    try:
        payload = json.loads(decoded_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IngressValidationError("invalid_pubsub_message") from exc

    try:
        normalized = PubSubNormalizedPayload.model_validate(payload)
    except ValidationError as exc:
        raise IngressValidationError("invalid_pubsub_message") from exc

    return normalized.model_dump()
