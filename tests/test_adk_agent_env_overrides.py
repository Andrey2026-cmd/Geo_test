from __future__ import annotations

import importlib
import sys


def test_adk_agent_identity_can_be_overridden_through_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEO_INTAKE_AGENT_NAME", "Geo_Intake_Agent_Custom")
    monkeypatch.setenv("GEO_INTAKE_AGENT_MODEL", "gemini-test-model")
    monkeypatch.setenv("GEO_INTAKE_AGENT_DESCRIPTION", "Custom intake description")

    sys.modules.pop("src.adk_agents.geo_intake_agent.agent", None)
    module = importlib.import_module("src.adk_agents.geo_intake_agent.agent")

    assert module._root_llm_agent.name == "Geo_Intake_Agent_Custom"
    assert module._root_llm_agent.model == "gemini-test-model"
    assert module._root_llm_agent.description == "Custom intake description"


def test_adk_vision_agent_identity_can_be_overridden_through_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEO_VISION_ANALYSIS_AGENT_NAME", "Geo_Vision_Analysis_Agent_Custom")
    monkeypatch.setenv("GEO_VISION_ANALYSIS_AGENT_MODEL", "gemini-test-vision")
    monkeypatch.setenv("GEO_VISION_ANALYSIS_AGENT_DESCRIPTION", "Custom vision description")

    sys.modules.pop("src.adk_agents.geo_vision_analysis_agent.agent", None)
    module = importlib.import_module("src.adk_agents.geo_vision_analysis_agent.agent")

    assert module._root_llm_agent.name == "Geo_Vision_Analysis_Agent_Custom"
    assert module._root_llm_agent.model == "gemini-test-vision"
    assert module._root_llm_agent.description == "Custom vision description"


def test_adk_spatial_planning_agent_identity_can_be_overridden_through_environment(monkeypatch) -> None:
    monkeypatch.setenv("GEO_SPATIAL_PLANNING_AGENT_NAME", "Geo_Spatial_Planning_Agent_Custom")
    monkeypatch.setenv("GEO_SPATIAL_PLANNING_AGENT_MODEL", "gemini-test-planning")
    monkeypatch.setenv("GEO_SPATIAL_PLANNING_AGENT_DESCRIPTION", "Custom planning description")

    sys.modules.pop("src.adk_agents.geo_spatial_planning_agent.agent", None)
    module = importlib.import_module("src.adk_agents.geo_spatial_planning_agent.agent")

    assert module._root_llm_agent.name == "Geo_Spatial_Planning_Agent_Custom"
    assert module._root_llm_agent.model == "gemini-test-planning"
    assert module._root_llm_agent.description == "Custom planning description"
