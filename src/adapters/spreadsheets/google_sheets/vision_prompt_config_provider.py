"""Read-only Google Sheets provider for vision prompt configuration."""
from __future__ import annotations

import asyncio
import time

import httpx

from src.domain.contracts.geo_ports import VisionPromptConfigProviderPort
from src.domain.vision_config import VisionPromptConfig
from .vision_prompt_config_provider_support import build_vision_prompt_config, get_sheet_values, load_access_token


class GoogleSheetsVisionPromptConfigProvider(VisionPromptConfigProviderPort):
    """Load customer-editable vision prompt config from dedicated spreadsheet tabs."""

    def __init__(self, *, settings, timeout_s: float = 30.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s
        self._cache_ttl_seconds = max(1, int(getattr(settings, "vision_prompt_cache_ttl_seconds", 300) or 300))
        self._cached_config: VisionPromptConfig | None = None
        self._cached_at_monotonic: float = 0.0
        self._lock = asyncio.Lock()

    async def load_config(self) -> VisionPromptConfig:
        cached = self._get_cached_config()
        if cached is not None:
            return cached

        async with self._lock:
            cached = self._get_cached_config()
            if cached is not None:
                return cached

            config = await self._load_config_uncached()
            self._cached_config = config
            self._cached_at_monotonic = time.monotonic()
            return config

    async def _load_config_uncached(self) -> VisionPromptConfig:
        spreadsheet_id = str(self._settings.google_sheets_spreadsheet_id or "").strip()
        if not spreadsheet_id:
            raise ValueError("Google Sheets spreadsheet id is not configured")

        token = load_access_token()
        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            feature_rows = await get_sheet_values(
                client=client,
                spreadsheet_id=spreadsheet_id,
                value_range="VisionFeatureCatalog!A:L",
                token=token,
            )
        return build_vision_prompt_config(
            feature_rows=feature_rows,
        )

    def _get_cached_config(self) -> VisionPromptConfig | None:
        if self._cached_config is None:
            return None
        if (time.monotonic() - self._cached_at_monotonic) >= self._cache_ttl_seconds:
            return None
        return self._cached_config
