"""Firestore-backed repository for GeoProperty processing jobs."""
from __future__ import annotations

from src.adapters.database.firestore.firestore_async_executor import run_blocking
from src.adapters.database.firestore.firestore_client_factory import get_firestore_client
from src.adapters.database.firestore.storage_primitives import explicit_replace_document, get_document
from src.domain.jobs import ProcessingJob

_DEFAULT_COLLECTION = "geo_processing_jobs"


class FirestoreTaskStateRepository:
    """Persist and query Geo-AI job state in Firestore."""

    def __init__(self, *, collection: str = _DEFAULT_COLLECTION) -> None:
        self._collection = collection

    async def save_job(self, job: ProcessingJob) -> None:
        """Persist the full canonical job document."""
        await run_blocking(
            explicit_replace_document,
            self._collection,
            job.job_id,
            job.model_dump(exclude_none=True),
        )

    async def get_job(self, job_id: str) -> ProcessingJob | None:
        """Load a job by identifier."""
        payload = await run_blocking(get_document, self._collection, job_id)
        if payload is None:
            return None
        return ProcessingJob.model_validate(payload)

    async def find_latest_job_for_chat(self, chat_id: str) -> ProcessingJob | None:
        """Return the most recently updated job for a Telegram chat."""

        def _load_latest() -> ProcessingJob | None:
            client = get_firestore_client()
            if client is None:
                return None
            query = client.collection(self._collection).where("chat_id", "==", chat_id)
            jobs: list[ProcessingJob] = []
            for document in query.stream():
                payload = document.to_dict() or {}
                jobs.append(ProcessingJob.model_validate(payload))
            if not jobs:
                return None
            jobs.sort(key=lambda item: item.updated_at, reverse=True)
            return jobs[0]

        return await run_blocking(_load_latest)
