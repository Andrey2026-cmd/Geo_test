"""Deterministic balanced region chunk planning for manual chunk-driven processing."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from math import ceil, sqrt

from src.domain.geo import CadastralParcel, Coordinate, RegionChunk, RegionChunkMap
from src.use_cases.fragment_processing.planner_support import (
    Bounds,
    expand_bounds,
    ground_span_m,
    merge_bounds,
    meters_per_lat_degree,
    meters_per_lon_degree,
    parcel_bounds,
)

logger = logging.getLogger(__name__)

_DEFAULT_CHUNK_LAYOUT_VERSION = "chunk_layout_v1"
_DEFAULT_TARGET_CHUNK_WIDTH_M = 1_400.0
_DEFAULT_TARGET_CHUNK_HEIGHT_M = 1_400.0
_DEFAULT_CHUNK_OVERLAP_M = 24.0
_DEFAULT_MAX_CHUNK_ASPECT_RATIO = 2.0
_MAX_REFINEMENT_MULTIPLIER = 1.35


@dataclass(frozen=True)
class _GridConfig:
    cols: int
    rows: int
    width_m: float
    height_m: float


@dataclass(frozen=True)
class _ChunkCell:
    bounds: Bounds
    parcels: tuple[CadastralParcel, ...]


def build_region_chunk_map(
    *,
    region_id: str,
    region_name: str,
    parcels: list[CadastralParcel],
    target_parcels_per_chunk: int = 300,
    target_chunk_width_m: float = _DEFAULT_TARGET_CHUNK_WIDTH_M,
    target_chunk_height_m: float = _DEFAULT_TARGET_CHUNK_HEIGHT_M,
    chunk_overlap_m: float = _DEFAULT_CHUNK_OVERLAP_M,
    max_chunk_aspect_ratio: float = _DEFAULT_MAX_CHUNK_ASPECT_RATIO,
    padding_m: float | None = None,
    chunk_layout_version: str = _DEFAULT_CHUNK_LAYOUT_VERSION,
) -> RegionChunkMap:
    """Build balanced rectangular region chunks from parcel centroids."""
    if target_parcels_per_chunk <= 0:
        raise ValueError("target_parcels_per_chunk must be greater than zero")
    if target_chunk_width_m <= 0 or target_chunk_height_m <= 0:
        raise ValueError("target chunk dimensions must be greater than zero")
    if chunk_overlap_m < 0:
        raise ValueError("chunk_overlap_m must be greater than or equal to zero")
    if max_chunk_aspect_ratio < 1.0:
        raise ValueError("max_chunk_aspect_ratio must be greater than or equal to 1.0")

    overlap_m = float(chunk_overlap_m if padding_m is None else padding_m)
    ordered = sorted(
        parcels,
        key=lambda item: (
            -item.geometry.centroid.latitude,
            item.geometry.centroid.longitude,
            item.parcel_id,
        ),
    )
    if not ordered:
        return RegionChunkMap(
            region_id=region_id,
            region_name=region_name,
            chunk_layout_version=chunk_layout_version,
            total_parcel_count=0,
            chunk_count=0,
            chunks=[],
        )

    region_bounds = _merge_parcel_bounds(ordered)
    region_width_m, region_height_m = ground_span_m(region_bounds)
    desired_chunk_count = max(
        1,
        ceil(len(ordered) / target_parcels_per_chunk),
        ceil(region_width_m / target_chunk_width_m) * ceil(region_height_m / target_chunk_height_m),
    )
    grid = _select_grid_config(
        region_bounds=region_bounds,
        desired_chunk_count=desired_chunk_count,
        target_chunk_width_m=target_chunk_width_m,
        target_chunk_height_m=target_chunk_height_m,
        max_chunk_aspect_ratio=max_chunk_aspect_ratio,
    )
    root_cells = _build_root_cells(ordered, region_bounds=region_bounds, grid=grid)
    non_empty_root_cells = [cell for cell in root_cells if cell.parcels]
    refined_cells: list[_ChunkCell] = []
    for cell in non_empty_root_cells:
        refined_cells.extend(
            _refine_cell(
                cell,
                target_parcels_per_chunk=target_parcels_per_chunk,
                target_chunk_width_m=target_chunk_width_m,
                target_chunk_height_m=target_chunk_height_m,
                max_chunk_aspect_ratio=max_chunk_aspect_ratio,
            )
        )
    refined_cells = sorted(refined_cells, key=_cell_sort_key)

    chunks: list[RegionChunk] = []
    for chunk_index, cell in enumerate(refined_cells, start=1):
        expanded = expand_bounds(cell.bounds, overlap_m)
        chunks.append(
            RegionChunk(
                chunk_id=f"{region_id}-chunk-{chunk_index:03d}",
                chunk_index=chunk_index,
                region_id=region_id,
                region_name=region_name,
                parcel_ids=[parcel.parcel_id for parcel in cell.parcels],
                parcel_count=len(cell.parcels),
                bbox_min=Coordinate(longitude=expanded.min_lon, latitude=expanded.min_lat),
                bbox_max=Coordinate(longitude=expanded.max_lon, latitude=expanded.max_lat),
            )
        )

    _log_chunking_metrics(
        region_name=region_name,
        chunks=chunks,
        total_parcels=len(ordered),
        empty_chunks_skipped=len(root_cells) - len(non_empty_root_cells),
    )
    return RegionChunkMap(
        region_id=region_id,
        region_name=region_name,
        chunk_layout_version=chunk_layout_version,
        total_parcel_count=len(ordered),
        chunk_count=len(chunks),
        chunks=chunks,
    )


def _merge_parcel_bounds(parcels: list[CadastralParcel]) -> Bounds:
    return merge_bounds([parcel_bounds(parcel) for parcel in parcels])


def _select_grid_config(
    *,
    region_bounds: Bounds,
    desired_chunk_count: int,
    target_chunk_width_m: float,
    target_chunk_height_m: float,
    max_chunk_aspect_ratio: float,
) -> _GridConfig:
    width_m, height_m = ground_span_m(region_bounds)
    region_ratio = max(width_m / max(height_m, 1.0), height_m / max(width_m, 1.0))
    max_candidate_cols = max(1, min(desired_chunk_count * 2, ceil(sqrt(desired_chunk_count) * max(region_ratio, 1.0) * 3)))
    best: _GridConfig | None = None
    best_score: float | None = None
    for cols in range(1, max_candidate_cols + 1):
        rows = max(1, ceil(desired_chunk_count / cols))
        cell_width_m = width_m / cols
        cell_height_m = height_m / rows
        cell_aspect = max(cell_width_m / max(cell_height_m, 1.0), cell_height_m / max(cell_width_m, 1.0))
        aspect_penalty = max(0.0, cell_aspect - max_chunk_aspect_ratio) * 100.0
        shape_penalty = abs((cell_width_m / target_chunk_width_m) - 1.0) + abs((cell_height_m / target_chunk_height_m) - 1.0)
        count_penalty = abs((cols * rows) - desired_chunk_count) * 0.2
        score = aspect_penalty + shape_penalty + count_penalty
        candidate = _GridConfig(cols=cols, rows=rows, width_m=cell_width_m, height_m=cell_height_m)
        if best_score is None or score < best_score:
            best = candidate
            best_score = score
    if best is None:
        raise ValueError("failed to build region chunk grid configuration")
    return best


def _build_root_cells(
    parcels: list[CadastralParcel],
    *,
    region_bounds: Bounds,
    grid: _GridConfig,
) -> list[_ChunkCell]:
    lon_span = max(region_bounds.max_lon - region_bounds.min_lon, 1e-9)
    lat_span = max(region_bounds.max_lat - region_bounds.min_lat, 1e-9)
    buckets: dict[tuple[int, int], list[CadastralParcel]] = {
        (row, col): []
        for row in range(grid.rows)
        for col in range(grid.cols)
    }
    for parcel in parcels:
        centroid = parcel.geometry.centroid
        col = min(grid.cols - 1, max(0, int(((centroid.longitude - region_bounds.min_lon) / lon_span) * grid.cols)))
        row_from_bottom = min(grid.rows - 1, max(0, int(((centroid.latitude - region_bounds.min_lat) / lat_span) * grid.rows)))
        row = (grid.rows - 1) - row_from_bottom
        buckets[(row, col)].append(parcel)

    cell_bounds: list[_ChunkCell] = []
    lon_step = lon_span / grid.cols
    lat_step = lat_span / grid.rows
    for row in range(grid.rows):
        for col in range(grid.cols):
            min_lon = region_bounds.min_lon + (col * lon_step)
            max_lon = region_bounds.min_lon + ((col + 1) * lon_step)
            max_lat = region_bounds.max_lat - (row * lat_step)
            min_lat = region_bounds.max_lat - ((row + 1) * lat_step)
            cell_bounds.append(
                _ChunkCell(
                    bounds=Bounds(min_lon=min_lon, min_lat=min_lat, max_lon=max_lon, max_lat=max_lat),
                    parcels=tuple(sorted(buckets[(row, col)], key=lambda item: item.parcel_id)),
                )
            )
    return cell_bounds


def _refine_cell(
    cell: _ChunkCell,
    *,
    target_parcels_per_chunk: int,
    target_chunk_width_m: float,
    target_chunk_height_m: float,
    max_chunk_aspect_ratio: float,
) -> list[_ChunkCell]:
    width_m, height_m = ground_span_m(cell.bounds)
    aspect = max(width_m / max(height_m, 1.0), height_m / max(width_m, 1.0))
    if (
        len(cell.parcels) <= target_parcels_per_chunk
        and width_m <= (target_chunk_width_m * _MAX_REFINEMENT_MULTIPLIER)
        and height_m <= (target_chunk_height_m * _MAX_REFINEMENT_MULTIPLIER)
        and aspect <= max_chunk_aspect_ratio
    ):
        return [cell]

    split_vertical = _should_split_vertical(
        width_m=width_m,
        height_m=height_m,
        target_chunk_width_m=target_chunk_width_m,
        target_chunk_height_m=target_chunk_height_m,
        aspect=aspect,
        max_chunk_aspect_ratio=max_chunk_aspect_ratio,
    )
    left, right = _split_cell(cell, split_vertical=split_vertical)
    if left is None or right is None:
        return [cell]
    return [
        *_refine_cell(
            left,
            target_parcels_per_chunk=target_parcels_per_chunk,
            target_chunk_width_m=target_chunk_width_m,
            target_chunk_height_m=target_chunk_height_m,
            max_chunk_aspect_ratio=max_chunk_aspect_ratio,
        ),
        *_refine_cell(
            right,
            target_parcels_per_chunk=target_parcels_per_chunk,
            target_chunk_width_m=target_chunk_width_m,
            target_chunk_height_m=target_chunk_height_m,
            max_chunk_aspect_ratio=max_chunk_aspect_ratio,
        ),
    ]


def _should_split_vertical(
    *,
    width_m: float,
    height_m: float,
    target_chunk_width_m: float,
    target_chunk_height_m: float,
    aspect: float,
    max_chunk_aspect_ratio: float,
) -> bool:
    if aspect > max_chunk_aspect_ratio:
        return width_m >= height_m
    width_excess = width_m / max(target_chunk_width_m, 1.0)
    height_excess = height_m / max(target_chunk_height_m, 1.0)
    return width_excess >= height_excess


def _split_cell(cell: _ChunkCell, *, split_vertical: bool) -> tuple[_ChunkCell | None, _ChunkCell | None]:
    if len(cell.parcels) < 2:
        return None, None
    ordered = sorted(
        cell.parcels,
        key=(
            (lambda item: (item.geometry.centroid.longitude, -item.geometry.centroid.latitude, item.parcel_id))
            if split_vertical
            else (lambda item: (-item.geometry.centroid.latitude, item.geometry.centroid.longitude, item.parcel_id))
        ),
    )
    midpoint = max(1, len(ordered) // 2)
    left_parcels = tuple(ordered[:midpoint])
    right_parcels = tuple(ordered[midpoint:])
    if not left_parcels or not right_parcels:
        return None, None

    if split_vertical:
        left_max_lon = max(parcel.geometry.centroid.longitude for parcel in left_parcels)
        right_min_lon = min(parcel.geometry.centroid.longitude for parcel in right_parcels)
        split_lon = (left_max_lon + right_min_lon) / 2
        if split_lon <= cell.bounds.min_lon or split_lon >= cell.bounds.max_lon:
            split_lon = (cell.bounds.min_lon + cell.bounds.max_lon) / 2
        return (
            _ChunkCell(
                bounds=Bounds(
                    min_lon=cell.bounds.min_lon,
                    min_lat=cell.bounds.min_lat,
                    max_lon=split_lon,
                    max_lat=cell.bounds.max_lat,
                ),
                parcels=left_parcels,
            ),
            _ChunkCell(
                bounds=Bounds(
                    min_lon=split_lon,
                    min_lat=cell.bounds.min_lat,
                    max_lon=cell.bounds.max_lon,
                    max_lat=cell.bounds.max_lat,
                ),
                parcels=right_parcels,
            ),
        )

    top_max_lat = min(parcel.geometry.centroid.latitude for parcel in left_parcels)
    bottom_min_lat = max(parcel.geometry.centroid.latitude for parcel in right_parcels)
    split_lat = (top_max_lat + bottom_min_lat) / 2
    if split_lat <= cell.bounds.min_lat or split_lat >= cell.bounds.max_lat:
        split_lat = (cell.bounds.min_lat + cell.bounds.max_lat) / 2
    return (
        _ChunkCell(
            bounds=Bounds(
                min_lon=cell.bounds.min_lon,
                min_lat=split_lat,
                max_lon=cell.bounds.max_lon,
                max_lat=cell.bounds.max_lat,
            ),
            parcels=left_parcels,
        ),
        _ChunkCell(
            bounds=Bounds(
                min_lon=cell.bounds.min_lon,
                min_lat=cell.bounds.min_lat,
                max_lon=cell.bounds.max_lon,
                max_lat=split_lat,
            ),
            parcels=right_parcels,
        ),
    )


def _cell_sort_key(cell: _ChunkCell) -> tuple[float, float, str]:
    centroid_lat = sum(parcel.geometry.centroid.latitude for parcel in cell.parcels) / len(cell.parcels)
    centroid_lon = sum(parcel.geometry.centroid.longitude for parcel in cell.parcels) / len(cell.parcels)
    anchor_id = min(parcel.parcel_id for parcel in cell.parcels)
    return (-centroid_lat, centroid_lon, anchor_id)


def _log_chunking_metrics(
    *,
    region_name: str,
    chunks: list[RegionChunk],
    total_parcels: int,
    empty_chunks_skipped: int,
) -> None:
    if not chunks:
        logger.info(
            "REGION_CHUNK_DEBUG",
            extra={
                "region_name": region_name,
                "total_region_chunks": 0,
                "total_parcels": total_parcels,
                "parcels_assigned": 0,
                "parcels_unassigned": total_parcels,
                "duplicate_primary_assignments": 0,
                "empty_chunks_skipped": empty_chunks_skipped,
                "min_chunk_width_m": 0.0,
                "max_chunk_width_m": 0.0,
                "min_chunk_height_m": 0.0,
                "max_chunk_height_m": 0.0,
                "max_chunk_aspect_ratio": 0.0,
                "min_parcels_per_chunk": 0,
                "avg_parcels_per_chunk": 0.0,
                "max_parcels_per_chunk": 0,
            },
        )
        return

    assigned_parcel_ids = [parcel_id for chunk in chunks for parcel_id in chunk.parcel_ids]
    unique_assigned = set(assigned_parcel_ids)
    duplicate_primary_assignments = len(assigned_parcel_ids) - len(unique_assigned)
    width_values: list[float] = []
    height_values: list[float] = []
    aspect_values: list[float] = []
    parcel_counts = [chunk.parcel_count for chunk in chunks]
    for chunk in chunks:
        bounds = Bounds(
            min_lon=chunk.bbox_min.longitude,
            min_lat=chunk.bbox_min.latitude,
            max_lon=chunk.bbox_max.longitude,
            max_lat=chunk.bbox_max.latitude,
        )
        width_m, height_m = ground_span_m(bounds)
        width_values.append(width_m)
        height_values.append(height_m)
        aspect_values.append(max(width_m / max(height_m, 1.0), height_m / max(width_m, 1.0)))

    logger.info(
        "REGION_CHUNK_DEBUG",
        extra={
            "region_name": region_name,
            "total_region_chunks": len(chunks),
            "total_parcels": total_parcels,
            "parcels_assigned": len(unique_assigned),
            "parcels_unassigned": max(total_parcels - len(unique_assigned), 0),
            "duplicate_primary_assignments": duplicate_primary_assignments,
            "empty_chunks_skipped": empty_chunks_skipped,
            "min_chunk_width_m": round(min(width_values), 2),
            "max_chunk_width_m": round(max(width_values), 2),
            "min_chunk_height_m": round(min(height_values), 2),
            "max_chunk_height_m": round(max(height_values), 2),
            "max_chunk_aspect_ratio": round(max(aspect_values), 3),
            "min_parcels_per_chunk": min(parcel_counts),
            "avg_parcels_per_chunk": round(sum(parcel_counts) / len(parcel_counts), 2),
            "max_parcels_per_chunk": max(parcel_counts),
        },
    )
