"""Rate limiter composition root + fail-mode policy."""
from __future__ import annotations

from src.adapters.database.firestore.storage_primitives import get_firestore_client, run_in_transaction_with_client
from ...settings import Settings
from .contracts import RateLimiter
from .factory_support import FailModeRateLimiter, UnavailableRateLimiter
from .firestore_rate_limiter import FirestoreRateLimiter
from .inmemory_rate_limiter import InMemoryRateLimiter


def create_rate_limiter(
    settings: Settings,
    *,
    max_events: int | None = None,
    window_seconds: int | None = None,
    collection_name: str | None = None,
    backend_override: str | None = None,
) -> RateLimiter:
    resolved_max_events = int(max_events if max_events is not None else settings.rate_limit_max_events)
    resolved_window_seconds = int(window_seconds if window_seconds is not None else settings.rate_limit_window_seconds)
    resolved_collection_name = collection_name or settings.rate_limit_collection

    if backend_override is not None:
        backend = backend_override.strip().lower()
    elif not settings.enable_distributed_rate_limit:
        backend = "inmemory"
    else:
        backend = (settings.rate_limit_backend or "firestore").strip().lower()

    if backend == "firestore":
        firestore_client = get_firestore_client()
        if firestore_client is None:
            limiter: RateLimiter = UnavailableRateLimiter("Firestore rate limiter backend is unavailable")
        else:
            limiter = FirestoreRateLimiter(
                firestore_client=firestore_client,
                max_events=resolved_max_events,
                window_seconds=resolved_window_seconds,
                collection_name=resolved_collection_name,
                transaction_runner=run_in_transaction_with_client,
            )
    elif backend == "inmemory":
        limiter = InMemoryRateLimiter(
            max_events=resolved_max_events,
            window_seconds=resolved_window_seconds,
        )
    else:
        raise ValueError("Unsupported rate limit backend. Expected one of: firestore, inmemory")

    return FailModeRateLimiter(limiter=limiter, fail_mode=settings.rate_limit_fail_mode)
