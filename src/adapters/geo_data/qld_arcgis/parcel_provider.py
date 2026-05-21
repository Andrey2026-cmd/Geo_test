"""Queensland cadastral parcel provider backed by ArcGIS."""
from __future__ import annotations

import logging
from typing import Any

import httpx

from src.domain.contracts.geo_ports import ParcelProviderPort
from src.domain.geo import CadastralParcel, OfficialRegion, ParcelLookupMatch
from src.adapters.geo_data.qld_arcgis.parcel_provider_support import (
    PARCEL_OUT_FIELDS,
    build_address_text,
    build_global_lookup_where_clauses,
    build_locality_where_clauses,
    build_region_name,
    extract_payload_features,
    map_parcel_geometry,
)

logger = logging.getLogger(__name__)


class QldArcgisParcelProvider(ParcelProviderPort):
    """Fetch cadastral parcels for an official region."""

    def __init__(self, *, settings, timeout_s: float = 30.0, page_size: int = 500) -> None:
        self._settings = settings
        self._timeout_s = timeout_s
        self._page_size = page_size

    async def fetch_parcels(self, region: OfficialRegion) -> list[CadastralParcel]:
        """Fetch parcels using the official locality name as the current Quork 1 selector."""
        base_url = str(self._settings.qld_arcgis_base_url or "").rstrip("/")
        layer_id = str(self._settings.qld_parcel_layer_id or "").strip()
        if not base_url or not layer_id:
            raise ValueError("QLD ArcGIS parcel provider settings are incomplete")

        query_url = f"{base_url}/{layer_id}/query"
        all_features: list[dict[str, Any]] = []

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            for where_clause in build_locality_where_clauses(region.official_name):
                clause_features: list[dict[str, Any]] = []
                offset = 0
                while True:
                    response = await client.get(
                        query_url,
                        params={
                            "f": "json",
                            "where": where_clause,
                            "outFields": PARCEL_OUT_FIELDS,
                            "returnGeometry": "true",
                            "outSR": "4326",
                            "resultOffset": str(offset),
                            "resultRecordCount": str(self._page_size),
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    features = extract_payload_features(payload)
                    if not features:
                        logger.info(
                            "qld_arcgis_parcel_query_result",
                            extra={
                                "region_name": region.official_name,
                                "where_clause": where_clause,
                                "feature_count": len(clause_features),
                            },
                        )
                        break
                    clause_features.extend(features)
                    if not payload.get("exceededTransferLimit"):
                        logger.info(
                            "qld_arcgis_parcel_query_result",
                            extra={
                                "region_name": region.official_name,
                                "where_clause": where_clause,
                                "feature_count": len(clause_features),
                            },
                        )
                        break
                    offset += len(features)
                if clause_features:
                    all_features = clause_features
                    break

        parcels = self._map_region_parcels(all_features=all_features, region=region)

        logger.info(
            "qld_arcgis_parcel_fetch_completed",
            extra={"region_name": region.official_name, "parcel_count": len(parcels)},
        )
        return parcels

    async def lookup_parcels(self, query: str) -> list[ParcelLookupMatch]:
        """Find parcels across Queensland by parcel id, lot/plan, or address-like query."""
        features = await self._query_features(where_clauses=build_global_lookup_where_clauses(query))
        matches = self._map_lookup_matches(features)
        logger.info(
            "qld_arcgis_parcel_lookup_completed",
            extra={"query": query, "match_count": len(matches)},
        )
        return matches

    async def get_parcel_by_id(self, parcel_id: str) -> ParcelLookupMatch | None:
        """Load one parcel globally by exact ArcGIS object id or fallback parcel identifier."""
        normalized = str(parcel_id or "").strip()
        if not normalized:
            return None
        clauses = [f"objectid = {int(normalized)}"] if normalized.isdigit() else []
        upper_normalized = normalized.upper().replace("'", "''")
        clauses.append(f"UPPER(lotplan) = '{upper_normalized}'")
        matches = self._map_lookup_matches(await self._query_features(where_clauses=tuple(clauses)))
        for match in matches:
            if match.parcel.parcel_id == normalized:
                return match
        return matches[0] if matches else None

    async def _query_features(self, *, where_clauses: tuple[str, ...]) -> list[dict[str, Any]]:
        """Run ordered ArcGIS where-clauses until one returns features."""
        base_url = str(self._settings.qld_arcgis_base_url or "").rstrip("/")
        layer_id = str(self._settings.qld_parcel_layer_id or "").strip()
        if not base_url or not layer_id:
            raise ValueError("QLD ArcGIS parcel provider settings are incomplete")
        query_url = f"{base_url}/{layer_id}/query"
        if not where_clauses:
            return []

        async with httpx.AsyncClient(timeout=self._timeout_s) as client:
            for where_clause in where_clauses:
                clause_features: list[dict[str, Any]] = []
                offset = 0
                while True:
                    response = await client.get(
                        query_url,
                        params={
                            "f": "json",
                            "where": where_clause,
                            "outFields": PARCEL_OUT_FIELDS,
                            "returnGeometry": "true",
                            "outSR": "4326",
                            "resultOffset": str(offset),
                            "resultRecordCount": str(self._page_size),
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    features = extract_payload_features(payload)
                    if not features:
                        break
                    clause_features.extend(features)
                    if not payload.get("exceededTransferLimit"):
                        break
                    offset += len(features)
                if clause_features:
                    return clause_features
        return []

    def _map_region_parcels(
        self,
        *,
        all_features: list[dict[str, Any]],
        region: OfficialRegion,
    ) -> list[CadastralParcel]:
        """Map ArcGIS features into region-scoped cadastral parcels."""
        parcels: list[CadastralParcel] = []
        for feature in all_features:
            attributes = feature.get("attributes") if isinstance(feature, dict) else None
            geometry = feature.get("geometry") if isinstance(feature, dict) else None
            if not isinstance(attributes, dict) or not isinstance(geometry, dict):
                continue
            parcel_geometry = map_parcel_geometry(geometry)
            lotplan = str(attributes.get("lotplan") or "").strip() or None
            parcel_id = str(attributes.get("objectid") or lotplan or "").strip()
            if not parcel_id:
                continue
            parcels.append(
                CadastralParcel(
                    parcel_id=parcel_id,
                    lot_plan=lotplan,
                    address_text=build_address_text(attributes),
                    region_id=region.region_id,
                    geometry=parcel_geometry,
                    source="qld_arcgis_cadastral_parcels",
                )
            )
        return parcels

    def _map_lookup_matches(self, all_features: list[dict[str, Any]]) -> list[ParcelLookupMatch]:
        """Map ArcGIS features into global parcel lookup matches with locality names."""
        matches: list[ParcelLookupMatch] = []
        for feature in all_features:
            attributes = feature.get("attributes") if isinstance(feature, dict) else None
            geometry = feature.get("geometry") if isinstance(feature, dict) else None
            if not isinstance(attributes, dict) or not isinstance(geometry, dict):
                continue
            parcel_geometry = map_parcel_geometry(geometry)
            lotplan = str(attributes.get("lotplan") or "").strip() or None
            parcel_id = str(attributes.get("objectid") or lotplan or "").strip()
            region_name = build_region_name(attributes)
            if not parcel_id or not region_name:
                continue
            matches.append(
                ParcelLookupMatch(
                    parcel=CadastralParcel(
                        parcel_id=parcel_id,
                        lot_plan=lotplan,
                        address_text=build_address_text(attributes),
                        region_id=region_name,
                        geometry=parcel_geometry,
                        source="qld_arcgis_cadastral_lookup",
                    ),
                    region_name=region_name,
                )
            )
        return matches
