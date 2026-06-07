# GeoProperty Scout QLD Source Reference

## Purpose

This document is the canonical source-of-truth reference for the current `src/` tree.

It describes only the active production contour after the separate-agent-runtimes migration.

## Current architecture

GeoProperty Scout QLD now runs as a four-service topology:

1. `geoproperty-backend`
2. `geo-intake-agent`
3. `geo-spatial-planning-agent`
4. `geo-vision-analysis-agent`

The backend is the only orchestrator.
Bounded agents do not own task state, Google Sheets, Google Drive, Telegram, or scoring.

## Active source tree

```text
src/
|-- main.py
|-- settings.py
|-- settings_contract_support.py
|-- settings_runtime.py
|-- adk_agents/
|   |-- shared_execution.py
|   |-- shared_runtime_http.py
|   |-- shared_settings.py
|   |-- geo_intake_agent/
|   |   |-- agent.py
|   |   |-- contracts.py
|   |   |-- deploy_config.py
|   |   |-- main.py
|   |   `-- prompt_config.py
|   |-- geo_spatial_planning_agent/
|   |   |-- agent.py
|   |   |-- contracts.py
|   |   |-- deploy_config.py
|   |   |-- main.py
|   |   `-- prompt_config.py
|   `-- geo_vision_analysis_agent/
|       |-- agent.py
|       |-- contracts.py
|       |-- deploy_config.py
|       |-- main.py
|       `-- prompt_config.py
|-- adapters/
|   |-- ai/
|   |   |-- shared_agent_http.py
|   |   |-- geo_intake_service/
|   |   |   `-- http_geo_intake_agent_adapter.py
|   |   |-- geo_spatial_planning_service/
|   |   |   `-- http_geo_spatial_planning_agent_adapter.py
|   |   `-- geo_vision_analysis_service/
|   |       `-- http_geo_vision_analysis_agent_adapter.py
|   |-- annotation/
|   |-- database/
|   |-- geo_data/
|   |-- imagery/
|   |-- messaging/
|   |-- persistence/
|   |-- spreadsheets/
|   `-- storage/
|-- domain/
|   |-- agent_runtime.py
|   |-- annotation/
|   |-- contracts/
|   |-- geo/
|   |-- imagery/
|   |-- jobs/
|   |-- scoring/
|   `-- vision_config/
|-- entrypoints/
|   |-- agent_callback_routes.py
|   |-- http_routes.py
|   |-- runtime_adapter_factories.py
|   |-- runtime_container.py
|   `-- ...
|-- services/
|   |-- geo_processing/
|   |-- pubsub/
|   |-- rate_limit/
|   |-- runtime/
|   `-- timezone/
|-- use_cases/
|   |-- annotation/
|   |-- fragment_processing/
|   |-- geo_intake/
|   |-- imagery/
|   |-- result_export/
|   |-- scoring/
|   `-- task_status/
`-- utils/
```

## Responsibilities by contour

### `src/adk_agents`

Owns bounded agent identity and direct ADK runtime execution.

- `agent.py` defines the bounded ADK root agent.
- `contracts.py` defines strict structured output.
- `prompt_config.py` owns bounded prompt behavior.
- `main.py` exposes the standalone Cloud Run HTTP service.
- `shared_execution.py` runs ADK agents through `google.adk.Runner`.

### `src/adapters/ai`

Owns backend-to-agent transport.

- authenticates internal Cloud Run calls with Google-signed OIDC
- sends versioned request envelopes
- validates strict bounded-agent responses
- maps transport payloads back into backend domain models

### `src/domain`

Owns typed business models and ports.

- parcel, fragment, imagery, scoring, job, and callback contracts
- backend-facing ports such as messaging, imagery, object storage, scoring, and agent boundaries

### `src/entrypoints`

Owns runtime composition and inbound HTTP boundaries.

- Telegram webhook routes
- Pub/Sub routes
- internal vision callback route
- runtime container and adapter factory wiring

### `src/services`

Owns orchestration and runtime infrastructure.

- geo processing orchestration
- Pub/Sub handling
- runtime clock and support helpers
- rate limiting and timezone resolution

### `src/use_cases`

Owns application logic, not infrastructure.

- geo intake parsing
- fragment/chunk planning support
- scoring
- annotation
- result export
- task status messaging

## Removed legacy contours

These contours are no longer part of active project truth:

- embedded `src/runtime_agents/*`
- embedded `src/llm/*` bounded-agent execution

If any future change reintroduces those contours into the active runtime, it is an architectural regression.
