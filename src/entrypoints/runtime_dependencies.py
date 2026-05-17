"""Composition root helpers for GeoProperty runtime service wiring."""
from __future__ import annotations

from src.adapters.database.firestore.firestore_client_factory import get_firestore_client
from src.adapters.messaging.telegram.telegram_messaging_adapter import TelegramMessagingAdapter
from src.adapters.persistence.firestore import FirestoreTaskStateRepository
from src.adapters.persistence.inmemory import InMemoryTaskStateRepository
from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator
from src.services.rate_limit import create_rate_limiter
from src.services.runtime.system_clock import SystemClock

_CONTAINER_ATTR = "_runtime_container"


class RuntimeContainer:
    """Runtime-scoped dependency container with explicit lazy lifecycle."""

    def __init__(self, settings):
        self.settings = settings
        self._geo_ingress_orchestrator: GeoIngressOrchestrator | None = None
        self._ingress_rate_limiter = None
        self._ingress_global_rate_limiter = None
        self._messaging_channel = None
        self._task_repository = None
        self._clock = None

    def _is_test_environment(self) -> bool:
        return str(getattr(self.settings, "environment", "")).strip().lower() == "test"

    def get_geo_ingress_orchestrator(self) -> GeoIngressOrchestrator:
        """Return the active Geo-AI ingress orchestrator."""
        if self._geo_ingress_orchestrator is None:
            self._geo_ingress_orchestrator = GeoIngressOrchestrator(
                settings=self.settings,
                messaging_channel=self.get_messaging_channel(),
                task_repository=self.get_task_repository(),
                clock=self.get_clock(),
            )
        return self._geo_ingress_orchestrator

    def get_messaging_channel(self):
        """Return the outbound Telegram messaging adapter."""
        if self._messaging_channel is None:
            self._messaging_channel = TelegramMessagingAdapter()
        return self._messaging_channel

    def get_task_repository(self):
        """Return the operational task state repository."""
        if self._task_repository is not None:
            return self._task_repository
        if self._is_test_environment() or get_firestore_client() is None:
            self._task_repository = InMemoryTaskStateRepository()
        else:
            self._task_repository = FirestoreTaskStateRepository()
        return self._task_repository

    def get_clock(self):
        """Return the runtime clock adapter."""
        if self._clock is None:
            self._clock = SystemClock()
        return self._clock

    def get_ingress_rate_limiter(self):
        """Return the per-source ingress limiter."""
        if self._is_test_environment():
            return create_rate_limiter(
                self.settings,
                max_events=self.settings.ingress_rate_limit_max_events,
                window_seconds=self.settings.ingress_rate_limit_window_seconds,
                collection_name=self.settings.ingress_rate_limit_collection,
                backend_override="inmemory",
            )
        if self._ingress_rate_limiter is None:
            self._ingress_rate_limiter = create_rate_limiter(
                self.settings,
                max_events=self.settings.ingress_rate_limit_max_events,
                window_seconds=self.settings.ingress_rate_limit_window_seconds,
                collection_name=self.settings.ingress_rate_limit_collection,
            )
        return self._ingress_rate_limiter

    def get_ingress_global_safety_limiter(self):
        """Return the global ingress safety limiter."""
        if self._is_test_environment():
            return create_rate_limiter(
                self.settings,
                max_events=self.settings.ingress_global_safety_cap_max_events,
                window_seconds=self.settings.ingress_rate_limit_window_seconds,
                collection_name=f"{self.settings.ingress_rate_limit_collection}_global",
                backend_override="inmemory",
            )
        if self._ingress_global_rate_limiter is None:
            self._ingress_global_rate_limiter = create_rate_limiter(
                self.settings,
                max_events=self.settings.ingress_global_safety_cap_max_events,
                window_seconds=self.settings.ingress_rate_limit_window_seconds,
                collection_name=f"{self.settings.ingress_rate_limit_collection}_global",
            )
        return self._ingress_global_rate_limiter


def runtime_container(settings) -> RuntimeContainer:
    """Return the runtime container cached on the loaded settings instance."""
    container = getattr(settings, _CONTAINER_ATTR, None)
    if container is None:
        container = RuntimeContainer(settings)
        setattr(settings, _CONTAINER_ATTR, container)
    return container


def geo_ingress_orchestrator(settings) -> GeoIngressOrchestrator:
    """Return the active Geo-AI ingress orchestrator."""
    return runtime_container(settings).get_geo_ingress_orchestrator()


def ingress_rate_limiter(settings):
    """Return the per-source ingress limiter."""
    return runtime_container(settings).get_ingress_rate_limiter()


def ingress_global_safety_limiter(settings):
    """Return the global ingress safety limiter."""
    return runtime_container(settings).get_ingress_global_safety_limiter()
