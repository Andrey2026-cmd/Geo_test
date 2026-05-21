"""Telegram ingress DTOs."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

MAX_TELEGRAM_TEXT_LENGTH = 4096
MAX_IDENTIFIER_LENGTH = 256


class TelegramVoice(BaseModel):
    """Telegram voice payload subset accepted by the backend."""

    model_config = ConfigDict(extra="allow")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    duration: int | None = None
    mime_type: str | None = Field(default=None, max_length=128)
    file_size: int | None = None


class TelegramPhotoSize(BaseModel):
    """Telegram photo-size payload subset accepted by the backend."""

    model_config = ConfigDict(extra="allow")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)


class TelegramDocument(BaseModel):
    """Telegram document payload subset accepted by the backend."""

    model_config = ConfigDict(extra="allow")

    file_id: str = Field(min_length=1, max_length=MAX_IDENTIFIER_LENGTH)
    file_name: str | None = Field(default=None, max_length=255)
    mime_type: str | None = Field(default=None, max_length=128)
    file_size: int | None = None


class TelegramUser(BaseModel):
    """Telegram user payload subset accepted by the backend."""

    model_config = ConfigDict(extra="allow")

    id: int


class TelegramChat(BaseModel):
    """Telegram chat payload subset accepted by the backend."""

    model_config = ConfigDict(extra="allow")

    id: int


class TelegramMessage(BaseModel):
    """Supported Telegram message payload for GeoProperty ingress."""

    model_config = ConfigDict(extra="allow")

    message_id: int
    date: int | float | str
    chat: TelegramChat
    from_user: TelegramUser = Field(alias="from")
    text: str | None = Field(default=None, max_length=MAX_TELEGRAM_TEXT_LENGTH)
    caption: str | None = Field(default=None, max_length=MAX_TELEGRAM_TEXT_LENGTH)
    voice: TelegramVoice | None = None
    photo: list[TelegramPhotoSize] | None = Field(default=None, min_length=1)
    document: TelegramDocument | None = None

    @model_validator(mode="after")
    def validate_supported_content(self) -> "TelegramMessage":
        """Reject Telegram message kinds that GeoProperty does not process."""
        if self.text is None and self.voice is None and self.photo is None and self.document is None:
            raise ValueError("unsupported_message_content")
        return self


class TelegramWebhookRequest(BaseModel):
    """Telegram webhook payload contract accepted by the backend ingress route."""

    model_config = ConfigDict(extra="forbid")

    update_id: int
    message: TelegramMessage | None = None
    edited_message: TelegramMessage | None = None
    callback_query: dict[str, Any] | None = None
    inline_query: dict[str, Any] | None = None
    channel_post: dict[str, Any] | None = None
    my_chat_member: dict[str, Any] | None = None

    @model_validator(mode="after")
    def validate_known_update_kind(self) -> "TelegramWebhookRequest":
        """Require at least one known Telegram update surface."""
        if (
            self.message is None
            and self.edited_message is None
            and self.callback_query is None
            and self.inline_query is None
            and self.channel_post is None
            and self.my_chat_member is None
        ):
            raise ValueError("unsupported_or_missing_update_type")
        return self

    @property
    def update_kind(self) -> str:
        """Return the first supported Telegram update kind present in the payload."""
        if self.message is not None:
            return "message"
        if self.edited_message is not None:
            return "edited_message"
        if self.callback_query is not None:
            return "callback_query"
        if self.inline_query is not None:
            return "inline_query"
        if self.channel_post is not None:
            return "channel_post"
        if self.my_chat_member is not None:
            return "my_chat_member"
        return "unknown"
