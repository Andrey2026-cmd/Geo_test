from src.entrypoints.pubsub_pipeline import process_pubsub_normalized_event
from src.entrypoints.idempotency_policies import normalize_idempotency_key_parts


def test_normalize_idempotency_key_parts_makes_event_identity_firestore_safe():
    channel, event_identity = normalize_idempotency_key_parts("telegram", "538397561/562")

    assert channel == "telegram"
    assert event_identity == "538397561_562"


async def _unexpected_handler(_payload: dict):
    raise AssertionError("duplicate deliveries must not invoke the message handler")


def test_pipeline_duplicate_completed_skips_handler(monkeypatch):
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.start_normalized_event_processing",
        lambda **_kwargs: type(
            "S",
            (),
            {
                "decision": "already_completed",
                "should_process": False,
                "status": "completed",
                "attempt_count": 1,
                "owner_token": None,
            },
        )(),
    )

    import asyncio

    outcome = asyncio.run(
        process_pubsub_normalized_event(
            normalized={"channel": "telegram", "event_identity": "evt-1"},
            handle_message=_unexpected_handler,
        )
    )

    assert outcome.kind == "duplicate_skipped"
    assert outcome.pipeline_status == "success"


def test_pipeline_duplicate_in_progress_skips_handler(monkeypatch):
    monkeypatch.setattr(
        "src.entrypoints.pubsub_pipeline.start_normalized_event_processing",
        lambda **_kwargs: type(
            "S",
            (),
            {
                "decision": "already_processing",
                "should_process": False,
                "status": "processing",
                "attempt_count": 1,
                "owner_token": None,
            },
        )(),
    )

    import asyncio

    outcome = asyncio.run(
        process_pubsub_normalized_event(
            normalized={"channel": "telegram", "event_identity": "evt-1"},
            handle_message=_unexpected_handler,
        )
    )

    assert outcome.kind == "already_processing"
    assert outcome.pipeline_status == "partial"
