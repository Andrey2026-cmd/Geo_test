from src.services.geo_processing.artifact_paths import (
    build_direct_review_annotated_artifact_path,
    build_direct_review_fragment_artifact_path,
    build_direct_review_parcel_artifact_path,
    build_region_chunk_map_artifact_path,
    build_selected_chunk_cadastre_artifact_path,
    build_selected_chunk_fragments_artifact_path,
    build_selected_chunk_overview_artifact_path,
)


def test_region_chunk_map_artifact_path_uses_region_folder():
    assert build_region_chunk_map_artifact_path(region_name="Labrador") == "Labrador/Район/Labrador_chunks.png"


def test_selected_chunk_artifact_paths_use_separate_folder_types():
    assert build_selected_chunk_overview_artifact_path(region_name="Labrador", chunk_index=2) == "Labrador/Чанк/Labrador_chunk_2.png"
    assert build_selected_chunk_cadastre_artifact_path(region_name="Labrador", chunk_index=2) == "Labrador/Кадастр/Labrador_chunk_2_cadastre.png"
    assert build_selected_chunk_fragments_artifact_path(region_name="Labrador", chunk_index=2) == "Labrador/Фрагмент/Labrador_chunk_2_fragments.png"


def test_direct_review_artifact_paths_use_region_owned_subfolders():
    assert build_direct_review_fragment_artifact_path(
        region_name="Labrador",
        chunk_index=2,
        selected_fragment_index=4,
    ) == "Labrador/Фрагмент/Labrador_chunk_2_fragment_4.png"
    assert build_direct_review_parcel_artifact_path(
        region_name="Labrador",
        chunk_index=2,
        selected_parcel_id="parcel-001",
    ) == "Labrador/Кадастр/Labrador_chunk_2_cadastre_parcel-001.png"
    assert build_direct_review_annotated_artifact_path(
        region_name="Labrador",
        chunk_index=2,
        selected_fragment_index=4,
        selected_parcel_id=None,
    ) == "Labrador/Фрагмент/Labrador_chunk_2_fragment_4_annotated.jpg"
