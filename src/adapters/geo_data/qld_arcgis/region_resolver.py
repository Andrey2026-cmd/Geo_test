"""Official Queensland locality resolver backed by ArcGIS."""
from __future__ import annotations

import httpx

from src.domain.contracts.geo_ports import RegionResolverPort
from src.domain.geo import OfficialRegion
from .region_resolver_support import build_query_url, map_official_regions, normalize_candidate_name, query_locality_features


class QldArcgisRegionResolver(RegionResolverPort):
    """Resolve official QLD localities using the configured ArcGIS layer."""

    def __init__(self, *, settings, timeout_s: float = 20.0) -> None:
        self._settings = settings
        self._timeout_s = timeout_s

    async def resolve(self, candidate_name: str) -> list[OfficialRegion]:
        """Resolve a suburb/locality name against the official QLD locality layer."""
        normalized = normalize_candidate_name(candidate_name)
        if not normalized:
            return []

        query_url = build_query_url(
            base_url=self._settings.qld_arcgis_base_url,
            layer_id=self._settings.qld_region_layer_id,
        )

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            features = await query_locality_features(
                client=client,
                query_url=query_url,
                candidate_name=normalized,
            )
        return map_official_regions(features=features, normalized_candidate_name=normalized)
