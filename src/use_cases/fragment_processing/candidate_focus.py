"""Candidate-focused fragment builders for Stage 2 detailed review."""
from __future__ import annotations

from src.domain.geo import CadastralParcel, MapFragment
from src.use_cases.fragment_processing.planner_support import build_fragment, sorted_parcels


def build_candidate_review_fragment(
    *,
    region_id: str,
    target_parcel_id: str,
    parcels: list[CadastralParcel],
    context_parcel_limit: int = 6,
    padding_m: float = 18.0,
    edge_margin_ratio: float = 0.05,
    width_px: int = 1600,
    height_px: int = 1600,
) -> MapFragment:
    """Build a focused Stage 2 fragment around one target parcel and its nearest context parcels."""
    parcels_by_id = {parcel.parcel_id: parcel for parcel in parcels}
    target = parcels_by_id.get(target_parcel_id)
    if target is None:
        raise ValueError(f"target parcel not found: {target_parcel_id}")

    target_lon = target.geometry.centroid.longitude
    target_lat = target.geometry.centroid.latitude
    ordered_context = sorted(
        parcels,
        key=lambda parcel: (
            (parcel.geometry.centroid.longitude - target_lon) ** 2
            + (parcel.geometry.centroid.latitude - target_lat) ** 2,
            parcel.parcel_id,
        ),
    )
    selected = ordered_context[: max(1, context_parcel_limit)]
    fragment = build_fragment(
        region_id=region_id,
        fragment_index=1,
        parcels=sorted_parcels(selected),
        padding_m=padding_m,
        edge_margin_ratio=edge_margin_ratio,
        width_px=width_px,
        height_px=height_px,
    )
    ordered_ids = [parcel.parcel_id for parcel in selected]
    return MapFragment(
        fragment_id=f"{region_id}-candidate-{target_parcel_id}",
        region_id=region_id,
        parcel_ids=ordered_ids,
        analysis_parcel_ids=[target_parcel_id],
        deferred_parcel_ids=[parcel_id for parcel_id in ordered_ids if parcel_id != target_parcel_id],
        bbox_min=fragment.bbox_min,
        bbox_max=fragment.bbox_max,
        target_width_px=fragment.target_width_px,
        target_height_px=fragment.target_height_px,
    )
