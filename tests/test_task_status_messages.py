from src.domain.jobs import ProcessingJob
from src.domain.geo import CadastralParcel, Coordinate, OfficialRegion, ParcelGeometry
from src.services.geo_processing.direct_parcel_messages import direct_parcel_completed_message
from src.use_cases.task_status.status_messages import (
    build_chunk_batch_progress_message,
    build_failed_chunk_recovery_keyboard,
    build_status_message,
    build_task_confirmed_message,
)


def _job() -> ProcessingJob:
    return ProcessingJob(
        job_id="geo-1",
        chat_id="chat-1",
        status="partial",
        raw_user_input="/new_task Carrara chunk 1",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[1],
        parcel_count=42,
        total_fragments=118,
        batch_size=20,
        total_batches=6,
        completed_batches=2,
        current_batch_index=3,
        failed_batch_index=3,
        fragment_count=9,
        stage1_puzzle_fragment_count=7,
        stage1_total_parcel_count=42,
        stage1_processed_parcel_count=40,
        stage1_current_batch_parcel_count=20,
        stage1_last_batch_parcel_count=20,
        stage1_last_batch_candidate_count=3,
        stage1_planning_image_link="https://drive.google.com/file/d/planning-image/view",
        stage1_candidate_count=3,
        stage2_review_count=2,
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:10:00+00:00",
    )


def test_task_status_messages_include_stage1_puzzle_fragment_count() -> None:
    job = _job()

    confirmed = build_task_confirmed_message(job, language="en")
    status = build_status_message(job, language="en")
    progress = build_chunk_batch_progress_message(job, language="en")

    assert "Stage 1 lot/plans: 42" in confirmed
    assert "Stage 1 processed lot/plans: 40" in confirmed
    assert "Stage 1 lot/plans: 42" in status
    assert "Stage 1 processed lot/plans: 40" in status
    assert "Stage 1 planning image:" in confirmed
    assert "Stage 1 planning image:" in status
    assert "Completed batches: 2/6" in confirmed
    assert "Current batch: 3/6" in status
    assert "Failed batch: 3" in status
    assert "Lot/plans in batch: 20" in progress
    assert "Processed lot/plans: 40/42" in progress
    assert "Candidates in batch: 3" in progress


def test_failed_chunk_recovery_keyboard_exposes_retry_and_restart_actions() -> None:
    keyboard = build_failed_chunk_recovery_keyboard(language="en")

    assert keyboard["keyboard"][0][0]["text"] == "Retry Batch"
    assert keyboard["keyboard"][1][0]["text"] == "Restart Chunk"


def test_direct_parcel_completed_message_includes_summary_fields() -> None:
    job = ProcessingJob(
        job_id="geo-1",
        chat_id="chat-1",
        status="completed",
        raw_user_input="1RP100001",
        requested_regions=["Carrara"],
        selected_region_name="Carrara",
        selected_region_id="LOC123",
        selected_chunk_ids=[],
        direct_review_found=True,
        direct_review_priority="high_priority",
        direct_review_ai_score=20,
        direct_review_ai_confidence=0.92,
        direct_review_ai_certainty="clear_sign",
        direct_review_found_features="overgrown vegetation, clutter rubbish",
        direct_review_decision_reason="Detailed review confirmed the parcel requires attention.",
        direct_review_uncertainty_comment="No major ambiguity detected.",
        created_at="2026-05-18T10:00:00+00:00",
        updated_at="2026-05-18T10:10:00+00:00",
    )
    parcel = CadastralParcel(
        parcel_id="parcel-1",
        lot_plan="1RP100001",
        address_text="12 Riverwalk Drive, Carrara",
        region_id="LOC123",
        geometry=ParcelGeometry(
            geometry_type="polygon",
            rings=[[Coordinate(longitude=153.36, latitude=-28.01)]],
            centroid=Coordinate(longitude=153.36, latitude=-28.01),
            source_crs="EPSG:4326",
        ),
        source="test",
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Carrara",
        state="QLD",
        boundary={
            "geometry_type": "polygon",
            "rings": [[
                Coordinate(longitude=153.36, latitude=-28.01),
                Coordinate(longitude=153.361, latitude=-28.01),
                Coordinate(longitude=153.361, latitude=-28.011),
            ]],
            "source_crs": "EPSG:4326",
        },
        source="test",
    )

    message = direct_parcel_completed_message(job=job, parcel=parcel, region=region, language="ru")

    assert "Обнаружено: да" in message
    assert "Приоритет: высокий" in message
    assert "AI score: 20" in message
    assert "Уверенность AI: ясный признак" in message
    assert "Признаки: overgrown vegetation, clutter rubbish" in message
