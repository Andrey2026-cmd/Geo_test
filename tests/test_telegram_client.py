import pytest
import httpx

from src.adapters.messaging.telegram.telegram_client import TelegramClient
from src.settings import load_settings


def test_telegram_client_method_path_uses_trimmed_token(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-value\r\n")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")

    client = TelegramClient()

    assert client._method_path("sendMessage") == "/bottoken-value/sendMessage"


class _OkResponse:
    status_code = 200

    def raise_for_status(self) -> None:
        return None


class _BadGatewayResponse:
    status_code = 502
    text = '{"ok":false,"error_code":502,"description":"Bad Gateway"}'

    @property
    def request(self):
        return httpx.Request("POST", "https://api.telegram.org/botTOKEN/sendMessage")

    def raise_for_status(self) -> None:
        raise httpx.HTTPStatusError("502 Bad Gateway", request=self.request, response=self)


class _TooManyRequestsResponse:
    status_code = 429
    text = '{"ok":false,"error_code":429,"description":"Too Many Requests"}'

    @property
    def request(self):
        return httpx.Request("POST", "https://api.telegram.org/botTOKEN/sendMessage")

    def raise_for_status(self) -> None:
        raise httpx.HTTPStatusError("429 Too Many Requests", request=self.request, response=self)


@pytest.mark.asyncio
async def test_telegram_client_retries_retryable_http_status(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-value")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")
    client = TelegramClient(retry_backoff_seconds=0)
    calls = {"count": 0}

    async def _post(path, json):
        calls["count"] += 1
        if calls["count"] < 3:
            return _BadGatewayResponse()
        return _OkResponse()

    client._client.post = _post

    await client.send_message(chat_id="1", text="hello")

    assert calls["count"] == 3


@pytest.mark.asyncio
async def test_telegram_client_does_not_retry_non_retryable_http_status(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-value")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")
    client = TelegramClient(retry_backoff_seconds=0)
    calls = {"count": 0}

    async def _post(path, json):
        calls["count"] += 1
        return _TooManyRequestsResponse()

    client._client.post = _post

    with pytest.raises(httpx.HTTPStatusError):
        await client.send_message(chat_id="1", text="hello")

    assert calls["count"] == 1


@pytest.mark.asyncio
async def test_telegram_client_retries_network_errors(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-value")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")
    client = TelegramClient(retry_backoff_seconds=0)
    calls = {"count": 0}

    async def _post(path, json):
        calls["count"] += 1
        if calls["count"] < 3:
            raise httpx.ReadTimeout("timeout")
        return _OkResponse()

    client._client.post = _post

    await client.send_message(chat_id="1", text="hello")

    assert calls["count"] == 3


@pytest.mark.asyncio
async def test_telegram_client_sends_reply_markup_payload(monkeypatch):
    load_settings.cache_clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token-value")
    monkeypatch.setenv("GCP_PROJECT_ID", "proj")
    monkeypatch.setenv("PUBSUB_TOPIC_NAME", "topic")
    monkeypatch.setenv("VERTEX_PROJECT", "vertex-proj")
    client = TelegramClient(retry_backoff_seconds=0)
    captured: dict[str, object] = {}

    async def _post(path, json):
        captured["path"] = path
        captured["json"] = json
        return _OkResponse()

    client._client.post = _post

    await client.send_message(
        chat_id="1",
        text="hello",
        reply_markup={"keyboard": [[{"text": "Область"}]], "resize_keyboard": True},
    )

    assert captured["path"] == "/bottoken-value/sendMessage"
    assert captured["json"]["reply_markup"]["keyboard"][0][0]["text"] == "Область"
