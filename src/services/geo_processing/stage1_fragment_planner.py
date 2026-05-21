"""Shared stage-1 fragment planning for selected chunk preview and processing."""
from __future__ import annotations

from src.domain.geo import CadastralParcel, MapFragment
from src.use_cases.fragment_processing import build_map_fragments

_STAGE1_MAX_PARCELS_PER_FRAGMENT = 24
_STAGE1_MAX_GROUND_SPAN_M = 360.0
_STAGE1_PADDING_M = 24.0
_STAGE1_EDGE_MARGIN_RATIO = 0.08


def build_stage1_fragments(
    *,
    scope_id: str,
    parcels: list[CadastralParcel],
    job_id: str | None = None,
    chunk_id: str | None = None,
) -> list[MapFragment]:
    """Build the exact stage-1 fragment list used for both preview and processing."""
    return build_map_fragments(
        region_id=scope_id,
        parcels=parcels,
        max_parcels_per_fragment=_STAGE1_MAX_PARCELS_PER_FRAGMENT,
        max_ground_span_m=_STAGE1_MAX_GROUND_SPAN_M,
        padding_m=_STAGE1_PADDING_M,
        edge_margin_ratio=_STAGE1_EDGE_MARGIN_RATIO,
        job_id=job_id,
        chunk_id=chunk_id,
    )
