"""Generic Firestore document primitives for GeoProperty runtime."""
from __future__ import annotations

from typing import Any

try:  # pragma: no cover - optional dependency at runtime
    from google.api_core.exceptions import AlreadyExists
except ImportError:  # pragma: no cover - fallback for local dev
    class AlreadyExists(Exception):
        """Fallback exception when google.api_core is unavailable."""

        pass

from .firestore_client_factory import (
    get_firestore_client,
    require_client_for_write,
    run_in_transaction,
    run_in_transaction_with_client,
    safe_execute,
)


def get_document(collection: str, doc_id: str) -> dict[str, Any] | None:
    """Load a Firestore document by collection and ID."""
    client = get_firestore_client()
    if not client:
        return None
    snapshot = safe_execute(client.collection(collection).document(doc_id).get)
    if snapshot and getattr(snapshot, "exists", False):
        return snapshot.to_dict() or {}
    return None


def patch_document(collection: str, doc_id: str, payload: dict[str, Any]) -> None:
    """Apply a partial document patch using merge semantics."""
    doc_ref = require_client_for_write().collection(collection).document(doc_id)
    safe_execute(doc_ref.set, payload, merge=True)


def explicit_replace_document(collection: str, doc_id: str, payload: dict[str, Any]) -> None:
    """Replace a whole document intentionally."""
    doc_ref = require_client_for_write().collection(collection).document(doc_id)
    safe_execute(doc_ref.set, payload, merge=False)


def create_document(collection: str, doc_id: str, payload: dict[str, Any]) -> bool:
    """Create a document once and return False when it already exists."""
    doc_ref = require_client_for_write().collection(collection).document(doc_id)
    try:
        safe_execute(doc_ref.create, payload)
        return True
    except AlreadyExists:
        return False


__all__ = [
    "AlreadyExists",
    "create_document",
    "explicit_replace_document",
    "get_document",
    "get_firestore_client",
    "patch_document",
    "require_client_for_write",
    "run_in_transaction",
    "run_in_transaction_with_client",
    "safe_execute",
]
