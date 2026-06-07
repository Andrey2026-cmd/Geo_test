"""HTTP adapter for the external geo vision analysis agent service."""
from __future__ import annotations

import base64

from src.adk_agents.geo_vision_analysis_agent.contracts import GeoVisionAnalysisAgentOutput
from src.domain.contracts.geo_ports import VisionAnalyzerPort, VisionPromptConfigProviderPort
from src.domain.geo import MapFragment
from src.domain.imagery import ImageZone, ImageryFrame, VisionFeature, VisionFinding

from ..shared_agent_http import invoke_agent_service


class HttpGeoVisionAnalysisAgentAdapter(VisionAnalyzerPort):
    """Invoke the external geo vision service and map its response into backend domain findings."""

    def __init__(self, *, settings, prompt_config_provider: VisionPromptConfigProviderPort) -> None:
        self._settings = settings
        self._prompt_config_provider = prompt_config_provider

    async def analyze(
        self,
        frame: ImageryFrame,
        fragment: MapFragment,
        *,
        analysis_stage: str,
    ) -> list[VisionFinding]:
        config = await self._prompt_config_provider.load_config()
        allowed_features = [
            feature
            for feature in config.features
            if feature.enabled
            and (
                (analysis_stage == "stage1_screening" and feature.stage1_enabled)
                or (analysis_stage == "stage2_detailed_review" and feature.stage2_enabled)
            )
        ]
        payload = await invoke_agent_service(
            service_url=str(getattr(self._settings, "geo_vision_analysis_agent_service_url", "") or "").strip(),
            audience=getattr(self._settings, "geo_vision_analysis_agent_audience", None),
            request_payload={
                "analysis_stage": analysis_stage,
                "fragment_context": {
                    "fragment_id": fragment.fragment_id,
                    "region_id": fragment.region_id,
                    "parcel_ids": fragment.parcel_ids,
                    "analysis_parcel_ids": fragment.analysis_parcel_ids,
                    "allowed_analysis_parcel_ids": fragment.analysis_parcel_ids,
                    "deferred_parcel_ids": fragment.deferred_parcel_ids,
                    "feature_catalog": [feature.model_dump(mode="json") for feature in allowed_features],
                },
                "image_bytes_base64": base64.b64encode(frame.image_bytes).decode("ascii"),
                "image_mime_type": frame.content_type,
                "timeout_s": int(getattr(self._settings, "vision_analysis_timeout_seconds", 60) or 60),
            },
            source_service="geoproperty-backend",
            operation="geo_vision_analysis",
            timeout_seconds=int(getattr(self._settings, "geo_agent_request_timeout_seconds", 60) or 60),
            max_retries=int(getattr(self._settings, "geo_agent_max_retries", 1) or 1),
            job_id=fragment.fragment_id,
        )
        validated = GeoVisionAnalysisAgentOutput.model_validate(payload)
        feature_index = {feature.feature_key: feature for feature in allowed_features}
        findings: list[VisionFinding] = []
        for parcel_payload in validated.parcels:
            if parcel_payload.parcel_id not in fragment.analysis_parcel_ids:
                continue
            for finding_payload in parcel_payload.findings:
                feature_config = feature_index.get(finding_payload.feature_key)
                if feature_config is None:
                    continue
                findings.append(
                    VisionFinding(
                        parcel_id=parcel_payload.parcel_id,
                        feature=VisionFeature(
                            feature_key=feature_config.feature_key,
                            feature_label=feature_config.feature_label,
                            category=feature_config.category,
                        ),
                        confidence=finding_payload.confidence,
                        evidence_description=finding_payload.evidence_description or feature_config.prompt_description,
                        image_zone=ImageZone(
                            zone_type="bbox",
                            x=finding_payload.image_zone.x,
                            y=finding_payload.image_zone.y,
                            width=finding_payload.image_zone.width,
                            height=finding_payload.image_zone.height,
                        ),
                        is_ambiguous=finding_payload.is_ambiguous,
                        ambiguity_reason=finding_payload.ambiguity_reason,
                    )
                )
        return findings
