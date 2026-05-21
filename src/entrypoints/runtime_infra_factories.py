"""Factory helpers for environment-sensitive runtime infrastructure."""
from __future__ import annotations

from src.adapters.database.firestore.firestore_client_factory import get_firestore_client
from src.adapters.persistence.firestore import FirestoreRegionChunkMapRepository, FirestoreTaskStateRepository
from src.adapters.persistence.inmemory import InMemoryRegionChunkMapRepository, InMemoryTaskStateRepository
from src.services.rate_limit import create_rate_limiter


def is_test_environment(settings) -> bool:
    """Return True when runtime wiring should prefer test-safe implementations."""
    return str(getattr(settings, "environment", "")).strip().lower() == "test"


def build_task_repository(*, settings):
    """Build the active task repository implementation."""
    if is_test_environment(settings) or get_firestore_client() is None:
        return InMemoryTaskStateRepository()
    return FirestoreTaskStateRepository()


def build_region_chunk_map_repository(*, settings):
    """Build the persistent region chunk map repository implementation."""
    if is_test_environment(settings) or get_firestore_client() is None:
        return InMemoryRegionChunkMapRepository()
    return FirestoreRegionChunkMapRepository()


def build_ingress_rate_limiter(*, settings):
    """Build the per-source ingress limiter."""
    if is_test_environment(settings):
        return create_rate_limiter(
            settings,
            max_events=settings.ingress_rate_limit_max_events,
            window_seconds=settings.ingress_rate_limit_window_seconds,
            collection_name=settings.ingress_rate_limit_collection,
            backend_override="inmemory",
        )
    return create_rate_limiter(
        settings,
        max_events=settings.ingress_rate_limit_max_events,
        window_seconds=settings.ingress_rate_limit_window_seconds,
        collection_name=settings.ingress_rate_limit_collection,
    )


def build_ingress_global_safety_limiter(*, settings):
    """Build the global ingress safety limiter."""
    collection_name = f"{settings.ingress_rate_limit_collection}_global"
    if is_test_environment(settings):
        return create_rate_limiter(
            settings,
            max_events=settings.ingress_global_safety_cap_max_events,
            window_seconds=settings.ingress_rate_limit_window_seconds,
            collection_name=collection_name,
            backend_override="inmemory",
        )
    return create_rate_limiter(
        settings,
        max_events=settings.ingress_global_safety_cap_max_events,
        window_seconds=settings.ingress_rate_limit_window_seconds,
        collection_name=collection_name,
    )
