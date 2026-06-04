from src.services.geo_processing.artifact_paths import (
    build_direct_review_annotated_artifact_path,
    build_direct_review_fragment_artifact_path,
    build_direct_review_parcel_artifact_path,
    build_region_chunk_map_artifact_path,
    build_selected_chunk_cadastre_artifact_path,
    build_selected_chunk_fragments_artifact_path,
    build_selected_chunk_overview_artifact_path,
    build_stage1_candidate_artifact_path,
    build_stage2_processed_artifact_path,
)


def test_region_chunk_map_artifact_path_uses_region_folder():
    assert (
        build_region_chunk_map_artifact_path(region_name="Labrador")
        == "Labrador/01_Region_Chunks/Labrador_region_chunks.png"
    )


def test_selected_chunk_artifact_paths_use_separate_folder_types():
    assert (
        build_selected_chunk_overview_artifact_path(region_name="Labrador", chunk_index=2)
        == "Labrador/02_Selected_Chunks_Lot_Plans/Labrador_chunk_002_overview.png"
    )
    assert (
        build_selected_chunk_cadastre_artifact_path(region_name="Labrador", chunk_index=2)
        == "Labrador/02_Selected_Chunks_Lot_Plans/Labrador_chunk_002_lot_plans.png"
    )
    assert (
        build_selected_chunk_fragments_artifact_path(region_name="Labrador", chunk_index=2)
        == "Labrador/02_Selected_Chunks_Lot_Plans/Labrador_chunk_002_stage1_batches.png"
    )


def test_whole_chunk_artifact_paths_use_clear_batch_folders():
    assert (
        build_stage1_candidate_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            fragment_id="LOC123-fragment-004",
        )
        == "Labrador/03_Stage1_Candidates/Labrador_chunk_002_stage1_candidate_LOC123-fragment-004.jpg"
    )
    assert (
        build_stage2_processed_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            parcel_id="parcel-001",
        )
        == "Labrador/04_Stage2_Processed/Labrador_chunk_002_stage2_processed_parcel-001.jpg"
    )


def test_direct_review_artifact_paths_use_region_owned_subfolders():
    assert (
        build_direct_review_fragment_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            selected_fragment_index=4,
        )
        == "Labrador/04_Stage2_Processed/Labrador_chunk_2_fragment_4.png"
    )
    assert (
        build_direct_review_parcel_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            selected_parcel_id="parcel-001",
        )
        == "Labrador/05_Lot_Plan_Checks/Labrador_chunk_002_lot_plan_review_parcel-001.png"
    )
    assert (
        build_direct_review_annotated_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            selected_fragment_index=4,
            selected_parcel_id=None,
        )
        == "Labrador/04_Stage2_Processed/Labrador_chunk_2_fragment_4_annotated.jpg"
    )
    assert (
        build_direct_review_annotated_artifact_path(
            region_name="Labrador",
            chunk_index=2,
            selected_fragment_index=None,
            selected_parcel_id="parcel-001",
        )
        == "Labrador/05_Lot_Plan_Checks/Labrador_chunk_002_lot_plan_review_parcel-001_annotated.jpg"
    )
