"""Outbound Telegram adapter implementing the messaging port."""
from __future__ import annotations

from src.domain.contracts.geo_ports import MessagingChannelPort

from .telegram_client import TelegramClient


class TelegramMessagingAdapter(MessagingChannelPort):
    """Send user-visible messages through the Telegram Bot API."""

    def __init__(self, client: TelegramClient | None = None) -> None:
        self._client = client or TelegramClient()

    async def send_message(
        self,
        chat_id: str,
        text: str,
        *,
        reply_markup: dict[str, object] | None = None,
    ) -> None:
        """Send a plain text Telegram message."""
        await self._client.send_message(chat_id=chat_id, text=text, reply_markup=reply_markup)
