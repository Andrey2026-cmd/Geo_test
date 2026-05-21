"""Logging filter and root-policy helpers for centralized redaction."""
from __future__ import annotations

import logging
from typing import Any

from src.utils.redaction_support import redact, redact_structure

LOG_RECORD_RESERVED_KEYS = set(logging.makeLogRecord({}).__dict__.keys())
REDACTION_MARKER_ATTR = "_redaction_policy_applied"
REDACTION_FACTORY_MARKER_ATTR = "_redaction_policy_factory_wrapped"


class RedactingLogFilter(logging.Filter):
    """Logging filter that enforces centralized redaction on log records."""

    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401
        apply_redaction_to_record(record)
        return True


def install_redaction_logging_policy() -> None:
    """Install centralized redaction filter on root logger handlers."""
    install_log_record_factory()

    root_logger = logging.getLogger()
    ensure_filter_attached(root_logger)
    for handler in root_logger.handlers:
        ensure_filter_attached(handler)


def apply_redaction_to_record(record: logging.LogRecord) -> None:
    """Mutate one log record in place so all unsafe values are redacted."""
    if getattr(record, REDACTION_MARKER_ATTR, False):
        return

    record.msg = redact(record.msg)
    if record.args:
        if isinstance(record.args, tuple):
            record.args = tuple(redact_structure(arg) for arg in record.args)
        elif isinstance(record.args, dict):
            record.args = {key: redact_structure(value, key_hint=str(key)) for key, value in record.args.items()}
        else:
            record.args = redact_structure(record.args)

    for key, value in list(record.__dict__.items()):
        if key in LOG_RECORD_RESERVED_KEYS:
            continue
        record.__dict__[key] = redact_structure(value, key_hint=key)

    if record.exc_info:
        exc_type, exc, _tb = record.exc_info
        if exc is not None:
            redacted_exc = Exception(redact(exc))
            record.exc_info = (exc_type, redacted_exc, None)

    setattr(record, REDACTION_MARKER_ATTR, True)


def install_log_record_factory() -> None:
    """Wrap the active log-record factory once so created records are redacted."""
    current_factory = logging.getLogRecordFactory()
    if getattr(current_factory, REDACTION_FACTORY_MARKER_ATTR, False):
        return

    def redacting_factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        record = current_factory(*args, **kwargs)
        apply_redaction_to_record(record)
        return record

    setattr(redacting_factory, REDACTION_FACTORY_MARKER_ATTR, True)
    logging.setLogRecordFactory(redacting_factory)


def ensure_filter_attached(target: logging.Filterer) -> None:
    """Attach one redaction filter to one logger or handler when missing."""
    has_filter = any(isinstance(item, RedactingLogFilter) for item in target.filters)
    if not has_filter:
        target.addFilter(RedactingLogFilter())
