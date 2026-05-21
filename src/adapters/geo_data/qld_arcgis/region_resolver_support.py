"""Support helpers for the QLD ArcGIS region resolver."""
from __future__ import annotations

import logging
from typing import Any

import httpx

from src.domain.geo import Coordinate, OfficialRegion, RegionBoundary

logger = logging.getLogger(__name__)


def normalize_candidate_name(candidate_name: str) -> str:
    """Normalize a raw candidate region name into a compact lookup string."""
    return " ".join(str(candidate_name or "").strip().split())


def build_query_url(*, base_url: str, layer_id: str) -> str:
    """Build the ArcGIS region query endpoint and validate required settings."""
    normalized_base_url = str(base_url or "").rstrip("/")
    normalized_layer_id = str(layer_id or "").strip()
    if not normalized_base_url or not normalized_layer_id:
        raise ValueError("QLD ArcGIS region resolver settings are incomplete")
    return f"{normalized_base_url}/{normalized_layer_id}/query"


def build_where_clauses(candidate_name: str) -> tuple[str, str, str]:
    """Build the ordered ArcGIS lookup clauses for one candidate region name."""
    escaped_name = candidate_name.replace("'", "''")
    upper_name = escaped_name.upper()
    return (
        f"locality = '{escaped_name}'",
        f"locality LIKE '{escaped_name}%'",
        f"UPPER(locality) LIKE '{upper_name}%'",
    )


async def query_locality_features(
    *,
    client: httpx.AsyncClient,
    query_url: str,
    candidate_name: str,
) -> list[dict[str, Any]]:
    """Query ArcGIS locality features using the ordered fallback search clauses."""
    upper_name = candidate_name.upper()
    for where in build_where_clauses(candidate_name):
        response = await client.get(
            query_url,
            params={
                "f": "json",
                "where": where,
                "outFields": "loc_code,locality,lga,adminareaname",
                "returnGeometry": "true",
                "outSR": "4326",
            },
        )
        response.raise_for_status()
        payload = response.json()
        features = payload.get("features") if isinstance(payload, dict) else None
        if isinstance(features, list) and features:
            exact = [
                item
                for item in features
                if str((item.get("attributes") or {}).get("locality") or "").strip().upper() == upper_name
            ]
            return exact or features

        logger.warning(
            "qld_arcgis_region_query_empty_result",
            extra={
                "candidate_name": candidate_name,
                "where": where,
                "payload_keys": sorted(payload.keys()) if isinstance(payload, dict) else [],
            },
        )
    return []


def map_official_regions(*, features: list[dict[str, Any]], normalized_candidate_name: str) -> list[OfficialRegion]:
    """Map ArcGIS locality features into deduplicated domain official regions."""
    regions: list[OfficialRegion] = []
    for feature in features:
        attributes = feature.get("attributes") if isinstance(feature, dict) else None
        geometry = feature.get("geometry") if isinstance(feature, dict) else None
        if not isinstance(attributes, dict) or not isinstance(geometry, dict):
            continue

        locality = str(attributes.get("locality") or normalized_candidate_name).strip()
        loc_code = str(attributes.get("loc_code") or locality).strip()
        regions.append(
            OfficialRegion(
                region_id=loc_code or locality,
                official_name=locality,
                state="QLD",
                boundary=map_boundary(geometry),
                source="qld_arcgis_locality_boundaries",
            )
        )

    deduped: dict[str, OfficialRegion] = {}
    for region in regions:
        deduped[region.official_name.upper()] = region
    return list(deduped.values())


def map_boundary(geometry: dict[str, Any]) -> RegionBoundary:
    """Map ArcGIS polygon geometry into the domain region-boundary contract."""
    rings = geometry.get("rings")
    if not isinstance(rings, list) or not rings:
        raise ValueError("qld_arcgis_region_geometry_missing_rings")

    mapped_rings: list[list[Coordinate]] = []
    for ring in rings:
        if not isinstance(ring, list) or not ring:
            continue
        mapped_rings.append(
            [
                Coordinate(longitude=float(point[0]), latitude=float(point[1]))
                for point in ring
                if isinstance(point, list) and len(point) >= 2
            ]
        )

    if not mapped_rings:
        raise ValueError("qld_arcgis_region_geometry_invalid")

    return RegionBoundary(
        geometry_type="polygon",
        rings=mapped_rings,
        source_crs="EPSG:4326",
    )
