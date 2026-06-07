"""HTTP adapter for the external geo spatial planning agent service."""
from __future__ import annotations

import base64

from src.adk_agents.geo_spatial_planning_agent.contracts import GeoSpatialPlanningAgentOutput
from src.domain.contracts.geo_ports import GeoSpatialPlanningAgentPort
from src.domain.geo import (
    ChunkPuzzlePlanningResult,
    RegionChunkPlanningResult,
    SpatialPlanningAssignment,
    SpatialPlanningParcelCatalogEntry,
    SpatialPlanningValidationError,
)

from ..shared_agent_http import invoke_agent_service


class HttpGeoSpatialPlanningAgentAdapter(GeoSpatialPlanningAgentPort):
    """Invoke the external geo spatial planning service and map its output into domain planning models."""

    def __init__(self, *, settings) -> None:
        self._settings = settings

    async def plan_region_chunks(
        self,
        *,
        image_bytes: bytes,
        image_mime_type: str,
        region_id: str,
        region_name: str,
        parcel_catalog: list[SpatialPlanningParcelCatalogEntry],
        constraints: dict[str, object],
        validation_errors: list[SpatialPlanningValidationError] | None = None,
    ) -> RegionChunkPlanningResult:
        payload = await self._invoke(
            request_payload={
                "planning_mode": "region_chunk_planning",
                "scope_id": region_id,
                "scope_name": region_name,
                "image_bytes_base64": base64.b64encode(image_bytes).decode("ascii"),
                "image_mime_type": image_mime_type,
                "parcel_catalog": [entry.model_dump(mode="json") for entry in parcel_catalog],
                "constraints": constraints,
                "validation_errors": [error.model_dump(mode="json") for error in (validation_errors or [])],
            },
            job_id=region_id,
        )
        return RegionChunkPlanningResult(
            planning_mode="region_chunk_planning",
            chunks=[
                SpatialPlanningAssignment(
                    group_id=str(item.chunk_id or item.fragment_id or "").strip(),
                    assigned_parcel_ids=list(item.assigned_parcel_ids),
                    reason=item.reason,
                )
                for item in payload.chunks
            ],
            unassigned_parcel_ids=list(payload.unassigned_parcel_ids),
            warnings=list(payload.warnings),
        )

    async def plan_chunk_puzzle_fragments(
        self,
        *,
        image_bytes: bytes,
        image_mime_type: str,
        chunk_id: str,
        region_name: str,
        parcel_catalog: list[SpatialPlanningParcelCatalogEntry],
        constraints: dict[str, object],
        validation_errors: list[SpatialPlanningValidationError] | None = None,
    ) -> ChunkPuzzlePlanningResult:
        payload = await self._invoke(
            request_payload={
                "planning_mode": "chunk_puzzle_planning",
                "scope_id": chunk_id,
                "scope_name": region_name,
                "image_bytes_base64": base64.b64encode(image_bytes).decode("ascii"),
                "image_mime_type": image_mime_type,
                "parcel_catalog": [entry.model_dump(mode="json") for entry in parcel_catalog],
                "constraints": constraints,
                "validation_errors": [error.model_dump(mode="json") for error in (validation_errors or [])],
            },
            job_id=chunk_id,
        )
        return ChunkPuzzlePlanningResult(
            planning_mode="chunk_puzzle_planning",
            fragments=[
                SpatialPlanningAssignment(
                    group_id=str(item.fragment_id or item.chunk_id or "").strip(),
                    assigned_parcel_ids=list(item.assigned_parcel_ids),
                    reason=item.reason,
                )
                for item in payload.fragments
            ],
            unassigned_parcel_ids=list(payload.unassigned_parcel_ids),
            warnings=list(payload.warnings),
        )

    async def _invoke(self, *, request_payload: dict[str, object], job_id: str) -> GeoSpatialPlanningAgentOutput:
        payload = await invoke_agent_service(
            service_url=str(getattr(self._settings, "geo_spatial_planning_agent_service_url", "") or "").strip(),
            audience=getattr(self._settings, "geo_spatial_planning_agent_audience", None),
            request_payload=request_payload,
            source_service="geoproperty-backend",
            operation="geo_spatial_planning",
            timeout_seconds=int(getattr(self._settings, "geo_agent_request_timeout_seconds", 60) or 60),
            max_retries=int(getattr(self._settings, "geo_agent_max_retries", 1) or 1),
            job_id=job_id,
        )
        return GeoSpatialPlanningAgentOutput.model_validate(payload)
