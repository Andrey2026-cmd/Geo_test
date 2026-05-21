"""Support helpers for structured JSON logging."""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

_RESERVED_RECORD_FIELDS = set(logging.makeLogRecord({}).__dict__.keys())
_MANAGED_STRUCTURED_HANDLER_FLAG = "_soulfabrica_managed_structured_handler"


class CloudJsonFormatter(logging.Formatter):
    """Serialize log records into one-line JSON objects for Cloud Logging."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "message": record.getMessage(),
            "severity": record.levelname,
            "logger": record.name,
            "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
        }

        for key, value in record.__dict__.items():
            if key in _RESERVED_RECORD_FIELDS:
                continue
            payload[key] = value

        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False, default=str, separators=(",", ":"))


def find_managed_structured_handler(root_logger: logging.Logger) -> logging.Handler | None:
    """Return the managed structured stdout handler when it already exists."""
    for handler in root_logger.handlers:
        if bool(getattr(handler, _MANAGED_STRUCTURED_HANDLER_FLAG, False)):
            return handler
    return None


def build_managed_structured_handler(level: int) -> logging.Handler:
    """Build the managed structured stdout handler for root logging."""
    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setLevel(level)
    handler.setFormatter(CloudJsonFormatter())
    setattr(handler, _MANAGED_STRUCTURED_HANDLER_FLAG, True)
    return handler
