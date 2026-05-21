from src.llm.provider_routing import select_provider_path


def test_geo_intake_routes_to_structured_runtime_path() -> None:
    decision = select_provider_path("geo_intake_task")

    assert decision.path_name == "geo_structured_runtime"
    assert decision.structured_provider_used is True


def test_geo_vision_routes_to_structured_runtime_path() -> None:
    decision = select_provider_path("geo_vision_analysis_task")

    assert decision.path_name == "geo_structured_runtime"
    assert decision.structured_provider_used is True


def test_geo_spatial_planning_routes_to_structured_runtime_path() -> None:
    decision = select_provider_path("geo_spatial_planning_task")

    assert decision.path_name == "geo_structured_runtime"
    assert decision.structured_provider_used is True
