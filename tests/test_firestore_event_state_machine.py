from datetime import datetime, timedelta, timezone

from src.adapters.database.firestore.event_state_machine import (
    EVENT_STATE_COMPLETED,
    EVENT_STATE_PROCESSING,
    START_DECISION_ALREADY_COMPLETED,
    START_DECISION_ALREADY_PROCESSING,
    START_DECISION_STARTED,
    start_normalized_event_processing,
)
from src.adapters.database.firestore.event_state_machine_start_support import (
    build_retry_start_payload,
    build_start_payload,
)


class _Conflict409(Exception):
    def __init__(self) -> None:
        super().__init__("409 Document already exists")
        self.code = 409


class _Snapshot:
    def __init__(self, data: dict):
        self._data = data

    def to_dict(self) -> dict:
        return dict(self._data)


class _DocRef:
    def __init__(self, *, create_exception=None, state=None) -> None:
        self.create_exception = create_exception
        self.state = state or {}
        self.created_payload = None

    def create(self, payload: dict) -> None:
        if self.create_exception is not None:
            raise self.create_exception
        self.created_payload = dict(payload)
        self.state = dict(payload)

    def get(self, transaction=None):
        return _Snapshot(self.state)

    def set(self, payload: dict, merge: bool = True) -> None:
        if merge:
            self.state.update(payload)
        else:
            self.state = dict(payload)


class _Collection:
    def __init__(self, doc_ref: _DocRef) -> None:
        self._doc_ref = doc_ref

    def document(self, _doc_id: str) -> _DocRef:
        return self._doc_ref


class _Client:
    def __init__(self, doc_ref: _DocRef) -> None:
        self._doc_ref = doc_ref

    def collection(self, _name: str) -> _Collection:
        return _Collection(self._doc_ref)


def test_start_processing_creates_marker_and_starts(monkeypatch):
    doc_ref = _DocRef()
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.require_client_for_write",
        lambda: _Client(doc_ref),
    )
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.safe_execute",
        lambda func, *args, **kwargs: func(*args, **kwargs),
    )

    result = start_normalized_event_processing(
        update_key="telegram:evt-1",
        channel="telegram",
        conversation_identity="chat-1",
        event_identity="evt-1",
    )

    assert result.decision == START_DECISION_STARTED
    assert result.should_process is True
    assert doc_ref.created_payload is not None


def test_start_processing_conflict_409_is_treated_as_already_processing(monkeypatch):
    now = datetime.now(timezone.utc)
    doc_ref = _DocRef(
        create_exception=_Conflict409(),
        state={
            "status": EVENT_STATE_PROCESSING,
            "attempt_count": 1,
            "processing_expires_at": now + timedelta(seconds=60),
        },
    )
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.require_client_for_write",
        lambda: _Client(doc_ref),
    )
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.safe_execute",
        lambda func, *args, **kwargs: func(*args, **kwargs),
    )

    result = start_normalized_event_processing(
        update_key="telegram:evt-1",
        channel="telegram",
        conversation_identity="chat-1",
        event_identity="evt-1",
    )

    assert result.decision == START_DECISION_ALREADY_PROCESSING
    assert result.should_process is False


def test_start_processing_conflict_409_is_treated_as_already_completed(monkeypatch):
    doc_ref = _DocRef(
        create_exception=_Conflict409(),
        state={
            "status": EVENT_STATE_COMPLETED,
            "attempt_count": 1,
        },
    )
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.require_client_for_write",
        lambda: _Client(doc_ref),
    )
    monkeypatch.setattr(
        "src.adapters.database.firestore.event_state_machine.safe_execute",
        lambda func, *args, **kwargs: func(*args, **kwargs),
    )

    result = start_normalized_event_processing(
        update_key="telegram:evt-1",
        channel="telegram",
        conversation_identity="chat-1",
        event_identity="evt-1",
    )

    assert result.decision == START_DECISION_ALREADY_COMPLETED
    assert result.should_process is False


def test_start_support_payload_builders_preserve_state_machine_contract() -> None:
    now = datetime.now(timezone.utc)

    first_payload = build_start_payload(
        now=now,
        channel="telegram",
        conversation_identity="chat-1",
        event_identity="evt-1",
        source="pubsub",
        owner="worker-1",
        attempt_count=1,
        owner_token="token-1",
    )
    retry_payload = build_retry_start_payload(
        now=now,
        channel="telegram",
        conversation_identity="chat-1",
        event_identity="evt-1",
        source="pubsub",
        owner="worker-1",
        attempt_count=2,
        owner_token="token-2",
    )

    assert first_payload["attempt_count"] == 1
    assert first_payload["first_received_at"] == now
    assert retry_payload["attempt_count"] == 2
    assert "first_received_at" not in retry_payload
    assert retry_payload["processing_owner_token"] == "token-2"
