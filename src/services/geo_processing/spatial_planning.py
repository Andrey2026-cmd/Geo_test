"""Spatial planning orchestration with backend chunking and AI chunk-fragment execution."""
from __future__ import annotations

import logging
import time
from io import BytesIO
from pathlib import Path

from src.domain.contracts.geo_ports import GeoSpatialPlanningAgentPort, ImageryProviderPort
from src.domain.geo import (
    CadastralParcel,
    ChunkPuzzlePlanningResult,
    Coordinate,
    MapFragment,
    RegionChunk,
    RegionChunkMap,
    SpatialPlanningAssignment,
    SpatialPlanningParcelCatalogEntry,
    SpatialPlanningValidationError,
)
from src.domain.imagery import ImageryFrame, ImageryRequest
from src.use_cases.fragment_processing import Stage1PuzzlePlannerError
from src.use_cases.fragment_processing.chunking import build_region_chunk_map
from src.use_cases.fragment_processing.planner_support import (
    Bounds,
    expand_bounds,
    group_bounds,
    group_centroid,
    ground_span_m,
    merge_bounds,
    parcel_bounds,
    sorted_stage1_parcels,
)

logger = logging.getLogger(__name__)

_REGION_CHUNK_LAYOUT_VERSION = "chunk_layout_v2_backend"
_REGION_TARGET_PARCELS_PER_CHUNK = 300
_REGION_MAX_GROUND_SPAN_M = 2_400.0
_REGION_PADDING_M = 12.0
_STAGE1_MAX_PARCELS_PER_FRAGMENT = 24
_STAGE1_MAX_GROUND_SPAN_M = 360.0
_STAGE1_PADDING_M = 24.0
_PLANNING_IMAGE_WIDTH_PX = 1800
_PLANNING_IMAGE_HEIGHT_PX = 1200
_MAX_REPLAN_ATTEMPTS = 2


class SpatialPlanningError(ValueError):
    """Terminal backend planning failure after AI validation is exhausted."""


def _parcel_catalog_entry(parcel: CadastralParcel) -> SpatialPlanningParcelCatalogEntry:
    bounds = parcel_bounds(parcel)
    width_m, height_m = ground_span_m(bounds)
    return SpatialPlanningParcelCatalogEntry(
        parcel_id=parcel.parcel_id,
        centroid=parcel.geometry.centroid,
        bbox_min=Coordinate(longitude=bounds.min_lon, latitude=bounds.min_lat),
        bbox_max=Coordinate(longitude=bounds.max_lon, latitude=bounds.max_lat),
        approximate_area_m2=max(width_m * height_m, 0.0),
        simplified_polygon=_simplify_ring(parcel),
        lot_plan=parcel.lot_plan,
        address_text=parcel.address_text,
    )


def _simplify_ring(parcel: CadastralParcel, max_points: int = 12) -> list[Coordinate]:
    ring = parcel.geometry.rings[0] if parcel.geometry.rings else []
    if len(ring) <= max_points:
        return list(ring)
    step = max(1, len(ring) // max_points)
    sampled = ring[::step][:max_points]
    if sampled and sampled[-1] != ring[-1]:
        sampled[-1] = ring[-1]
    return sampled


def _planning_bounds(parcels: list[CadastralParcel], padding_m: float) -> Bounds:
    base_bounds = merge_bounds([parcel_bounds(parcel) for parcel in parcels])
    return expand_bounds(base_bounds, padding_m)


async def _fetch_planning_frame(
    *,
    imagery_provider: ImageryProviderPort,
    scope_id: str,
    bounds: Bounds,
) -> ImageryFrame:
    return await imagery_provider.fetch_frame(
        ImageryRequest(
            fragment_id=f"{scope_id}-planning",
            bbox_min=Coordinate(longitude=bounds.min_lon, latitude=bounds.min_lat),
            bbox_max=Coordinate(longitude=bounds.max_lon, latitude=bounds.max_lat),
            width_px=_PLANNING_IMAGE_WIDTH_PX,
            height_px=_PLANNING_IMAGE_HEIGHT_PX,
        )
    )


def _render_planning_image(
    *,
    frame: ImageryFrame,
    parcels: list[CadastralParcel],
    title: str,
    bounds: Bounds,
) -> bytes:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ModuleNotFoundError as exc:
        raise RuntimeError("Pillow is required for spatial planning image rendering but is not installed") from exc

    image = Image.open(BytesIO(frame.image_bytes)).convert("RGBA")
    overlay = Image.new("RGBA", image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = _load_font(ImageFont, 18)
    title_font = _load_font(ImageFont, 22)

    draw.rounded_rectangle([16, 16, 540, 72], radius=10, fill=(15, 23, 42, 210), outline=(255, 255, 255, 180), width=2)
    draw.text((28, 28), title, fill=(255, 255, 255, 255), font=title_font)

    for parcel in sorted_stage1_parcels(parcels):
        points = [
            _project_point(point.longitude, point.latitude, bounds=bounds, image_width=image.width, image_height=image.height)
            for point in parcel.geometry.rings[0]
        ]
        if len(points) >= 2:
            draw.line(points + [points[0]], fill=(255, 255, 255, 180), width=2)
        centroid = _project_point(
            parcel.geometry.centroid.longitude,
            parcel.geometry.centroid.latitude,
            bounds=bounds,
            image_width=image.width,
            image_height=image.height,
        )
        short_label = _parcel_planning_label(parcel)
        label_box = draw.textbbox((0, 0), short_label, font=font)
        label_w = (label_box[2] - label_box[0]) + 10
        label_h = (label_box[3] - label_box[1]) + 8
        left = max(8, min(image.width - label_w - 8, centroid[0] - (label_w // 2)))
        top = max(80, min(image.height - label_h - 8, centroid[1] - (label_h // 2)))
        draw.rounded_rectangle([left, top, left + label_w, top + label_h], radius=6, fill=(30, 41, 59, 220))
        draw.text((left + 5, top + 4), short_label, fill=(255, 255, 255, 255), font=font)

    composed = Image.alpha_composite(image, overlay).convert("RGB")
    output = BytesIO()
    composed.save(output, format="PNG")
    return output.getvalue()


def _project_point(longitude: float, latitude: float, *, bounds: Bounds, image_width: int, image_height: int) -> tuple[int, int]:
    padding = 24
    usable_width = image_width - (padding * 2)
    usable_height = image_height - (padding * 2)
    lon_span = max(bounds.max_lon - bounds.min_lon, 1e-9)
    lat_span = max(bounds.max_lat - bounds.min_lat, 1e-9)
    x = int(padding + (((longitude - bounds.min_lon) / lon_span) * usable_width))
    normalized_y = (latitude - bounds.min_lat) / lat_span
    y = int((image_height - padding) - (normalized_y * usable_height))
    return x, y


def _parcel_planning_label(parcel: CadastralParcel) -> str:
    """Return the stable parcel label shown on the planner image."""
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return lot_plan
    parcel_id = str(parcel.parcel_id).strip()
    if parcel_id:
        return parcel_id[-12:]
    return "parcel"


def _load_font(image_font_module, size: int):
    pil_dir = Path(image_font_module.__file__).resolve().parent
    candidates = [
        pil_dir / "fonts" / "DejaVuSans-Bold.ttf",
        pil_dir / "fonts" / "DejaVuSans.ttf",
    ]
    for candidate in candidates:
        if candidate.exists():
            return image_font_module.truetype(str(candidate), size=size)
    try:
        return image_font_module.truetype("DejaVuSans-Bold.ttf", size=size)
    except Exception:
        return image_font_module.load_default()


def _region_chunk_constraints(parcel_count: int) -> dict[str, object]:
    return {
        "max_parcels_per_group": _REGION_TARGET_PARCELS_PER_CHUNK,
        "max_ground_span_m": _REGION_MAX_GROUND_SPAN_M,
        "active_parcel_count": parcel_count,
    }


def _chunk_fragment_constraints(parcel_count: int) -> dict[str, object]:
    return {
        "max_parcels_per_group": _STAGE1_MAX_PARCELS_PER_FRAGMENT,
        "max_ground_span_m": _STAGE1_MAX_GROUND_SPAN_M,
        "active_parcel_count": parcel_count,
    }


def _build_region_chunk_map_from_assignments(
    *,
    region_id: str,
    region_name: str,
    parcels_by_id: dict[str, CadastralParcel],
    assignments: list[SpatialPlanningAssignment],
) -> RegionChunkMap:
    grouped_parcels = [[parcels_by_id[parcel_id] for parcel_id in assignment.assigned_parcel_ids] for assignment in assignments]
    ordered_groups = sorted(grouped_parcels, key=_group_sort_key)
    chunks: list[RegionChunk] = []
    for chunk_index, group in enumerate(ordered_groups, start=1):
        bounds = expand_bounds(group_bounds(group), _REGION_PADDING_M)
        chunks.append(
            RegionChunk(
                chunk_id=f"{region_id}-chunk-{chunk_index:03d}",
                chunk_index=chunk_index,
                region_id=region_id,
                region_name=region_name,
                parcel_ids=[parcel.parcel_id for parcel in group],
                parcel_count=len(group),
                bbox_min=Coordinate(longitude=bounds.min_lon, latitude=bounds.min_lat),
                bbox_max=Coordinate(longitude=bounds.max_lon, latitude=bounds.max_lat),
            )
        )
    return RegionChunkMap(
        region_id=region_id,
        region_name=region_name,
        chunk_layout_version=_REGION_CHUNK_LAYOUT_VERSION,
        total_parcel_count=len(parcels_by_id),
        chunk_count=len(chunks),
        chunks=chunks,
    )


def _build_stage1_fragments_from_assignments(
    *,
    scope_id: str,
    parcels_by_id: dict[str, CadastralParcel],
    assignments: list[SpatialPlanningAssignment],
) -> list[MapFragment]:
    grouped_parcels = [[parcels_by_id[parcel_id] for parcel_id in assignment.assigned_parcel_ids] for assignment in assignments]
    ordered_groups = sorted(grouped_parcels, key=_group_sort_key)
    fragments: list[MapFragment] = []
    for fragment_index, group in enumerate(ordered_groups, start=1):
        bounds = expand_bounds(group_bounds(group), _STAGE1_PADDING_M)
        parcel_ids = [parcel.parcel_id for parcel in group]
        fragments.append(
            MapFragment(
                fragment_id=f"{scope_id}-fragment-{fragment_index:03d}",
                region_id=scope_id,
                parcel_ids=parcel_ids,
                analysis_parcel_ids=parcel_ids,
                deferred_parcel_ids=[],
                bbox_min=Coordinate(longitude=bounds.min_lon, latitude=bounds.min_lat),
                bbox_max=Coordinate(longitude=bounds.max_lon, latitude=bounds.max_lat),
                target_width_px=1600,
                target_height_px=1600,
            )
        )
    return fragments


def _group_sort_key(parcels: list[CadastralParcel]) -> tuple[float, float, str]:
    centroid_lon, centroid_lat = group_centroid(parcels)
    anchor_id = min(parcel.parcel_id for parcel in parcels)
    return (-centroid_lat, centroid_lon, anchor_id)


def _group_fits_region_chunk(
    parcels: list[CadastralParcel],
    *,
    padding_m: float,
    max_ground_span_m: float,
) -> bool:
    width_m, height_m = ground_span_m(expand_bounds(group_bounds(parcels), padding_m))
    return width_m <= max_ground_span_m and height_m <= max_ground_span_m


def _merge_small_region_groups(
    groups: list[list[CadastralParcel]],
    *,
    max_parcels_per_group: int,
    max_ground_span_m: float,
    padding_m: float,
) -> list[list[CadastralParcel]]:
    if len(groups) < 2:
        return groups

    minimum_group_size = max(8, max_parcels_per_group // 4)
    merged: list[list[CadastralParcel]] = []
    index = 0
    while index < len(groups):
        current = groups[index]
        if len(current) >= minimum_group_size or index == len(groups) - 1:
            merged.append(current)
            index += 1
            continue

        candidate = [*current, *groups[index + 1]]
        if (
            len(candidate) <= max_parcels_per_group
            and _group_fits_region_chunk(
                candidate,
                padding_m=padding_m,
                max_ground_span_m=max_ground_span_m,
            )
        ):
            groups[index + 1] = candidate
        else:
            merged.append(current)
        index += 1

    return merged


def _build_deterministic_region_groups(
    parcels: list[CadastralParcel],
    *,
    max_parcels_per_group: int,
    max_ground_span_m: float,
    padding_m: float,
) -> list[list[CadastralParcel]]:
    ordered = list(sorted_stage1_parcels(parcels))
    groups: list[list[CadastralParcel]] = []
    current_group: list[CadastralParcel] = []
    for parcel in ordered:
        if not current_group:
            current_group = [parcel]
            continue
        candidate = [*current_group, parcel]
        if len(candidate) <= max_parcels_per_group and _group_fits_region_chunk(
            candidate,
            padding_m=padding_m,
            max_ground_span_m=max_ground_span_m,
        ):
            current_group = candidate
            continue
        groups.append(current_group)
        current_group = [parcel]

    if current_group:
        groups.append(current_group)

    return _merge_small_region_groups(
        groups,
        max_parcels_per_group=max_parcels_per_group,
        max_ground_span_m=max_ground_span_m,
        padding_m=padding_m,
    )


def _build_deterministic_region_chunk_map(
    *,
    region_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
) -> RegionChunkMap:
    return build_region_chunk_map(
        region_id=region_id,
        region_name=region_name,
        parcels=parcels,
        target_parcels_per_chunk=_REGION_TARGET_PARCELS_PER_CHUNK,
        padding_m=_REGION_PADDING_M,
        chunk_layout_version=_REGION_CHUNK_LAYOUT_VERSION,
    )


def _validate_assignments(
    *,
    assignments: list[SpatialPlanningAssignment],
    parcels_by_id: dict[str, CadastralParcel],
    max_parcels_per_group: int,
    max_ground_span_m: float,
) -> list[SpatialPlanningValidationError]:
    errors: list[SpatialPlanningValidationError] = []
    seen: dict[str, str] = {}
    for assignment in assignments:
        if not assignment.assigned_parcel_ids:
            errors.append(
                SpatialPlanningValidationError(
                    code="empty_group",
                    group_id=assignment.group_id,
                    message=f"{assignment.group_id} has no assigned parcels",
                )
            )
            continue
        unknown_ids = [parcel_id for parcel_id in assignment.assigned_parcel_ids if parcel_id not in parcels_by_id]
        for parcel_id in unknown_ids:
            errors.append(
                SpatialPlanningValidationError(
                    code="unknown_parcel_id",
                    parcel_id=parcel_id,
                    group_id=assignment.group_id,
                    message=f"{parcel_id} is not part of the input parcel catalog",
                )
            )
        valid_ids = [parcel_id for parcel_id in assignment.assigned_parcel_ids if parcel_id in parcels_by_id]
        if len(valid_ids) > max_parcels_per_group:
            errors.append(
                SpatialPlanningValidationError(
                    code="group_too_large",
                    group_id=assignment.group_id,
                    message=(
                        f"{assignment.group_id} exceeds max parcels per group: "
                        f"{len(valid_ids)} > {max_parcels_per_group}"
                    ),
                )
            )
        if valid_ids:
            width_m, height_m = ground_span_m(group_bounds([parcels_by_id[parcel_id] for parcel_id in valid_ids]))
            if width_m > max_ground_span_m or height_m > max_ground_span_m:
                errors.append(
                    SpatialPlanningValidationError(
                        code="group_exceeds_ground_span",
                        group_id=assignment.group_id,
                        message=(
                            f"{assignment.group_id} exceeds max ground span: "
                            f"{width_m:.2f}x{height_m:.2f}m > {max_ground_span_m:.2f}m"
                        ),
                    )
                )
        for parcel_id in valid_ids:
            previous_group = seen.get(parcel_id)
            if previous_group is not None:
                errors.append(
                    SpatialPlanningValidationError(
                        code="duplicate_parcel_assignment",
                        parcel_id=parcel_id,
                        group_id=assignment.group_id,
                        message=f"{parcel_id} appears in {previous_group} and {assignment.group_id}",
                    )
                )
                continue
            seen[parcel_id] = assignment.group_id

    unassigned_ids = sorted(set(parcels_by_id) - set(seen))
    for parcel_id in unassigned_ids:
        errors.append(
            SpatialPlanningValidationError(
                code="unassigned_parcel",
                parcel_id=parcel_id,
                message=f"{parcel_id} was not assigned to any planning group",
            )
        )
    return errors


def _fatal_planning_errors(validation_errors: list[SpatialPlanningValidationError]) -> list[SpatialPlanningValidationError]:
    """Return validation errors that should block backend acceptance of AI planning output."""
    return [error for error in validation_errors if error.code != "unassigned_parcel"]


def _planning_failure_message(
    *,
    planning_mode: str,
    validation_errors: list[SpatialPlanningValidationError],
) -> str:
    """Build a compact error message for failed AI planning output."""
    if not validation_errors:
        return f"{planning_mode} returned no usable groups"
    return "; ".join(
        f"{error.code}:{error.group_id or error.parcel_id or 'unknown'}:{error.message}"
        for error in validation_errors
    )


async def plan_region_chunk_map(
    *,
    region_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
    imagery_provider: ImageryProviderPort,
    planning_agent: GeoSpatialPlanningAgentPort,
    job_id: str | None = None,
) -> RegionChunkMap:
    """Build region chunks deterministically in backend without AI planner involvement."""
    _ = imagery_provider
    _ = planning_agent
    if not parcels:
        return RegionChunkMap(
            region_id=region_id,
            region_name=region_name,
            chunk_layout_version=_REGION_CHUNK_LAYOUT_VERSION,
            total_parcel_count=0,
            chunk_count=0,
            chunks=[],
        )

    started_at = time.perf_counter()
    logger.info(
        "REGION_CHUNK_PLANNING_STARTED",
        extra={
            "job_id": job_id,
            "region_name": region_name,
            "parcel_count": len(parcels),
            "planning_mode": "region_chunk_planning",
        },
    )
    chunk_map = _build_deterministic_region_chunk_map(
        region_id=region_id,
        region_name=region_name,
        parcels=parcels,
    )
    logger.info(
        "REGION_CHUNK_PLANNING_DONE",
        extra={
            "job_id": job_id,
            "region_name": region_name,
            "parcel_count": len(parcels),
            "planning_mode": "region_chunk_planning",
            "planning_source": "backend",
            "chunk_count": chunk_map.chunk_count,
            "duration_ms": int((time.perf_counter() - started_at) * 1000),
        },
    )
    return chunk_map


async def plan_chunk_puzzle_fragments(
    *,
    scope_id: str,
    chunk_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
    imagery_provider: ImageryProviderPort,
    planning_agent: GeoSpatialPlanningAgentPort,
    planning_image_bytes: bytes | None = None,
    job_id: str | None = None,
) -> list[MapFragment]:
    if not parcels:
        return []

    started_at = time.perf_counter()
    logger.info("CHUNK_AI_PUZZLE_PLANNING_STARTED", extra={"job_id": job_id, "region_name": region_name, "chunk_id": chunk_id, "parcel_count": len(parcels), "planning_mode": "chunk_puzzle_planning"})
    if planning_image_bytes is None:
        bounds = _planning_bounds(parcels, _STAGE1_PADDING_M)
        frame = await _fetch_planning_frame(imagery_provider=imagery_provider, scope_id=chunk_id, bounds=bounds)
        planning_image = _render_planning_image(frame=frame, parcels=parcels, title=f"Chunk planning: {chunk_id}", bounds=bounds)
    else:
        planning_image = planning_image_bytes
    logger.info("CHUNK_AI_PUZZLE_IMAGE_READY", extra={"job_id": job_id, "region_name": region_name, "chunk_id": chunk_id, "parcel_count": len(parcels), "planning_mode": "chunk_puzzle_planning"})
    parcel_catalog = [_parcel_catalog_entry(parcel) for parcel in parcels]
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    validation_errors: list[SpatialPlanningValidationError] = []

    for attempt in range(1, _MAX_REPLAN_ATTEMPTS + 1):
        try:
            logger.info("CHUNK_AI_PUZZLE_LLM_STARTED", extra={"job_id": job_id, "region_name": region_name, "chunk_id": chunk_id, "parcel_count": len(parcels), "planning_mode": "chunk_puzzle_planning"})
            result = await planning_agent.plan_chunk_puzzle_fragments(
                image_bytes=planning_image,
                image_mime_type="image/png",
                chunk_id=chunk_id,
                region_name=region_name,
                parcel_catalog=parcel_catalog,
                constraints=_chunk_fragment_constraints(len(parcels)),
                validation_errors=validation_errors or None,
            )
            logger.info("CHUNK_AI_PUZZLE_LLM_DONE", extra={"job_id": job_id, "region_name": region_name, "chunk_id": chunk_id, "parcel_count": len(parcels), "planning_mode": "chunk_puzzle_planning", "validation_error_count": len(validation_errors)})
            if not result.fragments:
                validation_errors = [
                    SpatialPlanningValidationError(
                        code="planning_agent_empty_result",
                        message="chunk_puzzle_planning returned no fragment groups",
                    )
                ]
                if attempt < _MAX_REPLAN_ATTEMPTS:
                    continue
                break
            validation_errors = _validate_assignments(
                assignments=result.fragments,
                parcels_by_id=parcels_by_id,
                max_parcels_per_group=_STAGE1_MAX_PARCELS_PER_FRAGMENT,
                max_ground_span_m=_STAGE1_MAX_GROUND_SPAN_M,
            )
            fatal_validation_errors = _fatal_planning_errors(validation_errors)
            if not fatal_validation_errors:
                fragments = _build_stage1_fragments_from_assignments(
                    scope_id=scope_id,
                    parcels_by_id=parcels_by_id,
                    assignments=result.fragments,
                )
                logger.info(
                    "CHUNK_AI_PUZZLE_VALIDATION_DONE",
                    extra={
                        "job_id": job_id,
                        "region_name": region_name,
                        "chunk_id": chunk_id,
                        "parcel_count": len(parcels),
                        "fragment_count": len(fragments),
                        "planning_mode": "chunk_puzzle_planning",
                        "planning_source": "ai",
                        "validation_error_count": len(validation_errors),
                        "unassigned_parcel_count": len([error for error in validation_errors if error.code == "unassigned_parcel"]),
                        "duration_ms": int((time.perf_counter() - started_at) * 1000),
                    },
                )
                return fragments
            if attempt < _MAX_REPLAN_ATTEMPTS:
                validation_errors = fatal_validation_errors
                continue
        except Exception as exc:
            logger.warning(
                "CHUNK_AI_PUZZLE_FAILED",
                extra={
                    "job_id": job_id,
                    "region_name": region_name,
                    "chunk_id": chunk_id,
                    "parcel_count": len(parcels),
                    "planning_mode": "chunk_puzzle_planning",
                    "validation_error_count": len(validation_errors),
                    "error": str(exc),
                },
            )
            validation_errors = [SpatialPlanningValidationError(code="planning_agent_error", message=str(exc))]
            break

    raise Stage1PuzzlePlannerError(
        _planning_failure_message(
            planning_mode="chunk_puzzle_planning",
            validation_errors=validation_errors,
        )
    )
