import pytest

from src.adapters.persistence.firestore.task_state_repository import FirestoreTaskStateRepository


class _Document:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def to_dict(self) -> dict:
        return dict(self._payload)


class _Query:
    def __init__(self, payloads: list[dict]) -> None:
        self._payloads = payloads

    def stream(self):
        for payload in self._payloads:
            yield _Document(payload)


class _Collection:
    def __init__(self, payloads: list[dict]) -> None:
        self._payloads = payloads

    def where(self, field: str, op: str, value: str):
        assert field == "chat_id"
        assert op == "=="
        assert value == "chat-1"
        return _Query(self._payloads)


class _Client:
    def __init__(self, payloads: list[dict]) -> None:
        self._payloads = payloads

    def collection(self, _name: str):
        return _Collection(self._payloads)


@pytest.mark.asyncio
async def test_find_latest_job_for_chat_sorts_in_application_without_order_by(monkeypatch):
    payloads = [
        {
            "job_id": "job-older",
            "chat_id": "chat-1",
            "status": "queued",
            "raw_user_input": "/new_task Carrara",
            "requested_regions": ["Carrara"],
            "confirmation_options": ["Carrara"],
            "created_at": "2026-05-18T10:00:00+00:00",
            "updated_at": "2026-05-18T10:01:00+00:00",
            "errors": [],
        },
        {
            "job_id": "job-latest",
            "chat_id": "chat-1",
            "status": "awaiting_confirmation",
            "raw_user_input": "/new_task Merrimac",
            "requested_regions": ["Merrimac"],
            "confirmation_options": ["Merrimac"],
            "created_at": "2026-05-18T10:00:00+00:00",
            "updated_at": "2026-05-18T10:03:00+00:00",
            "errors": [],
        },
    ]
    monkeypatch.setattr(
        "src.adapters.persistence.firestore.task_state_repository.get_firestore_client",
        lambda: _Client(payloads),
    )

    repository = FirestoreTaskStateRepository()
    latest = await repository.find_latest_job_for_chat("chat-1")

    assert latest is not None
    assert latest.job_id == "job-latest"
