from pathlib import Path


def test_qld_arcgis_parcel_provider_keeps_mapping_helpers_outside_adapter() -> None:
    content = Path("src/adapters/geo_data/qld_arcgis/parcel_provider.py").read_text(encoding="utf-8")

    assert "def _map_parcel_geometry" not in content
    assert "def _build_address_text" not in content
    assert "def _first_non_empty_string" not in content
