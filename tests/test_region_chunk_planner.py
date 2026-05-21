from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.use_cases.fragment_processing import build_region_chunk_map


def _parcel(parcel_id: str, longitude: float, latitude: float) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan=f"{parcel_id}-LP",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=longitude, latitude=latitude),
                Coordinate(longitude=longitude + 0.0002, latitude=latitude),
                Coordinate(longitude=longitude + 0.0002, latitude=latitude - 0.0002),
            ]],
            centroid=Coordinate(longitude=longitude + 0.0001, latitude=latitude - 0.0001),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


def test_build_region_chunk_map_splits_into_reasonable_deterministic_chunks() -> None:
    parcels = [
        _parcel("parcel-005", 153.3650, -28.0150),
        _parcel("parcel-001", 153.3610, -28.0110),
        _parcel("parcel-004", 153.3640, -28.0140),
        _parcel("parcel-002", 153.3620, -28.0120),
        _parcel("parcel-003", 153.3630, -28.0130),
    ]

    chunk_map = build_region_chunk_map(
        region_id="LOC123",
        region_name="Carrara",
        parcels=parcels,
        target_parcels_per_chunk=2,
    )

    assert chunk_map.chunk_count >= 2
    assert chunk_map.total_parcel_count == 5
    assert chunk_map.chunks[0].chunk_id == "LOC123-chunk-001"
    assert max(chunk.parcel_count for chunk in chunk_map.chunks) <= 2
    assert sorted(parcel_id for chunk in chunk_map.chunks for parcel_id in chunk.parcel_ids) == [
        "parcel-001",
        "parcel-002",
        "parcel-003",
        "parcel-004",
        "parcel-005",
    ]
    assert len({parcel_id for chunk in chunk_map.chunks for parcel_id in chunk.parcel_ids}) == 5


def test_build_region_chunk_map_keeps_chunk_aspect_ratio_below_limit() -> None:
    parcels = [
        _parcel(f"parcel-{index:03d}", 153.360 + ((index % 6) * 0.0012), -28.010 - ((index // 6) * 0.0009))
        for index in range(24)
    ]

    chunk_map = build_region_chunk_map(
        region_id="LOC123",
        region_name="Labrador",
        parcels=parcels,
        target_parcels_per_chunk=4,
        target_chunk_width_m=900.0,
        target_chunk_height_m=900.0,
        max_chunk_aspect_ratio=2.0,
    )

    assert chunk_map.chunk_count >= 1
    for chunk in chunk_map.chunks:
        width = chunk.bbox_max.longitude - chunk.bbox_min.longitude
        height = chunk.bbox_max.latitude - chunk.bbox_min.latitude
        ratio = max(width / max(height, 1e-9), height / max(width, 1e-9))
        assert ratio <= 2.0
