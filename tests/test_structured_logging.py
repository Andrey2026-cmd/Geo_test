from __future__ import annotations

import json
import logging

from src.utils.structured_logging import CloudJsonFormatter, configure_structured_logging
from src.utils.structured_logging_support import find_managed_structured_handler


def test_cloud_json_formatter_serializes_extra_fields() -> None:
    formatter = CloudJsonFormatter()
    record = logging.getLogger("test").makeRecord(
        "test",
        logging.INFO,
        __file__,
        1,
        "HELLO",
        args=(),
        exc_info=None,
        extra={"job_id": "geo-1", "top_level_key_count": 2},
    )

    payload = json.loads(formatter.format(record))

    assert payload["message"] == "HELLO"
    assert payload["severity"] == "INFO"
    assert payload["logger"] == "test"
    assert payload["job_id"] == "geo-1"
    assert payload["top_level_key_count"] == 2


def test_configure_structured_logging_is_additive_and_idempotent() -> None:
    root = logging.getLogger()
    previous_handlers = list(root.handlers)
    previous_level = root.level
    try:
        root.handlers[:] = []
        configure_structured_logging(logging.INFO)
        first_handler = find_managed_structured_handler(root)
        assert first_handler is not None

        configure_structured_logging(logging.ERROR)
        second_handler = find_managed_structured_handler(root)
        assert second_handler is first_handler
        assert second_handler.level == logging.ERROR
        assert isinstance(second_handler.formatter, CloudJsonFormatter)
        assert len(root.handlers) == 1
    finally:
        root.handlers[:] = previous_handlers
        root.setLevel(previous_level)
