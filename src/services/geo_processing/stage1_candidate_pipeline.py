"""Buffered Stage 1 candidate persistence and upload queue helpers."""
from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field

from src.domain.contracts.geo_ports import ObjectStoragePort, ResultExporterPort
from src.domain.geo import CadastralParcel, MapFragment
from src.domain.jobs import Stage1CandidateRow
from src.domain.scoring import ScoringResult
from src.services.geo_processing.artifact_paths import build_stage1_candidate_artifact_path

logger = logging.getLogger(__name__)

_SHEETS_WRITE_BATCH_SIZE = 10
_DRIVE_UPLOAD_CONCURRENCY = 3
_STAGE1_BATCH_SIZE = 1


@dataclass(slots=True)
class Stage1CandidateSheetState:
    """Tracked Stage 1 candidate row and its derived persistence metadata."""

    row: Stage1CandidateRow
    fragment_id: str
    parcel_id: str


@dataclass(slots=True)
class Stage1UploadResult:
    """Result of one queued Drive upload."""

    fragment_id: str
    parcel_ids: list[str]
    row_numbers: list[int]
    link: str | None
    content_type: str
    status: str
    error_message: str | None = None
    duration_ms: int = 0


def stage1_batch_size() -> int:
    """Return the number of Stage 1 parcel-batch fragments executed per conveyor batch."""
    return _STAGE1_BATCH_SIZE


def make_stage1_candidate_idempotency_key(*, job_id: str, chunk_id: str | None, fragment_id: str, parcel_id: str) -> str:
    """Build a stable idempotency key for one Stage 1 candidate row."""
    return f"{job_id}|{chunk_id or 'no-chunk'}|{fragment_id}|{parcel_id}|stage1"


def build_stage1_candidate_row(
    *,
    job_id: str,
    region_name: str,
    chunk_id: str | None,
    fragment_id: str,
    parcel: CadastralParcel,
    result: ScoringResult,
    now_iso: str,
    screening_image_link: str | None = None,
    screening_image_status: str = "uploading",
    screening_image_error: str | None = None,
    stage2_status: str = "pending",
    sheet_row_number: int | None = None,
) -> Stage1CandidateRow:
    """Build an operational Stage 1 candidate row."""
    coordinates = f"{parcel.geometry.centroid.latitude:.6f},{parcel.geometry.centroid.longitude:.6f}"
    return Stage1CandidateRow(
        job_id=job_id,
        region_name=region_name,
        chunk_id=chunk_id,
        fragment_id=fragment_id,
        parcel_id=parcel.parcel_id,
        address_text=_address_text(parcel),
        coordinates=coordinates,
        ai_score=result.score,
        ai_confidence=result.confidence,
        found_features=", ".join(result.applied_feature_keys),
        reason=result.screening_reason,
        status="stage1_candidate",
        screening_image_status=screening_image_status,
        screening_image_link=screening_image_link,
        stage2_status=stage2_status,
        created_at=now_iso,
        updated_at=now_iso,
        screening_image_error=screening_image_error,
        idempotency_key=make_stage1_candidate_idempotency_key(
            job_id=job_id,
            chunk_id=chunk_id,
            fragment_id=fragment_id,
            parcel_id=parcel.parcel_id,
        ),
        sheet_row_number=sheet_row_number,
        stage1_candidate_signals=", ".join(result.applied_feature_keys) or "n/a",
        stage1_candidate_reason=result.screening_reason,
        screening_confidence=result.confidence,
    )


def group_fragment_candidates(
    *,
    fragment: MapFragment,
    parcels_by_id: dict[str, CadastralParcel],
    best_stage1_by_parcel: dict[str, ScoringResult],
    job_id: str,
    region_name: str,
    chunk_id: str | None,
    now_iso: str,
) -> list[Stage1CandidateRow]:
    """Return Stage 1 rows for one fragment using the best scoring candidate parcels."""
    rows: list[Stage1CandidateRow] = []
    for parcel_id in fragment.analysis_parcel_ids:
        result = best_stage1_by_parcel.get(parcel_id)
        parcel = parcels_by_id.get(parcel_id)
        if result is None or parcel is None or result.screening_decision != "candidate":
            continue
        rows.append(
            build_stage1_candidate_row(
                job_id=job_id,
                region_name=region_name,
                chunk_id=chunk_id,
                fragment_id=fragment.fragment_id,
                parcel=parcel,
                result=result,
                now_iso=now_iso,
            )
        )
    return rows


class BufferedStage1SheetsWriter:
    """Buffered Sheets writer that appends Stage 1 rows in batches and updates them later."""

    def __init__(self, *, result_exporter: ResultExporterPort, batch_size: int = _SHEETS_WRITE_BATCH_SIZE) -> None:
        self._result_exporter = result_exporter
        self._batch_size = max(1, int(batch_size))
        self._buffer: list[Stage1CandidateRow] = []

    @property
    def pending_count(self) -> int:
        """Return buffered rows waiting for append."""
        return len(self._buffer)

    async def queue(self, row: Stage1CandidateRow) -> list[Stage1CandidateRow]:
        """Queue one row and flush automatically when the batch is full."""
        self._buffer.append(row)
        if len(self._buffer) >= self._batch_size:
            return await self.flush()
        return []

    async def flush(self) -> list[Stage1CandidateRow]:
        """Append the buffered rows and return copies with resolved sheet row numbers."""
        if not self._buffer:
            return []
        rows = list(self._buffer)
        self._buffer.clear()
        logger.info("SHEETS_WRITE_BATCH_STARTED", extra={"candidate_count_batch": len(rows)})
        row_numbers = await self._result_exporter.append_stage1_candidates(rows)
        if len(row_numbers) != len(rows):
            raise ValueError("Stage 1 sheet append did not return the expected row count")
        flushed = [
            row.model_copy(update={"sheet_row_number": row_number, "updated_at": row.updated_at or row.created_at})
            for row, row_number in zip(rows, row_numbers, strict=True)
        ]
        logger.info(
            "SHEETS_WRITE_BATCH_DONE",
            extra={"candidate_count_batch": len(flushed), "sheets_rows_written": len(flushed)},
        )
        return flushed


class DriveUploadQueue:
    """Bounded async queue that uploads one screening image per fragment."""

    def __init__(self, *, object_storage: ObjectStoragePort, concurrency: int = _DRIVE_UPLOAD_CONCURRENCY) -> None:
        self._object_storage = object_storage
        self._semaphore = asyncio.Semaphore(max(1, int(concurrency)))
        self._tasks: set[asyncio.Task[Stage1UploadResult]] = set()

    @property
    def size(self) -> int:
        """Return the number of queued tasks."""
        return len(self._tasks)

    def enqueue(
        self,
        *,
        job_id: str,
        region_name: str,
        chunk_index: int | None,
        fragment: MapFragment,
        frame_image_bytes: bytes,
        content_type: str,
        candidate_rows: list[Stage1CandidateRow],
    ) -> None:
        """Schedule one fragment upload task without blocking Stage 1 processing."""
        task = asyncio.create_task(
            self._run_upload(
                job_id=job_id,
                region_name=region_name,
                chunk_index=chunk_index,
                fragment=fragment,
                frame_image_bytes=frame_image_bytes,
                content_type=content_type,
                candidate_rows=candidate_rows,
            )
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def drain_completed(self) -> list[Stage1UploadResult]:
        """Return finished uploads without waiting for pending tasks."""
        completed: list[Stage1UploadResult] = []
        done = [task for task in self._tasks if task.done()]
        for task in done:
            completed.append(await task)
        return completed

    async def wait_all(self) -> list[Stage1UploadResult]:
        """Wait for all queued uploads to complete."""
        if not self._tasks:
            return []
        results = await asyncio.gather(*list(self._tasks))
        self._tasks.clear()
        return list(results)

    async def _run_upload(
        self,
        *,
        job_id: str,
        region_name: str,
        chunk_index: int | None,
        fragment: MapFragment,
        frame_image_bytes: bytes,
        content_type: str,
        candidate_rows: list[Stage1CandidateRow],
    ) -> Stage1UploadResult:
        started_at = time.perf_counter()
        logger.info(
            "DRIVE_UPLOAD_QUEUE_TASK_STARTED",
            extra={
                "job_id": job_id,
                "fragment_id": fragment.fragment_id,
                "parcel_id": candidate_rows[0].parcel_id if candidate_rows else None,
                "candidate_count_batch": len(candidate_rows),
                "drive_upload_queue_size": self.size,
            },
        )
        try:
            async with self._semaphore:
                link = await self._object_storage.store_bytes(
                    path=build_stage1_candidate_artifact_path(
                        region_name=region_name,
                        chunk_index=chunk_index,
                        fragment_id=fragment.fragment_id,
                    ),
                    content=frame_image_bytes,
                    content_type=content_type,
                )
            logger.info(
                "DRIVE_UPLOAD_QUEUE_TASK_DONE",
                extra={
                    "job_id": job_id,
                    "fragment_id": fragment.fragment_id,
                    "candidate_count_batch": len(candidate_rows),
                    "drive_upload_queue_size": self.size,
                    "duration_ms": int((time.perf_counter() - started_at) * 1000),
                },
            )
            return Stage1UploadResult(
                fragment_id=fragment.fragment_id,
                parcel_ids=[row.parcel_id for row in candidate_rows],
                row_numbers=[row.sheet_row_number or 0 for row in candidate_rows],
                link=link,
                content_type=content_type,
                status="uploaded",
                duration_ms=int((time.perf_counter() - started_at) * 1000),
            )
        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "DRIVE_UPLOAD_QUEUE_TASK_FAILED",
                extra={
                    "job_id": job_id,
                    "fragment_id": fragment.fragment_id,
                    "candidate_count_batch": len(candidate_rows),
                    "drive_upload_queue_size": self.size,
                    "error": str(exc),
                },
            )
            return Stage1UploadResult(
                fragment_id=fragment.fragment_id,
                parcel_ids=[row.parcel_id for row in candidate_rows],
                row_numbers=[row.sheet_row_number or 0 for row in candidate_rows],
                link=None,
                content_type=content_type,
                status="failed",
                error_message=str(exc),
                duration_ms=int((time.perf_counter() - started_at) * 1000),
            )


def chunk_stage1_fragments(fragments: list[MapFragment], *, batch_size: int = _STAGE1_BATCH_SIZE) -> list[list[MapFragment]]:
    """Split stage-1 fragments into deterministic batches."""
    if batch_size <= 0:
        raise ValueError("batch_size must be greater than zero")
    return [fragments[index : index + batch_size] for index in range(0, len(fragments), batch_size)]


def _address_text(parcel: CadastralParcel) -> str:
    address_text = str(parcel.address_text or "").strip()
    if address_text:
        return address_text
    lot_plan = str(parcel.lot_plan or "").strip()
    if lot_plan:
        return f"Lot/Plan {lot_plan}"
    return "Address unavailable"
