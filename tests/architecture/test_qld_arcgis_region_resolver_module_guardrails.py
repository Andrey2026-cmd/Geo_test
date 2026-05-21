from pathlib import Path


def test_qld_arcgis_region_resolver_keeps_query_and_mapping_helpers_outside_adapter_orchestrator() -> None:
    content = Path("src/adapters/geo_data/qld_arcgis/region_resolver.py").read_text(encoding="utf-8")

    assert "def build_query_url" not in content
    assert "def build_where_clauses" not in content
    assert "def query_locality_features" not in content
    assert "def map_boundary" not in content
