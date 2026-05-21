import importlib


def test_root_adk_package_exports_contracts_only():
    module = importlib.import_module("src.adk_agents")

    assert hasattr(module, "GeoIntakeAgentOutput")
    assert hasattr(module, "GeoVisionAnalysisAgentOutput")


def test_geo_intake_adk_package_is_import_safe():
    module = importlib.import_module("src.adk_agents.geo_intake_agent")

    assert hasattr(module, "GeoIntakeAgentOutput")


def test_geo_vision_adk_package_is_import_safe():
    module = importlib.import_module("src.adk_agents.geo_vision_analysis_agent")

    assert hasattr(module, "GeoVisionAnalysisAgentOutput")
