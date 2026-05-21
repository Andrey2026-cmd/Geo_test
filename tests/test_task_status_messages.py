from src.domain.jobs import ProcessingJob
from src.use_cases.task_status.status_messages import (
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

    assert "Stage 1 puzzle fragments: 7" in confirmed
    assert "Stage 1 puzzle fragments: 7" in status
    assert "Stage 1 planning image:" in confirmed
    assert "Stage 1 planning image:" in status
    assert "Completed batches: 2/6" in confirmed
    assert "Current batch: 3/6" in status
    assert "Failed batch: 3" in status


def test_failed_chunk_recovery_keyboard_exposes_retry_and_restart_actions() -> None:
    keyboard = build_failed_chunk_recovery_keyboard(language="en")

    assert keyboard["keyboard"][0][0]["text"] == "Retry Batch"
    assert keyboard["keyboard"][1][0]["text"] == "Restart Chunk"
