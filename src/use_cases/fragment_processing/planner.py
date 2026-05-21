"""Stage 1 puzzle fragment planner for parcel-aware inspection imagery."""
from __future__ import annotations

import logging

from src.domain.geo import CadastralParcel, MapFragment
from src.use_cases.fragment_processing.planner_support import (
    Bounds,
    build_stage1_fragment,
    can_add_to_stage1_group,
    group_span_m,
    stage1_group_sort_key,
    sorted_stage1_parcels,
)

logger = logging.getLogger(__name__)

_DEFAULT_MAX_PARCELS_PER_FRAGMENT = 24
_DEFAULT_MAX_GROUND_SPAN_M = 360.0
_DEFAULT_PADDING_M = 24.0
_DEFAULT_MIN_PARCELS_PER_FRAGMENT = 3


class Stage1PuzzlePlannerError(ValueError):
    """Deterministic planner failure for Stage 1 chunk puzzle fragmentation."""


def build_map_fragments(
    *,
    region_id: str,
    parcels: list[CadastralParcel],
    max_parcels_per_fragment: int = _DEFAULT_MAX_PARCELS_PER_FRAGMENT,
    max_ground_span_m: float = _DEFAULT_MAX_GROUND_SPAN_M,
    padding_m: float = _DEFAULT_PADDING_M,
    edge_margin_ratio: float = 0.08,
    width_px: int = 1600,
    height_px: int = 1600,
    job_id: str | None = None,
    chunk_id: str | None = None,
) -> list[MapFragment]:
    """Build deterministic non-overlapping Stage 1 puzzle fragments."""
    if max_parcels_per_fragment <= 0:
        raise ValueError("max_parcels_per_fragment must be greater than zero")
    if max_ground_span_m <= 0:
        raise ValueError("max_ground_span_m must be greater than zero")
    if padding_m < 0:
        raise ValueError("padding_m must be greater than or equal to zero")
    _ = edge_margin_ratio

    active_parcels = sorted_stage1_parcels(parcels)
    logger.info(
        "STAGE1_PUZZLE_PLANNER_STARTED",
        extra={
            "job_id": job_id,
            "chunk_id": chunk_id,
            "region_id": region_id,
            "parcel_count": len(parcels),
            "active_parcel_count": len(active_parcels),
            "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
            "max_parcels_per_fragment": max_parcels_per_fragment,
            "max_ground_span_m": max_ground_span_m,
        },
    )

    if not active_parcels:
        logger.info(
            "STAGE1_PUZZLE_PARCELS_LOADED",
            extra={
                "job_id": job_id,
                "chunk_id": chunk_id,
                "region_id": region_id,
                "parcel_count": 0,
                "active_parcel_count": 0,
                "fragment_count": 0,
                "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
                "max_parcels_per_fragment": max_parcels_per_fragment,
                "max_ground_span_m": max_ground_span_m,
            },
        )
        logger.info(
            "STAGE1_PUZZLE_ASSIGNMENT_DONE",
            extra={
                "job_id": job_id,
                "chunk_id": chunk_id,
                "region_id": region_id,
                "parcel_count": 0,
                "active_parcel_count": 0,
                "fragment_count": 0,
                "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
                "max_parcels_per_fragment": max_parcels_per_fragment,
                "max_ground_span_m": max_ground_span_m,
            },
        )
        logger.info(
            "STAGE1_PUZZLE_FRAGMENTS_CREATED",
            extra={
                "job_id": job_id,
                "chunk_id": chunk_id,
                "region_id": region_id,
                "parcel_count": 0,
                "active_parcel_count": 0,
                "fragment_count": 0,
                "avg_parcels_per_fragment": 0.0,
                "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
                "max_parcels_per_fragment": max_parcels_per_fragment,
                "max_ground_span_m": max_ground_span_m,
                "duplicate_assigned_parcel_count": 0,
                "unassigned_parcel_count": 0,
            },
        )
        return []

    logger.info(
        "STAGE1_PUZZLE_PARCELS_LOADED",
        extra={
            "job_id": job_id,
            "chunk_id": chunk_id,
            "region_id": region_id,
            "parcel_count": len(parcels),
            "active_parcel_count": len(active_parcels),
            "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
            "max_parcels_per_fragment": max_parcels_per_fragment,
            "max_ground_span_m": max_ground_span_m,
        },
    )

    groups = _plan_stage1_groups(
        active_parcels,
        max_parcels_per_fragment=max_parcels_per_fragment,
        max_ground_span_m=max_ground_span_m,
        padding_m=padding_m,
    )

    logger.info(
        "STAGE1_PUZZLE_ASSIGNMENT_DONE",
        extra={
            "job_id": job_id,
            "chunk_id": chunk_id,
            "region_id": region_id,
            "parcel_count": len(parcels),
            "active_parcel_count": len(active_parcels),
            "fragment_count": len(groups),
            "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
            "max_parcels_per_fragment": max_parcels_per_fragment,
            "max_ground_span_m": max_ground_span_m,
        },
    )

    fragments = [
        build_stage1_fragment(
            region_id=region_id,
            fragment_index=index,
            parcels=group,
            padding_m=padding_m,
            width_px=width_px,
            height_px=height_px,
        )
        for index, group in enumerate(sorted(groups, key=stage1_group_sort_key), start=1)
    ]

    _validate_stage1_puzzle_fragments(
        job_id=job_id,
        chunk_id=chunk_id,
        region_id=region_id,
        active_parcels=active_parcels,
        fragments=fragments,
        max_parcels_per_fragment=max_parcels_per_fragment,
        max_ground_span_m=max_ground_span_m,
        padding_m=padding_m,
    )

    avg_parcels_per_fragment = len(active_parcels) / len(fragments) if fragments else 0.0
    logger.info(
        "STAGE1_PUZZLE_FRAGMENTS_CREATED",
        extra={
            "job_id": job_id,
            "chunk_id": chunk_id,
            "region_id": region_id,
            "parcel_count": len(parcels),
            "active_parcel_count": len(active_parcels),
            "fragment_count": len(fragments),
            "avg_parcels_per_fragment": round(avg_parcels_per_fragment, 2),
            "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
            "max_parcels_per_fragment": max_parcels_per_fragment,
            "max_ground_span_m": max_ground_span_m,
            "duplicate_assigned_parcel_count": 0,
            "unassigned_parcel_count": 0,
        },
    )
    return fragments


def _plan_stage1_groups(
    parcels: list[CadastralParcel],
    *,
    max_parcels_per_fragment: int,
    max_ground_span_m: float,
    padding_m: float,
) -> list[list[CadastralParcel]]:
    """Group parcels into deterministic puzzle fragments."""
    ordered = list(sorted_stage1_parcels(parcels))
    groups: list[list[CadastralParcel]] = []
    current_group: list[CadastralParcel] = []
    for parcel in ordered:
        if not current_group:
            current_group = [parcel]
            continue
        if len(current_group) >= max_parcels_per_fragment:
            groups.append(current_group)
            current_group = [parcel]
            continue
        if can_add_to_stage1_group(
            current_group,
            parcel,
            padding_m=padding_m,
            max_ground_span_m=max_ground_span_m,
        ):
            current_group.append(parcel)
            continue
        groups.append(current_group)
        current_group = [parcel]

    if current_group:
        groups.append(current_group)

    return _merge_small_stage1_groups(
        groups,
        max_parcels_per_fragment=max_parcels_per_fragment,
        max_ground_span_m=max_ground_span_m,
        padding_m=padding_m,
    )


def _merge_small_stage1_groups(
    groups: list[list[CadastralParcel]],
    *,
    max_parcels_per_fragment: int,
    max_ground_span_m: float,
    padding_m: float,
) -> list[list[CadastralParcel]]:
    """Merge undersized neighboring groups when the merged group still fits the span limit."""
    if len(groups) < 2:
        return groups

    minimum_group_size = _min_parcels_per_fragment(max_parcels_per_fragment)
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
            len(candidate) <= max_parcels_per_fragment
            and _group_fits(candidate, padding_m=padding_m, max_ground_span_m=max_ground_span_m)
        ):
            groups[index + 1] = candidate
            index += 1
            continue

        merged.append(current)
        index += 1

    return merged


def _validate_stage1_puzzle_fragments(
    *,
    job_id: str | None,
    chunk_id: str | None,
    region_id: str,
    active_parcels: list[CadastralParcel],
    fragments: list[MapFragment],
    max_parcels_per_fragment: int,
    max_ground_span_m: float,
    padding_m: float,
) -> None:
    """Validate that puzzle fragments cover every active parcel exactly once."""
    active_ids = [parcel.parcel_id for parcel in active_parcels]
    assigned_ids = [parcel_id for fragment in fragments for parcel_id in fragment.analysis_parcel_ids]
    duplicates = len(assigned_ids) - len(set(assigned_ids))
    unassigned_ids = sorted(set(active_ids) - set(assigned_ids))

    errors: list[str] = []
    if not fragments:
        errors.append("no Stage 1 fragments were created")
    if any(not fragment.parcel_ids for fragment in fragments):
        errors.append("one or more Stage 1 fragments are empty")
    if any(fragment.analysis_parcel_ids != fragment.parcel_ids for fragment in fragments):
        errors.append("analysis_parcel_ids must match parcel_ids for Stage 1 puzzle fragments")
    if any(fragment.deferred_parcel_ids for fragment in fragments):
        errors.append("Stage 1 puzzle fragments must not contain deferred parcel ids")
    if duplicates:
        errors.append(f"{duplicates} parcel ids were assigned to more than one fragment")
    if unassigned_ids:
        errors.append(f"{len(unassigned_ids)} active parcel ids were not assigned to any fragment")

    for fragment in fragments:
        width_m, height_m = _fragment_span_m(fragment, padding_m=0.0)
        if len(fragment.parcel_ids) > max_parcels_per_fragment:
            errors.append(
                f"fragment {fragment.fragment_id} exceeds max parcels per fragment: "
                f"{len(fragment.parcel_ids)} > {max_parcels_per_fragment}"
            )
        if len(fragment.parcel_ids) > 1 and (width_m > max_ground_span_m or height_m > max_ground_span_m):
            errors.append(
                f"fragment {fragment.fragment_id} exceeds max ground span: "
                f"{width_m:.2f}x{height_m:.2f}m > {max_ground_span_m:.2f}m"
            )

    if errors:
        logger.error(
            "STAGE1_PUZZLE_VALIDATION_FAILED",
            extra={
                "job_id": job_id,
                "chunk_id": chunk_id,
                "region_id": region_id,
                "parcel_count": len(active_parcels),
                "active_parcel_count": len(active_parcels),
                "fragment_count": len(fragments),
                "min_parcels_per_fragment": _min_parcels_per_fragment(max_parcels_per_fragment),
                "max_parcels_per_fragment": max_parcels_per_fragment,
                "max_ground_span_m": max_ground_span_m,
                "duplicate_assigned_parcel_count": duplicates,
                "unassigned_parcel_count": len(unassigned_ids),
                "errors": errors,
            },
        )
        raise Stage1PuzzlePlannerError("; ".join(errors))


def _fragment_span_m(fragment: MapFragment, *, padding_m: float) -> tuple[float, float]:
    """Return the fragment span in meters, including any configured padding."""
    from src.use_cases.fragment_processing.planner_support import expand_bounds, ground_span_m

    bounds = expand_bounds(
        Bounds(
            min_lon=fragment.bbox_min.longitude,
            min_lat=fragment.bbox_min.latitude,
            max_lon=fragment.bbox_max.longitude,
            max_lat=fragment.bbox_max.latitude,
        ),
        padding_m,
    )
    return ground_span_m(bounds)


def _group_fits(
    parcels: list[CadastralParcel],
    *,
    padding_m: float,
    max_ground_span_m: float,
) -> bool:
    """Return True when the parcel group fits within the configured ground span."""
    width_m, height_m = group_span_m(parcels, padding_m=padding_m)
    return width_m <= max_ground_span_m and height_m <= max_ground_span_m


def _min_parcels_per_fragment(max_parcels_per_fragment: int) -> int:
    """Return the minimum desirable parcel count for a Stage 1 group."""
    return min(3, max(1, max_parcels_per_fragment))
