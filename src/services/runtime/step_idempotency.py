"""In-memory step idempotency helper for local/test execution."""
from __future__ import annotations


class StepIdempotencyPolicy:
    """Small deterministic idempotency helper for a single process."""

    def __init__(self) -> None:
        self._completed: set[str] = set()

    @staticmethod
    def build_key(*, job_id: str, step: str) -> str:
        return f"{job_id}:{step}"

    def is_step_completed(self, *, job_id: str, step: str) -> bool:
        return self.build_key(job_id=job_id, step=step) in self._completed

    def mark_step_completed(self, *, job_id: str, step: str) -> None:
        self._completed.add(self.build_key(job_id=job_id, step=step))
