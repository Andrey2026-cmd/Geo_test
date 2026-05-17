"""Composition root helpers for GeoProperty runtime service wiring."""
from __future__ import annotations

from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator
from src.services.rate_limit import create_rate_limiter

_CONTAINER_ATTR = "_runtime_container"


class RuntimeContainer:
    """Runtime-scoped dependency container with explicit lazy lifecycle."""

    def __init__(self, settings):
        self.settings = settings
        self._geo_ingress_orchestrator: GeoIngressOrchestrator | None = None
        self._ingress_rate_limiter = None
        self._ingress_global_rate_limiter = None

    def _is_test_environment(self) -> bool:
        return str(getattr(self.settings, "environment", "")).strip().lower() == "test"

    def get_geo_ingress_orchestrator(self) -> GeoIngressOrchestrator:
        """Return the active Geo-AI ingress orchestrator."""
        if self._geo_ingress_orchestrator is None:
            self._geo_ingress_orchestrator = GeoIngressOrchestrator(settings=self.settings)
        return self._geo_ingress_orchestrator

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
