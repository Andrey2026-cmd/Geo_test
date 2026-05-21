"""Queensland imagery export adapter."""
from __future__ import annotations

from typing import Any

import httpx

from src.domain.contracts.geo_ports import ImageryProviderPort
from src.domain.imagery import ImageryFrame, ImageryRequest


class QueenslandImageryProvider(ImageryProviderPort):
    """Fetch source imagery from the Queensland exportImage service."""

    def __init__(self, *, settings, timeout_s: float = 60.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def fetch_frame(self, request: ImageryRequest) -> ImageryFrame:
        """Fetch one imagery frame and return the downloaded bytes with metadata."""
        export_url = str(self._settings.qld_imagery_export_url or "").strip()
        if not export_url:
            raise ValueError("QLD imagery export URL is not configured")

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            export_response = await client.get(
                export_url,
                params={
                    "f": "json",
                    "bbox": (
                        f"{request.bbox_min.longitude},{request.bbox_min.latitude},"
                        f"{request.bbox_max.longitude},{request.bbox_max.latitude}"
                    ),
                    "bboxSR": "4326",
                    "imageSR": "4326",
                    "size": f"{request.width_px},{request.height_px}",
                    "format": "jpg",
                },
            )
            export_response.raise_for_status()
            payload = export_response.json()
            image_uri = self._extract_href(payload)
            image_response = await client.get(image_uri)
            image_response.raise_for_status()
            content_type = str(image_response.headers.get("content-type") or "image/jpeg").strip()
            return ImageryFrame(
                fragment_id=request.fragment_id,
                image_uri=image_uri,
                provider="qld_imagery_export_image",
                content_type=content_type,
                image_bytes=image_response.content,
                width_px=request.width_px,
                height_px=request.height_px,
            )

    async def fetch_region_background(
        self,
        *,
        fragment_id: str,
        bbox_min,
        bbox_max,
        width_px: int,
        height_px: int,
    ) -> ImageryFrame:
        """Fetch a background frame for a whole-region or chunk-map overlay."""
        return await self.fetch_frame(
            ImageryRequest(
                fragment_id=fragment_id,
                bbox_min=bbox_min,
                bbox_max=bbox_max,
                width_px=width_px,
                height_px=height_px,
            )
        )

    @staticmethod
    def _extract_href(payload: Any) -> str:
        if not isinstance(payload, dict):
            raise ValueError("Queensland imagery export returned a non-dict payload")
        href = str(payload.get("href") or "").strip()
        if not href:
            raise ValueError("Queensland imagery export response is missing href")
        return href
