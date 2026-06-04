from src.domain.geo import CadastralParcel, Coordinate, ParcelGeometry
from src.services.geo_processing.chunk_mode_flow import _resolve_parcel_targets
from src.services.geo_processing.stage1_fragment_planner import build_stage1_fragments, sort_stage1_batch_parcels
from src.use_cases.task_status.main_menu_messages import build_main_menu_keyboard
from src.use_cases.task_status.status_messages import build_review_mode_keyboard


def _parcel(parcel_id: str, lot_plan: str | None, longitude: float) -> CadastralParcel:
    return CadastralParcel(
        parcel_id=parcel_id,
        lot_plan=lot_plan,
        address_text=f"{parcel_id} Example Street, Carrara",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=longitude, latitude=-28.01),
                Coordinate(longitude=longitude + 0.001, latitude=-28.01),
                Coordinate(longitude=longitude + 0.001, latitude=-28.011),
            ]],
            centroid=Coordinate(longitude=longitude + 0.0005, latitude=-28.0105),
            source_crs="EPSG:4326",
        ),
        source="test",
    )


def test_stage1_fragments_use_stable_lot_plan_batches_of_twenty() -> None:
    unordered = [
        _parcel(f"parcel-{index:03d}", f"{26 - index}RP100001", 153.30 + (index * 0.001))
        for index in range(1, 26)
    ]

    ordered = sort_stage1_batch_parcels(unordered)
    fragments = build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=unordered)

    assert [parcel.lot_plan for parcel in ordered[:3]] == ["1RP100001", "2RP100001", "3RP100001"]
    assert len(fragments) == 2
    assert len(fragments[0].analysis_parcel_ids) == 20
    assert len(fragments[1].analysis_parcel_ids) == 5
    assert fragments[0].fragment_id == "LOC123-chunk-001-fragment-001"
    assert fragments[1].fragment_id == "LOC123-chunk-001-fragment-002"
    assert fragments[0].analysis_parcel_ids[:3] == [parcel.parcel_id for parcel in ordered[:3]]


def test_stage1_fragment_sort_handles_mixed_numeric_and_text_lot_plans() -> None:
    mixed = [
        _parcel("parcel-001", "12RP100001", 153.301),
        _parcel("parcel-002", "COMMON AREA", 153.302),
        _parcel("parcel-003", "2RP100001", 153.303),
        _parcel("parcel-004", None, 153.304),
    ]

    ordered = sort_stage1_batch_parcels(mixed)
    fragments = build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=mixed)

    assert [parcel.parcel_id for parcel in ordered] == [
        "parcel-003",
        "parcel-001",
        "parcel-002",
        "parcel-004",
    ]
    assert len(fragments) == 1


def test_stage1_batch_counts_are_deterministic_for_boundary_sizes() -> None:
    assert build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=[]) == []

    one_to_twenty = [_parcel(f"parcel-{index:03d}", f"{index}RP100001", 153.30 + (index * 0.001)) for index in range(1, 21)]
    twenty_one_to_forty = [
        _parcel(f"parcel-{index:03d}", f"{index}RP100001", 153.30 + (index * 0.001)) for index in range(1, 41)
    ]

    assert len(build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=one_to_twenty)) == 1
    assert len(build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=twenty_one_to_forty[:21])) == 2
    assert len(build_stage1_fragments(scope_id="LOC123-chunk-001", parcels=twenty_one_to_forty)) == 2


def test_chunk_mode_resolves_multiple_lot_plans_and_ordinal_ranges() -> None:
    parcels = [
        _parcel("parcel-001", "1RP100001", 153.301),
        _parcel("parcel-002", "2RP100001", 153.302),
        _parcel("parcel-003", "3RP100001", 153.303),
    ]

    explicit = _resolve_parcel_targets(parcels, "1RP100001,3RP100001")
    ordinal_range = _resolve_parcel_targets(parcels, "1-2")

    assert [parcel.parcel_id for parcel in explicit] == ["parcel-001", "parcel-003"]
    assert [parcel.parcel_id for parcel in ordinal_range] == ["parcel-001", "parcel-002"]


def test_keyboards_no_longer_offer_fragment_review() -> None:
    main_menu = build_main_menu_keyboard(language="en")
    review_menu = build_review_mode_keyboard(language="en")

    assert main_menu["keyboard"] == [
        [{"text": "Region"}, {"text": "Chunk"}],
        [{"text": "Lot/Plan"}],
        [{"text": "Back"}],
    ]
    assert review_menu["keyboard"] == [
        [{"text": "Check Whole Chunk"}],
        [{"text": "Check Lot/Plan"}],
        [{"text": "Back"}],
    ]
