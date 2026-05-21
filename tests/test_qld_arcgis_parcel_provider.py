from types import SimpleNamespace

import pytest

from src.adapters.geo_data.qld_arcgis.parcel_provider import QldArcgisParcelProvider
from src.adapters.geo_data.qld_arcgis.parcel_provider_support import PARCEL_OUT_FIELDS, build_locality_where_clauses
from src.domain.geo import Coordinate, OfficialRegion, RegionBoundary


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    payloads: list[dict] = []
    calls: list[tuple[str, dict]] = []

    def __init__(self, *args, **kwargs) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str, params: dict) -> _FakeResponse:
        self.calls.append((url, params))
        return _FakeResponse(self.payloads.pop(0))


@pytest.mark.asyncio
async def test_fetch_parcels_maps_arcgis_payload_and_paginates(monkeypatch):
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.parcel_provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.payloads = [
        {
            "features": [
                {
                    "attributes": {
                        "objectid": 101,
                        "lotplan": "1RP100001",
                        "locality": "Merrimac",
                        "feat_name": "Riverwalk Drive",
                    },
                    "geometry": {
                        "rings": [[[153.36, -28.01], [153.361, -28.01], [153.361, -28.011]]]
                    },
                }
            ],
            "exceededTransferLimit": True,
        },
        {
            "features": [
                {
                    "attributes": {
                        "objectid": 102,
                        "lotplan": "2RP100001",
                        "locality": "Merrimac",
                    },
                    "geometry": {
                        "rings": [[[153.362, -28.012], [153.363, -28.012], [153.363, -28.013]]]
                    },
                }
            ],
            "exceededTransferLimit": False,
        },
    ]
    provider = QldArcgisParcelProvider(
        settings=SimpleNamespace(
            qld_arcgis_base_url="https://example.com/MapServer",
            qld_parcel_layer_id="4",
        ),
        page_size=1,
    )
    region = OfficialRegion(
        region_id="LOC999",
        official_name="Merrimac",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.36, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.02),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )

    parcels = await provider.fetch_parcels(region)

    assert len(parcels) == 2
    assert parcels[0].parcel_id == "101"
    assert parcels[0].lot_plan == "1RP100001"
    assert parcels[0].address_text == "Riverwalk Drive, Merrimac"
    assert parcels[0].region_id == "LOC999"
    assert parcels[0].geometry.centroid.longitude == pytest.approx(153.3605)
    assert parcels[0].geometry.centroid.latitude == pytest.approx(-28.0105)
    assert parcels[1].parcel_id == "102"
    assert parcels[1].address_text == "Lot/Plan 2RP100001, Merrimac"
    assert len(_FakeAsyncClient.calls) == 2
    assert _FakeAsyncClient.calls[0][1]["where"] == "locality = 'Merrimac'"
    assert _FakeAsyncClient.calls[0][1]["outFields"] == PARCEL_OUT_FIELDS
    assert _FakeAsyncClient.calls[0][1]["resultOffset"] == "0"
    assert _FakeAsyncClient.calls[1][1]["resultOffset"] == "1"


@pytest.mark.asyncio
async def test_fetch_parcels_falls_back_to_broader_locality_where_clause(monkeypatch):
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.parcel_provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.payloads = [
        {"features": []},
        {
            "features": [
                {
                    "attributes": {
                        "objectid": 201,
                        "lotplan": "3RP100001",
                        "locality": "Carrara",
                    },
                    "geometry": {
                        "rings": [[[153.36, -28.01], [153.361, -28.01], [153.361, -28.011]]]
                    },
                }
            ],
            "exceededTransferLimit": False,
        },
    ]
    provider = QldArcgisParcelProvider(
        settings=SimpleNamespace(
            qld_arcgis_base_url="https://example.com/MapServer",
            qld_parcel_layer_id="4",
        ),
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Carrara",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.36, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.02),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )

    parcels = await provider.fetch_parcels(region)

    assert len(parcels) == 1
    assert parcels[0].parcel_id == "201"
    assert len(_FakeAsyncClient.calls) == 2
    assert _FakeAsyncClient.calls[0][1]["where"] == build_locality_where_clauses("Carrara")[0]
    assert _FakeAsyncClient.calls[1][1]["where"] == build_locality_where_clauses("Carrara")[1]


@pytest.mark.asyncio
async def test_fetch_parcels_raises_on_arcgis_query_error_payload(monkeypatch):
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.parcel_provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.payloads = [
        {"error": {"code": 400, "message": "Failed to execute query.", "details": []}},
    ]
    provider = QldArcgisParcelProvider(
        settings=SimpleNamespace(
            qld_arcgis_base_url="https://example.com/MapServer",
            qld_parcel_layer_id="4",
        ),
    )
    region = OfficialRegion(
        region_id="LOC123",
        official_name="Carrara",
        state="QLD",
        boundary=RegionBoundary(
            geometry_type="polygon",
            rings=[[
                Coordinate(longitude=153.36, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.01),
                Coordinate(longitude=153.37, latitude=-28.02),
            ]],
            source_crs="EPSG:4326",
        ),
        source="test",
    )

    with pytest.raises(ValueError, match="qld_arcgis_parcel_query_failed"):
        await provider.fetch_parcels(region)


@pytest.mark.asyncio
async def test_lookup_parcels_returns_global_matches_by_address(monkeypatch):
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.parcel_provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.payloads = [
        {
            "features": [
                {
                    "attributes": {
                        "objectid": 301,
                        "lotplan": "10RP200001",
                        "locality": "Carrara",
                        "feat_name": "Riverwalk Drive",
                    },
                    "geometry": {
                        "rings": [[[153.36, -28.01], [153.361, -28.01], [153.361, -28.011]]]
                    },
                }
            ],
            "exceededTransferLimit": False,
        },
    ]
    provider = QldArcgisParcelProvider(
        settings=SimpleNamespace(
            qld_arcgis_base_url="https://example.com/MapServer",
            qld_parcel_layer_id="4",
        ),
    )

    matches = await provider.lookup_parcels("12 Riverwalk Drive")

    assert len(matches) == 1
    assert matches[0].parcel.parcel_id == "301"
    assert matches[0].parcel.address_text == "Riverwalk Drive, Carrara"
    assert matches[0].region_name == "Carrara"
    assert "lotplan" in _FakeAsyncClient.calls[0][1]["where"] or "feat_name" in _FakeAsyncClient.calls[0][1]["where"]


@pytest.mark.asyncio
async def test_get_parcel_by_id_returns_exact_global_match(monkeypatch):
    monkeypatch.setattr("src.adapters.geo_data.qld_arcgis.parcel_provider.httpx.AsyncClient", _FakeAsyncClient)
    _FakeAsyncClient.calls = []
    _FakeAsyncClient.payloads = [
        {
            "features": [
                {
                    "attributes": {
                        "objectid": 401,
                        "lotplan": "11RP200001",
                        "locality": "Merrimac",
                    },
                    "geometry": {
                        "rings": [[[153.36, -28.01], [153.361, -28.01], [153.361, -28.011]]]
                    },
                }
            ],
            "exceededTransferLimit": False,
        },
    ]
    provider = QldArcgisParcelProvider(
        settings=SimpleNamespace(
            qld_arcgis_base_url="https://example.com/MapServer",
            qld_parcel_layer_id="4",
        ),
    )

    match = await provider.get_parcel_by_id("401")

    assert match is not None
    assert match.parcel.parcel_id == "401"
    assert match.region_name == "Merrimac"
    assert _FakeAsyncClient.calls[0][1]["where"] == "objectid = 401"


def test_locality_where_clauses_avoid_upper_function_expressions() -> None:
    clauses = build_locality_where_clauses("Molendinar")

    assert clauses == (
        "locality = 'Molendinar'",
        "locality LIKE 'Molendinar%'",
    )
    assert all("UPPER(" not in clause for clause in clauses)
