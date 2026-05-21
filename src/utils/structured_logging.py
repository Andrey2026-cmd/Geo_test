"""Centralized structured logging configuration for Cloud Logging compatibility."""
from __future__ import annotations

import logging
from .structured_logging_support import CloudJsonFormatter, build_managed_structured_handler, find_managed_structured_handler


def configure_structured_logging(level: int) -> None:
    """
    Configure root logger to emit JSON logs preserving ``extra`` fields.

    This configuration is additive and idempotent:
    - existing handlers are preserved;
    - only one managed structured stdout handler is maintained;
    - repeated calls update the managed handler instead of duplicating it.
    """
    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    handler = find_managed_structured_handler(root_logger)
    if handler is None:
        handler = build_managed_structured_handler(level)
        root_logger.addHandler(handler)
        return

    handler.setLevel(level)
    if not isinstance(handler.formatter, CloudJsonFormatter):
        handler.setFormatter(CloudJsonFormatter())
