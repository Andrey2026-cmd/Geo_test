from types import SimpleNamespace

import pytest

from src.adapters.imagery.queensland_imagery.provider import QueenslandImageryProvider
from src.domain.geo import Coordinate
from src.domain.imagery import ImageryRequest


class _FakeResponse:
    def __init__(self, *, payload=None, content: bytes = b"", headers: dict | None = None) -> None:
        self._payload = payload
        self.content = content
        self.headers = headers or {}

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self._payload


class _FakeAsyncClient:
    responses: list[_FakeResponse] = []
    calls: list[tuple[str, dict | None]] = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, params: dict | None = None) -> _FakeResponse:
        self.calls.append((url, params))
        return self.responses.pop(0)


@pytest.mark.asyncio
async def test_fetch_frame_downloads_exported_imagery(monkeypatch):
    monkeypatch.setattr("src.adapters.imagery.queensland_imagery.provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.responses = [
        _FakeResponse(payload={"href": "https://cdn.example.com/fragment.jpg"}),
        _FakeResponse(content=b"image-bytes", headers={"content-type": "image/jpeg"}),
    ]
    provider = QueenslandImageryProvider(
        settings=SimpleNamespace(qld_imagery_export_url="https://imagery.example.com/exportImage")
    )

    frame = await provider.fetch_frame(
        ImageryRequest(
            fragment_id="fragment-001",
            bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
            bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
            width_px=1600,
            height_px=1600,
        )
    )

    assert frame.fragment_id == "fragment-001"
    assert frame.image_uri == "https://cdn.example.com/fragment.jpg"
    assert frame.provider == "qld_imagery_export_image"
    assert frame.content_type == "image/jpeg"
    assert frame.image_bytes == b"image-bytes"
    assert _FakeAsyncClient.calls[0][0] == "https://imagery.example.com/exportImage"
    assert _FakeAsyncClient.calls[1][0] == "https://cdn.example.com/fragment.jpg"
