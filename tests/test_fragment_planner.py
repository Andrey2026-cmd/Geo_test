from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.domain.geo import MapFragment
from src.use_cases.fragment_processing import build_map_fragments, select_preview_fragment
from src.use_cases.fragment_processing.planner_support import Bounds, ground_span_m


def _parcel(
    parcel_id: str,
    longitude: float,
    latitude: float,
    *,
    lon_delta: float = 0.0002,
    lat_delta: float = 0.0002,
) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan=f"{parcel_id}-LP",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=longitude, latitude=latitude),
                Coordinate(longitude=longitude + lon_delta, latitude=latitude),
                Coordinate(longitude=longitude + lon_delta, latitude=latitude - lat_delta),
            ]],
            centroid=Coordinate(longitude=longitude + lon_delta / 2, latitude=latitude - lat_delta / 2),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


def _fragment_span(fragment: MapFragment) -> tuple[float, float]:
    return ground_span_m(
        Bounds(
            min_lon=fragment.bbox_min.longitude,
            min_lat=fragment.bbox_min.latitude,
            max_lon=fragment.bbox_max.longitude,
            max_lat=fragment.bbox_max.latitude,
        )
    )


def test_build_map_fragments_assigns_each_parcel_exactly_once():
    parcels = [
        _parcel("parcel-001", 153.3600, -28.0100, lon_delta=0.00018, lat_delta=0.00022),
        _parcel("parcel-002", 153.3603, -28.0102, lon_delta=0.00014, lat_delta=0.00020),
        _parcel("parcel-003", 153.3607, -28.0104, lon_delta=0.00016, lat_delta=0.00018),
        _parcel("parcel-004", 153.3660, -28.0140, lon_delta=0.00022, lat_delta=0.00015),
        _parcel("parcel-005", 153.3664, -28.0142, lon_delta=0.00020, lat_delta=0.00016),
        _parcel("parcel-006", 153.3669, -28.0145, lon_delta=0.00019, lat_delta=0.00017),
        _parcel("parcel-007", 153.3700, -28.0170, lon_delta=0.00021, lat_delta=0.00019),
    ]

    fragments = build_map_fragments(
        region_id="LOC123",
        parcels=parcels,
        max_parcels_per_fragment=3,
        max_ground_span_m=700,
        padding_m=12,
    )

    assert fragments
    assigned_ids = [parcel_id for fragment in fragments for parcel_id in fragment.parcel_ids]
    assert len(assigned_ids) == len(set(assigned_ids))
    assert set(assigned_ids) == {parcel.parcel_id for parcel in parcels}

    for fragment in fragments:
        assert fragment.parcel_ids
        assert fragment.analysis_parcel_ids == fragment.parcel_ids
        assert fragment.deferred_parcel_ids == []
        assert len(fragment.parcel_ids) <= 3
        width_m, height_m = _fragment_span(fragment)
        assert width_m <= 700
        assert height_m <= 700


def test_build_map_fragments_is_deterministic_for_same_parcels():
    parcels = [
        _parcel("parcel-001", 153.3600, -28.0100),
        _parcel("parcel-002", 153.3604, -28.0101),
        _parcel("parcel-003", 153.3608, -28.0102),
        _parcel("parcel-004", 153.3660, -28.0140),
        _parcel("parcel-005", 153.3664, -28.0141),
    ]

    fragments_a = build_map_fragments(
        region_id="LOC123",
        parcels=parcels,
        max_parcels_per_fragment=3,
        max_ground_span_m=800,
        padding_m=10,
    )
    fragments_b = build_map_fragments(
        region_id="LOC123",
        parcels=list(reversed(parcels)),
        max_parcels_per_fragment=3,
        max_ground_span_m=800,
        padding_m=10,
    )

    assert [fragment.parcel_ids for fragment in fragments_a] == [fragment.parcel_ids for fragment in fragments_b]
    assert [fragment.fragment_id for fragment in fragments_a] == [fragment.fragment_id for fragment in fragments_b]


def test_build_map_fragments_returns_empty_list_for_empty_input():
    assert build_map_fragments(region_id="LOC123", parcels=[]) == []


def test_build_map_fragments_keeps_single_large_parcel_in_one_valid_fragment():
    parcels = [
        _parcel("parcel-001", 153.3600, -28.0100, lon_delta=0.0045, lat_delta=0.0002),
        _parcel("parcel-002", 153.3660, -28.0110, lon_delta=0.0002, lat_delta=0.0002),
    ]

    fragments = build_map_fragments(
        region_id="LOC123",
        parcels=parcels,
        max_parcels_per_fragment=3,
        max_ground_span_m=360,
        padding_m=12,
    )

    assert len(fragments) == 2
    assert fragments[0].parcel_ids == ["parcel-001"]
    assert fragments[0].analysis_parcel_ids == ["parcel-001"]
    assert fragments[1].parcel_ids == ["parcel-002"]
    assert fragments[1].analysis_parcel_ids == ["parcel-002"]


def test_select_preview_fragment_prefers_more_analysis_parcels_then_less_deferred():
    fragments = [
        MapFragment(
            fragment_id="fragment-003",
            region_id="LOC123",
            parcel_ids=["a", "b", "c"],
            analysis_parcel_ids=["a"],
            deferred_parcel_ids=["b", "c"],
            bbox_min=Coordinate(longitude=153.36, latitude=-28.02),
            bbox_max=Coordinate(longitude=153.37, latitude=-28.01),
            target_width_px=1600,
            target_height_px=1600,
        ),
        MapFragment(
            fragment_id="fragment-002",
            region_id="LOC123",
            parcel_ids=["d", "e", "f"],
            analysis_parcel_ids=["d", "e", "f"],
            deferred_parcel_ids=[],
            bbox_min=Coordinate(longitude=153.361, latitude=-28.021),
            bbox_max=Coordinate(longitude=153.366, latitude=-28.016),
            target_width_px=1600,
            target_height_px=1600,
        ),
        MapFragment(
            fragment_id="fragment-001",
            region_id="LOC123",
            parcel_ids=["g", "h"],
            analysis_parcel_ids=["g", "h"],
            deferred_parcel_ids=[],
            bbox_min=Coordinate(longitude=153.362, latitude=-28.022),
            bbox_max=Coordinate(longitude=153.368, latitude=-28.015),
            target_width_px=1600,
            target_height_px=1600,
        ),
    ]

    selected = select_preview_fragment(fragments)

    assert selected is not None
    assert selected.fragment_id == "fragment-002"
