import pytest

from src.adapters.geo_data.qld_arcgis.region_resolver import QldArcgisRegionResolver
from src.adapters.geo_data.qld_arcgis.region_resolver_support import build_where_clauses, normalize_candidate_name


class _Settings:
    qld_arcgis_base_url = "https://example.test/MapServer"
    qld_region_layer_id = "19"


class _Response:
    def __init__(self, payload=None) -> None:
        self._payload = payload or {
            "features": [
                {
                    "attributes": {
                        "loc_code": "LOC123",
                        "locality": "Carrara",
                        "lga": "Gold Coast",
                    },
                    "geometry": {
                        "rings": [
                            [
                                [153.36, -28.01],
                                [153.37, -28.01],
                                [153.37, -28.02],
                            ]
                        ]
                    },
                }
            ]
        }

    def raise_for_status(self) -> None:
        return None

    def json(self):
        return self._payload


class _AsyncClient:
    responses = [_Response()]

    def __init__(self, *args, **kwargs) -> None:
        self.requested_urls = []
        self.requested_params = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def get(self, url: str, params=None):
        self.requested_urls.append(url)
        self.requested_params.append(params)
        return self.responses.pop(0)


@pytest.mark.asyncio
async def test_region_resolver_maps_official_region(monkeypatch):
    _AsyncClient.responses = [_Response()]
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.region_resolver.httpx.AsyncClient", _AsyncClient)
    resolver = QldArcgisRegionResolver(settings=_Settings())

    regions = await resolver.resolve("Carrara")

    assert len(regions) == 1
    assert regions[0].official_name == "Carrara"
    assert regions[0].region_id == "LOC123"
    assert regions[0].boundary.source_crs == "EPSG:4326"


@pytest.mark.asyncio
async def test_region_resolver_uses_fallback_query_when_first_query_has_no_features(monkeypatch):
    _AsyncClient.responses = [
        _Response({"error": {"message": "query issue"}}),
        _Response(),
    ]
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.region_resolver.httpx.AsyncClient", _AsyncClient)
    resolver = QldArcgisRegionResolver(settings=_Settings())

    regions = await resolver.resolve("Carrara")

    assert len(regions) == 1


def test_region_resolver_support_normalizes_names_and_builds_ordered_where_clauses() -> None:
    normalized = normalize_candidate_name("  Carrara   ")
    where_clauses = build_where_clauses("Carrara")

    assert normalized == "Carrara"
    assert where_clauses == (
        "locality = 'Carrara'",
        "locality LIKE 'Carrara%'",
        "UPPER(locality) LIKE 'CARRARA%'",
    )
