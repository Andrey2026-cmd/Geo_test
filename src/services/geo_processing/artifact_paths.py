"""Canonical Google Drive artifact paths for geo imagery outputs."""
from __future__ import annotations

_REGION_CHUNK_FOLDER = "01_Region_Chunks"
_SELECTED_CHUNK_FOLDER = "02_Selected_Chunks_Lot_Plans"
_STAGE1_CANDIDATE_FOLDER = "03_Stage1_Candidates"
_STAGE2_PROCESSED_FOLDER = "04_Stage2_Processed"
_LOT_PLAN_REVIEW_FOLDER = "05_Lot_Plan_Checks"


def build_region_chunk_map_artifact_path(*, region_name: str) -> str:
    """Return the Drive path for the region-level chunk map image."""
    safe_region_name = _safe_name(region_name)
    return f"{safe_region_name}/{_REGION_CHUNK_FOLDER}/{safe_region_name}_region_chunks.png"


def build_selected_chunk_overview_artifact_path(*, region_name: str, chunk_index: int) -> str:
    """Return the Drive path for the selected chunk overview image."""
    safe_region_name = _safe_name(region_name)
    return f"{safe_region_name}/{_SELECTED_CHUNK_FOLDER}/{safe_region_name}_chunk_{chunk_index:03d}_overview.png"


def build_selected_chunk_cadastre_artifact_path(*, region_name: str, chunk_index: int) -> str:
    """Return the Drive path for the selected chunk cadastral lot-plan preview image."""
    safe_region_name = _safe_name(region_name)
    return f"{safe_region_name}/{_SELECTED_CHUNK_FOLDER}/{safe_region_name}_chunk_{chunk_index:03d}_lot_plans.png"


def build_selected_chunk_fragments_artifact_path(*, region_name: str, chunk_index: int) -> str:
    """Return the Drive path for the selected chunk Stage 1 batch preview image."""
    safe_region_name = _safe_name(region_name)
    return f"{safe_region_name}/{_SELECTED_CHUNK_FOLDER}/{safe_region_name}_chunk_{chunk_index:03d}_stage1_batches.png"


def build_stage1_candidate_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    fragment_id: str,
) -> str:
    """Return the Drive path for a Stage 1 candidate image."""
    safe_region_name = _safe_name(region_name)
    chunk_part = f"chunk_{chunk_index:03d}" if chunk_index is not None else "chunk_unknown"
    return (
        f"{safe_region_name}/{_STAGE1_CANDIDATE_FOLDER}/"
        f"{safe_region_name}_{chunk_part}_stage1_candidate_{_safe_name(fragment_id)}.jpg"
    )


def build_stage2_processed_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    parcel_id: str,
) -> str:
    """Return the Drive path for a Stage 2 processed candidate image."""
    safe_region_name = _safe_name(region_name)
    chunk_part = f"chunk_{chunk_index:03d}" if chunk_index is not None else "chunk_unknown"
    return (
        f"{safe_region_name}/{_STAGE2_PROCESSED_FOLDER}/"
        f"{safe_region_name}_{chunk_part}_stage2_processed_{_safe_name(parcel_id)}.jpg"
    )


def build_direct_review_fragment_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    selected_fragment_index: int | None,
) -> str:
    """Return the Drive path for a direct AI-fragment review image."""
    safe_region_name = _safe_name(region_name)
    safe_chunk_suffix = f"_chunk_{chunk_index}" if chunk_index is not None else ""
    fragment_index = selected_fragment_index if selected_fragment_index is not None else "review"
    return f"{safe_region_name}/{_STAGE2_PROCESSED_FOLDER}/{safe_region_name}{safe_chunk_suffix}_fragment_{fragment_index}.png"


def build_direct_review_parcel_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    selected_parcel_id: str,
) -> str:
    """Return the Drive path for a direct cadastral parcel review image."""
    safe_region_name = _safe_name(region_name)
    chunk_part = f"chunk_{chunk_index:03d}" if chunk_index is not None else "chunk_unknown"
    return (
        f"{safe_region_name}/{_LOT_PLAN_REVIEW_FOLDER}/"
        f"{safe_region_name}_{chunk_part}_lot_plan_review_{_safe_name(selected_parcel_id)}.png"
    )


def build_direct_review_annotated_artifact_path(
    *,
    region_name: str,
    chunk_index: int | None,
    selected_fragment_index: int | None,
    selected_parcel_id: str | None,
) -> str:
    """Return the Drive path for the annotated direct-review image."""
    if selected_fragment_index is not None:
        base_path = build_direct_review_fragment_artifact_path(
            region_name=region_name,
            chunk_index=chunk_index,
            selected_fragment_index=selected_fragment_index,
        )
    elif selected_parcel_id:
        base_path = build_direct_review_parcel_artifact_path(
            region_name=region_name,
            chunk_index=chunk_index,
            selected_parcel_id=selected_parcel_id,
        )
    else:
        base_path = f"{_safe_name(region_name)}/{_STAGE2_PROCESSED_FOLDER}/{_safe_name(region_name)}_review.png"
    stem = base_path.rsplit(".", 1)[0]
    return f"{stem}_annotated.jpg"


def _safe_name(value: str) -> str:
    """Return a Drive-path-safe display name without changing human readability."""
    normalized = str(value or "").strip()
    return normalized.replace("/", "_").replace("\\", "_")
