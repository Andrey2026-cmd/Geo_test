"""In-memory repository for GeoProperty processing jobs."""
from __future__ import annotations

from src.domain.jobs import ProcessingJob


class InMemoryTaskStateRepository:
    """Keep operational task state in process memory."""

    def __init__(self) -> None:
        self._jobs: dict[str, ProcessingJob] = {}

    async def save_job(self, job: ProcessingJob) -> None:
        """Persist a full job snapshot."""
        self._jobs[job.job_id] = job

    async def get_job(self, job_id: str) -> ProcessingJob | None:
        """Load a job by identifier."""
        return self._jobs.get(job_id)

    async def find_latest_job_for_chat(self, chat_id: str) -> ProcessingJob | None:
        """Return the most recently updated job for the chat."""
        matches = [job for job in self._jobs.values() if job.chat_id == chat_id]
        if not matches:
            return None
        matches.sort(key=lambda item: item.updated_at, reverse=True)
        return matches[0]
