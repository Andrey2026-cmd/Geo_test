"""Public runtime accessors for entrypoint wiring."""
from __future__ import annotations

from src.entrypoints.runtime_container import runtime_container
from src.services.geo_processing.ingress_orchestrator import GeoIngressOrchestrator


def geo_ingress_orchestrator(settings) -> GeoIngressOrchestrator:
    """Return the active Geo-AI ingress orchestrator."""
    return runtime_container(settings).get_geo_ingress_orchestrator()


def ingress_rate_limiter(settings):
    """Return the per-source ingress limiter."""
    return runtime_container(settings).get_ingress_rate_limiter()


def ingress_global_safety_limiter(settings):
    """Return the global ingress safety limiter."""
    return runtime_container(settings).get_ingress_global_safety_limiter()
