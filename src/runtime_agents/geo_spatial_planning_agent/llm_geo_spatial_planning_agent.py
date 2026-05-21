"""Runtime implementation of the internal Geo spatial planning agent."""
from __future__ import annotations

from src.domain.contracts.geo_ports import GeoSpatialPlanningAgentPort
from src.domain.geo import (
    ChunkPuzzlePlanningResult,
    RegionChunkPlanningResult,
    SpatialPlanningAssignment,
    SpatialPlanningParcelCatalogEntry,
    SpatialPlanningValidationError,
)
from src.llm.llm_base_contracts import LLMMeta
from src.llm.llm_service import LLMService


class LLMGeoSpatialPlanningAgent(GeoSpatialPlanningAgentPort):
    """Run the internal planning agent in structured mode without side effects."""

    def __init__(self, *, llm_service: LLMService, request_timeout_seconds: int = 90) -> None:
        self._llm_service = llm_service
        self._request_timeout_seconds = max(1, int(request_timeout_seconds))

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
        result = await self._run_planning_task(
            planning_mode="region_chunk_planning",
            scope_id=region_id,
            scope_name=region_name,
            image_bytes=image_bytes,
            image_mime_type=image_mime_type,
            parcel_catalog=parcel_catalog,
            constraints=constraints,
            validation_errors=validation_errors,
        )
        return RegionChunkPlanningResult(
            planning_mode="region_chunk_planning",
            chunks=[
                SpatialPlanningAssignment(
                    group_id=str(item.get("chunk_id") or f"chunk_{index:03d}"),
                    assigned_parcel_ids=[str(parcel_id) for parcel_id in item.get("assigned_parcel_ids", [])],
                    reason=str(item.get("reason") or "").strip(),
                )
                for index, item in enumerate(result.get("chunks", []), start=1)
            ],
            unassigned_parcel_ids=[str(parcel_id) for parcel_id in result.get("unassigned_parcel_ids", [])],
            warnings=[str(item) for item in result.get("warnings", [])],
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
        result = await self._run_planning_task(
            planning_mode="chunk_puzzle_planning",
            scope_id=chunk_id,
            scope_name=region_name,
            image_bytes=image_bytes,
            image_mime_type=image_mime_type,
            parcel_catalog=parcel_catalog,
            constraints=constraints,
            validation_errors=validation_errors,
        )
        return ChunkPuzzlePlanningResult(
            planning_mode="chunk_puzzle_planning",
            fragments=[
                SpatialPlanningAssignment(
                    group_id=str(item.get("fragment_id") or f"puzzle_{index:03d}"),
                    assigned_parcel_ids=[str(parcel_id) for parcel_id in item.get("assigned_parcel_ids", [])],
                    reason=str(item.get("reason") or "").strip(),
                )
                for index, item in enumerate(result.get("fragments", []), start=1)
            ],
            unassigned_parcel_ids=[str(parcel_id) for parcel_id in result.get("unassigned_parcel_ids", [])],
            warnings=[str(item) for item in result.get("warnings", [])],
        )

    async def _run_planning_task(
        self,
        *,
        planning_mode: str,
        scope_id: str,
        scope_name: str,
        image_bytes: bytes,
        image_mime_type: str,
        parcel_catalog: list[SpatialPlanningParcelCatalogEntry],
        constraints: dict[str, object],
        validation_errors: list[SpatialPlanningValidationError] | None,
    ) -> dict[str, object]:
        llm_result = await self._llm_service.run(
            "geo_spatial_planning_task",
            payload={
                "planning_mode": planning_mode,
                "scope_id": scope_id,
                "scope_name": scope_name,
                "parcel_catalog": [entry.model_dump() for entry in parcel_catalog],
                "constraints": constraints,
                "validation_errors": [error.model_dump() for error in (validation_errors or [])],
                "image_bytes": image_bytes,
                "image_mime_type": image_mime_type,
                "timeout_s": self._request_timeout_seconds,
            },
            meta=LLMMeta(job_id=scope_id),
        )
        if not llm_result.ok:
            message = llm_result.error["message"] if llm_result.error else "geo_spatial_planning_failed"
            raise ValueError(str(message))
        return llm_result.data or {}
