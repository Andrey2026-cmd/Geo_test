"""Deterministic Stage 1 parcel-batch planning for selected chunk execution."""
from __future__ import annotations

import re

from src.domain.geo import CadastralParcel, MapFragment
from src.use_cases.fragment_processing.planner_support import build_stage1_fragment

_STAGE1_PARCELS_PER_BATCH = 20
_STAGE1_PADDING_M = 24.0
_STAGE1_TARGET_WIDTH_PX = 1600
_STAGE1_TARGET_HEIGHT_PX = 1600


def sort_stage1_batch_parcels(parcels: list[CadastralParcel]) -> list[CadastralParcel]:
    """Return parcels in a stable backend-owned order for Stage 1 batching."""
    return sorted(parcels, key=_stage1_sort_key)


def build_stage1_fragments(
    *,
    scope_id: str,
    parcels: list[CadastralParcel],
    job_id: str | None = None,
    chunk_id: str | None = None,
) -> list[MapFragment]:
    """Build fixed-size Stage 1 parcel batches from a stable lot-plan order."""
    del job_id, chunk_id
    ordered = sort_stage1_batch_parcels(parcels)
    fragments: list[MapFragment] = []
    for batch_start in range(0, len(ordered), _STAGE1_PARCELS_PER_BATCH):
        batch_index = (batch_start // _STAGE1_PARCELS_PER_BATCH) + 1
        batch_parcels = ordered[batch_start : batch_start + _STAGE1_PARCELS_PER_BATCH]
        if not batch_parcels:
            continue
        fragments.append(
            build_stage1_fragment(
                region_id=scope_id,
                fragment_index=batch_index,
                parcels=batch_parcels,
                padding_m=_STAGE1_PADDING_M,
                width_px=_STAGE1_TARGET_WIDTH_PX,
                height_px=_STAGE1_TARGET_HEIGHT_PX,
            )
        )
    return fragments


def _stage1_sort_key(parcel: CadastralParcel) -> tuple[object, ...]:
    """Return a stable sort key based on lot/plan first, then address, then parcel id."""
    lot_plan = _normalized_token(parcel.lot_plan)
    address = _normalized_token(parcel.address_text)
    parcel_id = _normalized_token(parcel.parcel_id)
    return (
        "0" if lot_plan else "1",
        _natural_sort_token(lot_plan or address or parcel_id),
        _natural_sort_token(address or lot_plan or parcel_id),
        parcel_id,
    )


def _normalized_token(value: str | None) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _natural_sort_token(value: str) -> tuple[tuple[int, int | str], ...]:
    parts = re.split(r"(\d+)", value)
    normalized_parts: list[tuple[int, int | str]] = []
    for part in parts:
        if not part:
            continue
        normalized_parts.append((0, int(part)) if part.isdigit() else (1, part))
    return tuple(normalized_parts)
