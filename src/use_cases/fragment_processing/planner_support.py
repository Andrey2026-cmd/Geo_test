"""Support helpers for parcel-first fragment planning."""
from __future__ import annotations

from dataclasses import dataclass
import math

from src.domain.geo import CadastralParcel, Coordinate, MapFragment


@dataclass(frozen=True)
class Bounds:
    min_lon: float
    min_lat: float
    max_lon: float
    max_lat: float


def meters_per_lon_degree(latitude: float) -> float:
    """Return approximate meters per longitude degree at the given latitude."""
    return 111_320.0 * max(math.cos(math.radians(latitude)), 0.01)


def meters_per_lat_degree() -> float:
    """Return approximate meters per latitude degree."""
    return 110_574.0


def lon_delta_for_meters(latitude: float, meters: float) -> float:
    """Convert meters into longitude delta at the given latitude."""
    return float(meters) / meters_per_lon_degree(latitude)


def lat_delta_for_meters(meters: float) -> float:
    """Convert meters into latitude delta."""
    return float(meters) / meters_per_lat_degree()


def parcel_bounds(parcel: CadastralParcel) -> Bounds:
    """Return the outer bounds for one parcel geometry."""
    longitudes = [point.longitude for ring in parcel.geometry.rings for point in ring]
    latitudes = [point.latitude for ring in parcel.geometry.rings for point in ring]
    return Bounds(
        min_lon=min(longitudes),
        min_lat=min(latitudes),
        max_lon=max(longitudes),
        max_lat=max(latitudes),
    )


def merge_bounds(bounds: list[Bounds]) -> Bounds:
    """Merge multiple bounds into one outer bounds object."""
    return Bounds(
        min_lon=min(item.min_lon for item in bounds),
        min_lat=min(item.min_lat for item in bounds),
        max_lon=max(item.max_lon for item in bounds),
        max_lat=max(item.max_lat for item in bounds),
    )


def ground_span_m(bounds: Bounds) -> tuple[float, float]:
    """Return approximate width/height in meters for the given bounds."""
    center_lat = (bounds.min_lat + bounds.max_lat) / 2
    width_m = (bounds.max_lon - bounds.min_lon) * meters_per_lon_degree(center_lat)
    height_m = (bounds.max_lat - bounds.min_lat) * meters_per_lat_degree()
    return width_m, height_m


def expand_bounds(bounds: Bounds, padding_m: float) -> Bounds:
    """Expand bounds by a fixed meter padding on each side."""
    center_lat = (bounds.min_lat + bounds.max_lat) / 2
    lon_padding = lon_delta_for_meters(center_lat, padding_m)
    lat_padding = lat_delta_for_meters(padding_m)
    return Bounds(
        min_lon=bounds.min_lon - lon_padding,
        min_lat=bounds.min_lat - lat_padding,
        max_lon=bounds.max_lon + lon_padding,
        max_lat=bounds.max_lat + lat_padding,
    )


def inner_safe_bounds(bounds: Bounds, edge_margin_ratio: float) -> Bounds:
    """Return the inner safe analysis area after edge margins are applied."""
    width = bounds.max_lon - bounds.min_lon
    height = bounds.max_lat - bounds.min_lat
    lon_margin = width * edge_margin_ratio
    lat_margin = height * edge_margin_ratio
    return Bounds(
        min_lon=bounds.min_lon + lon_margin,
        min_lat=bounds.min_lat + lat_margin,
        max_lon=bounds.max_lon - lon_margin,
        max_lat=bounds.max_lat - lat_margin,
    )


def is_bounds_inside(inner: Bounds, outer: Bounds) -> bool:
    """Return True when one bounds object fully fits inside the other."""
    return (
        inner.min_lon >= outer.min_lon
        and inner.max_lon <= outer.max_lon
        and inner.min_lat >= outer.min_lat
        and inner.max_lat <= outer.max_lat
    )


def sorted_parcels(parcels: list[CadastralParcel]) -> list[CadastralParcel]:
    """Return parcels in deterministic centroid order."""
    return sorted(
        parcels,
        key=lambda item: (item.geometry.centroid.latitude, item.geometry.centroid.longitude, item.parcel_id),
    )


def sorted_stage1_parcels(parcels: list[CadastralParcel]) -> list[CadastralParcel]:
    """Return parcels in north-to-south, then west-to-east order for Stage 1 grouping."""
    return sorted(
        parcels,
        key=lambda item: (-item.geometry.centroid.latitude, item.geometry.centroid.longitude, item.parcel_id),
    )


def compute_window_end(
    parcels: list[CadastralParcel],
    *,
    start: int,
    max_parcels_per_fragment: int,
    max_ground_span_m: float,
    padding_m: float = 0.0,
) -> int:
    """Return the parcel-window end index for legacy compact fragment batching."""
    selected: list[CadastralParcel] = []
    for index in range(start, min(len(parcels), start + max_parcels_per_fragment)):
        candidate = [*selected, parcels[index]]
        candidate_bounds = expand_bounds(merge_bounds([parcel_bounds(parcel) for parcel in candidate]), padding_m)
        width_m, height_m = ground_span_m(candidate_bounds)
        if selected and (width_m > max_ground_span_m or height_m > max_ground_span_m):
            break
        selected = candidate
    return start + len(selected or [parcels[start]])


def parcel_centroid(parcel: CadastralParcel) -> tuple[float, float]:
    """Return the parcel centroid as a longitude/latitude tuple."""
    return parcel.geometry.centroid.longitude, parcel.geometry.centroid.latitude


def group_centroid(parcels: list[CadastralParcel]) -> tuple[float, float]:
    """Return the mean centroid for a parcel group."""
    if not parcels:
        raise ValueError("parcel group must not be empty")
    longitudes = [parcel.geometry.centroid.longitude for parcel in parcels]
    latitudes = [parcel.geometry.centroid.latitude for parcel in parcels]
    return sum(longitudes) / len(longitudes), sum(latitudes) / len(latitudes)


def group_bounds(parcels: list[CadastralParcel]) -> Bounds:
    """Return the bounds that enclose every parcel in a group."""
    return merge_bounds([parcel_bounds(parcel) for parcel in parcels])


def group_span_m(parcels: list[CadastralParcel], *, padding_m: float) -> tuple[float, float]:
    """Return the padded ground span for a parcel group."""
    bounds = expand_bounds(group_bounds(parcels), padding_m)
    return ground_span_m(bounds)


def can_add_to_stage1_group(
    group: list[CadastralParcel],
    parcel: CadastralParcel,
    *,
    padding_m: float,
    max_ground_span_m: float,
) -> bool:
    """Return True when a parcel can be added without breaking the span limit."""
    candidate_group = [*group, parcel]
    width_m, height_m = group_span_m(candidate_group, padding_m=padding_m)
    return width_m <= max_ground_span_m and height_m <= max_ground_span_m


def stage1_group_sort_key(parcels: list[CadastralParcel]) -> tuple[float, float, str]:
    """Order Stage 1 groups from north-west to south-east."""
    centroid_lon, centroid_lat = group_centroid(parcels)
    anchor_id = min(parcel.parcel_id for parcel in parcels)
    return (-centroid_lat, centroid_lon, anchor_id)


def build_stage1_fragment(
    *,
    region_id: str,
    fragment_index: int,
    parcels: list[CadastralParcel],
    padding_m: float,
    width_px: int,
    height_px: int,
) -> MapFragment:
    """Build one non-overlapping Stage 1 fragment for a parcel group."""
    parcel_bounds_by_id = {parcel.parcel_id: parcel_bounds(parcel) for parcel in parcels}
    outer_bounds = expand_bounds(merge_bounds(list(parcel_bounds_by_id.values())), padding_m)
    parcel_ids = [parcel.parcel_id for parcel in parcels]
    return MapFragment(
        fragment_id=f"{region_id}-fragment-{fragment_index:03d}",
        region_id=region_id,
        parcel_ids=parcel_ids,
        analysis_parcel_ids=parcel_ids,
        deferred_parcel_ids=[],
        bbox_min=Coordinate(longitude=outer_bounds.min_lon, latitude=outer_bounds.min_lat),
        bbox_max=Coordinate(longitude=outer_bounds.max_lon, latitude=outer_bounds.max_lat),
        target_width_px=width_px,
        target_height_px=height_px,
    )


def build_fragment(
    *,
    region_id: str,
    fragment_index: int,
    parcels: list[CadastralParcel],
    padding_m: float,
    edge_margin_ratio: float,
    width_px: int,
    height_px: int,
) -> MapFragment:
    """Build one fragment and determine its analysis-safe parcel subset."""
    parcel_bounds_by_id = {parcel.parcel_id: parcel_bounds(parcel) for parcel in parcels}
    outer_bounds = expand_bounds(merge_bounds(list(parcel_bounds_by_id.values())), padding_m)
    safe_bounds = inner_safe_bounds(outer_bounds, edge_margin_ratio)
    analysis_ids = [
        parcel.parcel_id
        for parcel in parcels
        if is_bounds_inside(parcel_bounds_by_id[parcel.parcel_id], safe_bounds)
    ]
    if not analysis_ids:
        analysis_ids = [parcels[len(parcels) // 2].parcel_id]
    deferred_ids = [parcel.parcel_id for parcel in parcels if parcel.parcel_id not in analysis_ids]
    return MapFragment(
        fragment_id=f"{region_id}-fragment-{fragment_index:03d}",
        region_id=region_id,
        parcel_ids=[parcel.parcel_id for parcel in parcels],
        analysis_parcel_ids=analysis_ids,
        deferred_parcel_ids=deferred_ids,
        bbox_min=Coordinate(longitude=outer_bounds.min_lon, latitude=outer_bounds.min_lat),
        bbox_max=Coordinate(longitude=outer_bounds.max_lon, latitude=outer_bounds.max_lat),
        target_width_px=width_px,
        target_height_px=height_px,
    )
