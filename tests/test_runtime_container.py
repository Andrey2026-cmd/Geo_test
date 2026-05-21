from __future__ import annotations

from types import SimpleNamespace

from src.entrypoints.runtime_container import runtime_container


class _FakeOrchestrator:
    def __init__(self, **kwargs) -> None:
        self.kwargs = kwargs


def test_runtime_container_is_cached_on_settings_instance() -> None:
    settings = SimpleNamespace()

    first = runtime_container(settings)
    second = runtime_container(settings)

    assert first is second


def test_runtime_container_builds_geo_ingress_orchestrator_lazily(monkeypatch) -> None:
    settings = SimpleNamespace()
    container = runtime_container(settings)

    monkeypatch.setattr("src.entrypoints.runtime_container.GeoIngressOrchestrator", _FakeOrchestrator)
    monkeypatch.setattr("src.entrypoints.runtime_container.build_messaging_channel", lambda: "messaging")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_task_repository", lambda *, settings: "task_repo")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_clock", lambda: "clock")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_llm_service", lambda *, settings: "llm_service")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_geo_intake_agent", lambda *, llm_service: ("intake_agent", llm_service))
    monkeypatch.setattr("src.entrypoints.runtime_container.build_region_resolver", lambda *, settings: "region_resolver")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_parcel_provider", lambda *, settings: "parcel_provider")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_region_chunk_map_repository", lambda *, settings: "chunk_map_repo")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_imagery_provider", lambda *, settings: "imagery_provider")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_image_annotator", lambda: "image_annotator")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_chunk_map_renderer", lambda: "chunk_map_renderer")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_object_storage", lambda *, settings: "object_storage")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_vision_prompt_config_provider", lambda *, settings: "prompt_config")
    monkeypatch.setattr(
        "src.entrypoints.runtime_container.build_vision_analyzer",
        lambda *, llm_service, prompt_config_provider, settings: ("vision_analyzer", llm_service, prompt_config_provider, settings),
    )
    monkeypatch.setattr(
        "src.entrypoints.runtime_container.build_spatial_planning_agent",
        lambda *, llm_service, settings: ("spatial_planning_agent", llm_service, settings),
    )
    monkeypatch.setattr("src.entrypoints.runtime_container.build_scoring_settings_provider", lambda *, settings: "scoring_config")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_result_export_settings_provider", lambda *, settings: "result_export_config")
    monkeypatch.setattr("src.entrypoints.runtime_container.build_result_exporter", lambda *, settings: "result_exporter")

    first = container.get_geo_ingress_orchestrator()
    second = container.get_geo_ingress_orchestrator()

    assert first is second
    assert first.kwargs["settings"] is settings
    assert first.kwargs["messaging_channel"] == "messaging"
    assert first.kwargs["task_repository"] == "task_repo"
    assert first.kwargs["clock"] == "clock"
    assert first.kwargs["geo_intake_agent"] == ("intake_agent", "llm_service")
    assert first.kwargs["region_chunk_map_repository"] == "chunk_map_repo"
    assert first.kwargs["vision_analyzer"] == ("vision_analyzer", "llm_service", "prompt_config", settings)
    assert first.kwargs["spatial_planning_agent"] == ("spatial_planning_agent", "llm_service", settings)
    assert first.kwargs["image_annotator"] == "image_annotator"
    assert first.kwargs["chunk_map_renderer"] == "chunk_map_renderer"
