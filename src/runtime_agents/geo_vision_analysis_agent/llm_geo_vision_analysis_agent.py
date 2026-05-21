"""Runtime implementation of the internal Geo vision analysis agent."""
from __future__ import annotations

import asyncio
import time

from src.domain.contracts.geo_ports import VisionAnalyzerPort, VisionPromptConfigProviderPort
from src.domain.geo import MapFragment
from src.domain.imagery import ImageZone, ImageryFrame, VisionFeature, VisionFinding
from src.llm.llm_base_contracts import LLMMeta
from src.llm.llm_service import LLMService
import logging

logger = logging.getLogger(__name__)


class LLMGeoVisionAnalysisAgent(VisionAnalyzerPort):
    """Run the internal vision analysis agent with Sheets-driven config."""

    def __init__(
        self,
        *,
        llm_service: LLMService,
        prompt_config_provider: VisionPromptConfigProviderPort,
        min_interval_seconds: float = 1.0,
        request_timeout_seconds: int = 60,
    ) -> None:
        self._llm_service = llm_service
        self._prompt_config_provider = prompt_config_provider
        self._min_interval_seconds = max(0.0, float(min_interval_seconds))
        self._request_timeout_seconds = max(1, int(request_timeout_seconds))
        self._throttle_lock = asyncio.Lock()
        self._last_started_at_monotonic = 0.0

    async def analyze(
        self,
        frame: ImageryFrame,
        fragment: MapFragment,
        *,
        analysis_stage: str,
    ) -> list[VisionFinding]:
        config = await self._prompt_config_provider.load_config()
        await self._wait_for_turn()
        llm_result = await self._llm_service.run(
            "geo_vision_analysis_task",
            payload={
                "analysis_stage": analysis_stage,
                "fragment_context": {
                    "fragment_id": fragment.fragment_id,
                    "region_id": fragment.region_id,
                    "parcel_ids": fragment.parcel_ids,
                    "analysis_parcel_ids": fragment.analysis_parcel_ids,
                    "allowed_analysis_parcel_ids": fragment.analysis_parcel_ids,
                    "deferred_parcel_ids": fragment.deferred_parcel_ids,
                    "feature_catalog": [
                        feature.model_dump()
                        for feature in config.features
                        if feature.enabled
                        and (
                            (analysis_stage == "stage1_screening" and feature.stage1_enabled)
                            or (analysis_stage == "stage2_detailed_review" and feature.stage2_enabled)
                        )
                    ],
                },
                "image_bytes": frame.image_bytes,
                "image_mime_type": frame.content_type,
                "timeout_s": self._request_timeout_seconds,
            },
            meta=LLMMeta(job_id=fragment.fragment_id),
        )
        if not llm_result.ok:
            message = llm_result.error["message"] if llm_result.error else "geo_vision_analysis_failed"
            raise ValueError(str(message))

        data = llm_result.data or {}
        allowed_features = [
            feature
            for feature in config.features
            if feature.enabled
            and (
                (analysis_stage == "stage1_screening" and feature.stage1_enabled)
                or (analysis_stage == "stage2_detailed_review" and feature.stage2_enabled)
            )
        ]
        feature_index = {feature.feature_key: feature for feature in allowed_features}
        findings: list[VisionFinding] = []
        for parcel_payload in data.get("parcels", []):
            parcel_id = str(parcel_payload.get("parcel_id") or "").strip()
            if not parcel_id or parcel_id not in fragment.analysis_parcel_ids:
                continue
            for finding_payload in parcel_payload.get("findings", []):
                feature_key = str(finding_payload.get("feature_key") or "").strip()
                feature_config = feature_index.get(feature_key)
                if feature_config is None:
                    continue
                zone_payload = finding_payload.get("image_zone") or {}
                findings.append(
                    VisionFinding(
                        parcel_id=parcel_id,
                        feature=VisionFeature(
                            feature_key=feature_config.feature_key,
                            feature_label=feature_config.feature_label,
                            category=feature_config.category,
                        ),
                        confidence=float(finding_payload.get("confidence") or 0.0),
                        evidence_description=str(finding_payload.get("evidence_description") or "").strip() or feature_config.prompt_description,
                        image_zone=ImageZone(
                            zone_type="bbox",
                            x=float(zone_payload.get("x") or 0.0),
                            y=float(zone_payload.get("y") or 0.0),
                            width=float(zone_payload.get("width") or 1.0),
                            height=float(zone_payload.get("height") or 1.0),
                        ),
                        is_ambiguous=bool(finding_payload.get("is_ambiguous") or False),
                        ambiguity_reason=str(finding_payload.get("ambiguity_reason") or "").strip() or None,
                    )
            )
        return findings

    async def _wait_for_turn(self) -> None:
        if self._min_interval_seconds <= 0:
            return
        async with self._throttle_lock:
            elapsed = time.monotonic() - self._last_started_at_monotonic
            remaining = self._min_interval_seconds - elapsed
            if remaining > 0:
                await asyncio.sleep(remaining)
            self._last_started_at_monotonic = time.monotonic()
