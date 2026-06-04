# GeoProperty Scout QLD Source Reference

## 1. Purpose

This document is the canonical source-of-truth reference for the current GeoProperty Scout QLD backend.

It replaces older split documents that described a different assistant skeleton.

This document covers:
- what the project is;
- how the backend is structured;
- the current working `src/` tree;
- what each package is responsible for;
- what each file in that package is responsible for.

Notes:
- only the active `src/` tree is described here;
- `__pycache__` directories are intentionally excluded;
- empty `__init__.py` files are package markers unless explicitly noted otherwise.

## 2. Project Description

GeoProperty Scout QLD is a backend-first Geo-AI system for identifying potentially neglected residential properties in Queensland from aerial or satellite imagery.

The system is designed around parcel-level findings and review-mode-aware exports:
- the image fragment is still an analysis input;
- the cadastral parcel remains the business output unit for scoring and findings;
- the customer-facing Google Sheets export is now split by review mode:
  - `whole_chunk -> ChunkReview` with fragment summary rows
  - `ai_fragment -> FragmentReview` with one selected-fragment row
  - `cadastral_parcel -> ParcelReview` with one parcel row

Current operational flow:

`Telegram -> FastAPI webhook -> geo intake -> official region resolve -> cadastral parcel fetch -> persistent chunk map build/reuse -> client chunk selection -> execution mode choice -> whole-chunk Stage 1 batch screening OR direct review -> imagery fetch -> vision analysis -> backend scoring -> Google Drive artifact storage -> Google Sheets export -> Telegram status/result messaging`

Region chunking is backend-deterministic.
The AI spatial planning agent is only used inside the selected chunk.
The client can choose the three review modes after chunk selection:
- `whole_chunk`
- `ai_fragment`
- `cadastral_parcel`

Current Telegram UX:

- after chunk selection the user sees execution-focused actions, not fragment planning choices;
- whole-chunk execution shows batch progress after each completed batch;
- failed whole-chunk jobs expose recovery actions only when there is a failed batch to resume.

Current bounded AI agents:
- `geo_intake_agent`
- `geo_spatial_planning_agent`
- `geo_vision_analysis_agent`

Architectural rule:
- backend orchestrates everything;
- agents only interpret and return structured data;
- adapters integrate with external systems;
- domain and use cases remain provider-agnostic.

## 3. Source Tree

```text
src/
|-- __init__.py
|-- main.py
|-- settings.py
|-- settings_contract_support.py
|-- settings_runtime.py
|-- adk_agents/
|   |-- __init__.py
|   |-- geo_intake_agent/
|   |   |-- __init__.py
|   |   |-- agent.py
|   |   |-- contracts.py
|   |   |-- deploy_config.py
|   |   `-- prompt_config.py
|   `-- geo_vision_analysis_agent/
|       |-- __init__.py
|       |-- agent.py
|       |-- contracts.py
|       |-- deploy_config.py
|       `-- prompt_config.py
|   `-- geo_spatial_planning_agent/
|       |-- __init__.py
|       |-- agent.py
|       |-- contracts.py
|       |-- deploy_config.py
|       `-- prompt_config.py
|-- adapters/
|   |-- __init__.py
|   |-- database/
|   |   |-- __init__.py
|   |   `-- firestore/
|   |       |-- __init__.py
|   |       |-- event_state_machine.py
|   |       |-- event_state_machine_support.py
|   |       |-- event_state_machine_updates.py
|   |       |-- firestore_async_executor.py
|   |       |-- firestore_client_factory.py
|   |       `-- storage_primitives.py
|   |-- external_apis/
|   |   `-- __init__.py
|   |-- geo_data/
|   |   |-- __init__.py
|   |   |-- chunk_map/
|   |   |   |-- __init__.py
|   |   |   `-- pillow_chunk_map_renderer.py
|   |   `-- qld_arcgis/
|   |       |-- __init__.py
|   |       |-- parcel_provider.py
|   |       |-- parcel_provider_support.py
|   |       |-- region_resolver.py
|   |       `-- region_resolver_support.py
|   |-- imagery/
|   |   `-- queensland_imagery/
|   |       |-- __init__.py
|   |       `-- provider.py
|   |-- llm/
|   |   `-- __init__.py
|   |-- messaging/
|   |   |-- __init__.py
|   |   `-- telegram/
|   |       |-- __init__.py
|   |       |-- telegram_client.py
|   |       |-- telegram_handler.py
|   |       `-- telegram_messaging_adapter.py
|   |-- persistence/
|   |   |-- __init__.py
|   |   |-- firestore/
|   |   |   |-- __init__.py
|   |   |   |-- region_chunk_map_repository.py
|   |   |   `-- task_state_repository.py
|   |   `-- inmemory/
|   |       |-- __init__.py
|   |       |-- region_chunk_map_repository.py
|   |       `-- task_state_repository.py
|   |-- spreadsheets/
|   |   `-- google_sheets/
|   |       |-- __init__.py
|   |       |-- result_export_settings_provider.py
|   |       |-- result_exporter.py
|   |       |-- scoring_config_provider.py
|   |       |-- vision_prompt_config_provider.py
|   |       `-- vision_prompt_config_provider_support.py
|   `-- storage/
|       `-- google_drive/
|           |-- __init__.py
|           `-- drive_storage_adapter.py
|-- domain/
|   |-- __init__.py
|   |-- channel_identity.py
|   |-- constants.py
|   |-- context_validation.py
|   |-- normalized_ingress_event.py
|   |-- pipeline_status.py
|   |-- annotation/
|   |   |-- __init__.py
|   |   `-- models.py
|   |-- contracts/
|   |   |-- __init__.py
|   |   `-- geo_ports.py
|   |-- geo/
|   |   |-- __init__.py
|   |   `-- models.py
|   |-- imagery/
|   |   |-- __init__.py
|   |   `-- models.py
|   |-- jobs/
|   |   |-- __init__.py
|   |   `-- models.py
|   |-- scoring/
|   |   |-- __init__.py
|   |   `-- models.py
|   `-- vision_config/
|       |-- __init__.py
|       `-- models.py
|-- entrypoints/
|   |-- __init__.py
|   |-- http_routes.py
|   |-- idempotency_policies.py
|   |-- ingress_payload_support.py
|   |-- internal_task_routes.py
|   |-- internal_task_payloads.py
|   |-- oidc_policies.py
|   |-- payloads.py
|   |-- policies.py
|   |-- pubsub_payloads.py
|   |-- pubsub_pipeline.py
|   |-- pubsub_routes.py
|   |-- runtime_adapter_factories.py
|   |-- runtime_container.py
|   |-- runtime_dependencies.py
|   |-- runtime_dependency_factories.py
|   |-- runtime_infra_factories.py
|   |-- status_routes.py
|   |-- token_policies.py
|   |-- telegram_payloads.py
|   `-- telegram_webhook_routes.py
|-- llm/
|   |-- __init__.py
|   |-- contract_kinds.py
|   |-- llm_base_contracts.py
|   |-- llm_service.py
|   |-- llm_service_support.py
|   |-- llm_task_registry.py
|   |-- provider_routing.py
|   |-- core/
|   |   |-- __init__.py
|   |   |-- errors.py
|   |   |-- request.py
|   |   |-- result.py
|   |   `-- types.py
|   |-- providers/
|   |   |-- __init__.py
|   |   |-- base.py
|   |   |-- fake_provider.py
|   |   |-- gemini_structured_contract_support.py
|   |   |-- gemini_structured_provider.py
|   |   |-- gemini_structured_support.py
|   |   `-- registry.py
|   |-- schema/
|   |   `-- __init__.py
|   |-- tasks/
|   |   |-- __init__.py
|   |   |-- geo_intake_task.py
|   |   |-- geo_vision_analysis_task.py
|   |   `-- helpers/
|   |       |-- __init__.py
|   |       `-- task_request_builder.py
|   |-- transport/
|   |   |-- __init__.py
|   |   |-- executor.py
|   |   |-- executor_support.py
|   |   |-- json_extract.py
|   |   |-- registry.py
|   |   |-- result.py
|   |   `-- structured_extractor.py
|   `-- vertex/
|       |-- __init__.py
|       |-- vertex_errors.py
|       |-- vertex_identity.py
|       |-- vertex_parser.py
|       |-- vertex_provider.py
|       |-- vertex_schema_builder.py
|       |-- vertex_schema_validator.py
|       `-- vertex_session.py
|-- runtime_agents/
|   |-- __init__.py
|   |-- geo_intake_agent/
|   |   |-- __init__.py
|   |   `-- llm_geo_intake_agent.py
|   `-- geo_vision_analysis_agent/
|       |-- __init__.py
|       `-- llm_geo_vision_analysis_agent.py
|-- services/
|   |-- __init__.py
|   |-- geo_processing/
|   |   |-- __init__.py
|   |   |-- chunk_flow.py
|   |   |-- confirmation_flow.py
|   |   |-- confirmation_flow_support.py
|   |   |-- ingress_orchestrator.py
|   |   |-- messaging.py
|   |   |-- new_task_flow.py
|   |   |-- preview_pipeline.py
|   |   `-- two_stage_region_pipeline.py
|   |-- pubsub/
|   |   |-- __init__.py
|   |   `-- pubsub_service.py
|   |-- rate_limit/
|   |   |-- __init__.py
|   |   |-- contracts.py
|   |   |-- factory.py
|   |   |-- firestore_rate_limiter.py
|   |   `-- inmemory_rate_limiter.py
|   |-- runtime/
|   |   |-- __init__.py
|   |   |-- step_idempotency.py
|   |   |-- step_keys.py
|   |   `-- system_clock.py
|   `-- timezone/
|       |-- __init__.py
|       |-- contracts.py
|       |-- models.py
|       `-- resolver.py
|-- use_cases/
|   |-- __init__.py
|   |-- fragment_processing/
|   |   |-- __init__.py
|   |   |-- candidate_focus.py
|   |   |-- chunking.py
|   |   |-- planner.py
|   |   |-- planner_support.py
|   |   `-- preview_selector.py
|   |-- geo_intake/
|   |   |-- __init__.py
|   |   |-- command_parser.py
|   |   `-- confirmation_flow.py
|   |-- imagery/
|   |   |-- __init__.py
|   |   `-- preview_fetch.py
|   |-- result_export/
|   |   |-- __init__.py
|   |   |-- localization.py
|   |   `-- row_builder.py
|   |-- scoring/
|   |   |-- __init__.py
|   |   `-- engine.py
|   `-- task_status/
|       |-- __init__.py
|       `-- status_messages.py
`-- utils/
    |-- __init__.py
    |-- log_redaction.py
    |-- logging_redaction_policy.py
    |-- redaction_support.py
    |-- stable_hashing.py
    `-- structured_logging.py
```

## 4. Root Files

### `src/`

- `__init__.py`
  - Marks the root Python package.
- `main.py`
  - FastAPI bootstrap.
  - Loads settings.
  - Registers the HTTP router.
  - Exposes the runtime ingress orchestrator test shim.
- `settings.py`
  - Central typed configuration layer.
  - Loads env vars.
  - Validates required runtime settings.
  - Configures structured logging and secret redaction.
- `settings_contract_support.py`
  - Settings normalization and cross-field validation helpers extracted from the main settings module.
- `settings_runtime.py`
  - Runtime helper layer for settings bootstrap.
  - Owns dotenv-skip rules, log redaction enforcement, and dependency logger policy.

## 5. Package Reference

### `src/adk_agents/`

Purpose:
- separate bounded AI-agent contour;
- source of truth for agent identity, contracts, prompt ownership, and deploy metadata;
- not backend orchestration.

Files:
- `__init__.py`
  - root export surface for ADK agent contracts.

#### `src/adk_agents/geo_intake_agent/`

Purpose:
- bounded package for the text intake agent.

Files:
- `__init__.py`
  - package export surface.
- `agent.py`
  - ADK-facing assembly entry for the intake agent.
  - reads optional environment overrides for agent identity, model, and description.
- `contracts.py`
  - strict output contract for intake interpretation.
- `deploy_config.py`
  - deployment metadata for the intake agent contour.
- `prompt_config.py`
  - hardcoded agent identity, mission, boundaries, and prompt ownership.

#### `src/adk_agents/geo_vision_analysis_agent/`

Purpose:
- bounded package for the imagery analysis agent.

Files:
- `__init__.py`
  - package export surface.
- `agent.py`
  - ADK-facing assembly entry for the vision agent.
  - reads optional environment overrides for agent identity, model, and description.
- `contracts.py`
  - strict output contract for parcel-level vision analysis.
- `deploy_config.py`
  - deployment metadata for the vision agent contour.
- `prompt_config.py`
  - hardcoded agent identity, mission, and behavioral boundaries.

### `src/adapters/`

Purpose:
- external integrations;
- concrete implementations of ports;
- no business orchestration ownership.

Files:
- `__init__.py`
  - package marker.

#### `src/adapters/database/firestore/`

Purpose:
- Firestore infrastructure primitives reused by runtime persistence.

Files:
- `__init__.py`
  - package marker.
- `event_state_machine.py`
  - Firestore-backed event/state transition entry surface.
- `event_state_machine_start_support.py`
  - start/reclaim payload shaping and decision helpers for Firestore event processing.
- `event_state_machine_support.py`
  - Shared constants, dataclass models, lease helpers, and duplicate-detection helpers for Firestore event processing.
- `event_state_machine_update_support.py`
  - update/terminal payload shaping and owner/status guard helpers for Firestore event processing transitions.
- `event_state_machine_updates.py`
  - Update/terminal transition operations for event processing records.
- `firestore_async_executor.py`
  - async execution bridge for Firestore operations.
- `firestore_client_factory.py`
  - shared Firestore client creation and reuse.
- `storage_primitives.py`
  - low-level Firestore storage helpers.

#### `src/adapters/external_apis/`

Purpose:
- reserved contour for future non-core external APIs.

Files:
- `__init__.py`
  - package marker.

#### `src/adapters/geo_data/qld_arcgis/`

Purpose:
- official Queensland geo-data access.

Files:
- `__init__.py`
  - exports ArcGIS region and parcel adapters.
- `parcel_provider.py`
  - fetches cadastral parcels from ArcGIS and orchestrates provider-to-domain parcel assembly.
- `parcel_provider_support.py`
  - geometry mapping and best-available address enrichment helpers for ArcGIS parcel features.
- `region_resolver.py`
  - resolves official localities/regions against the QLD ArcGIS layer through a thin adapter orchestration layer.
- `region_resolver_support.py`
  - ArcGIS query strategy and domain mapping helpers for official region resolution.

#### `src/adapters/geo_data/chunk_map/`

Purpose:
- backend-generated chunk map rendering over Queensland imagery.

Files:
- `__init__.py`
  - exports chunk map renderer wiring.
- `pillow_chunk_map_renderer.py`
  - renders persistent region chunk maps on imagery backgrounds with parcel outlines and chunk labels.

#### `src/adapters/imagery/queensland_imagery/`

Purpose:
- imagery provider for Queensland map previews/fragments.

Files:
- `__init__.py`
  - exports the imagery provider.
- `provider.py`
  - fetches imagery frames for map fragments.

#### `src/adapters/llm/`

Purpose:
- reserved adapter contour for LLM integrations if needed later.

Files:
- `__init__.py`
  - package marker.

#### `src/adapters/messaging/telegram/`

Purpose:
- Telegram channel integration.

Files:
- `__init__.py`
  - package marker.
- `telegram_client.py`
  - low-level Telegram Bot API client.
- `telegram_handler.py`
  - translates Telegram updates into normalized backend ingress shape.
- `telegram_messaging_adapter.py`
  - backend-facing messaging adapter for outbound Telegram messages.

#### `src/adapters/persistence/firestore/`

Purpose:
- production task-state persistence.

Files:
- `__init__.py`
  - exports the repository implementation.
- `region_chunk_map_repository.py`
  - Firestore-backed persistent region chunk map repository.
- `task_state_repository.py`
  - Firestore-backed job/task repository.

#### `src/adapters/persistence/inmemory/`

Purpose:
- test and fallback task-state persistence.

Files:
- `__init__.py`
  - exports the repository implementation.
- `region_chunk_map_repository.py`
  - in-memory persistent region chunk map repository used in tests or fallback mode.
- `task_state_repository.py`
  - in-memory repository used in tests or when Firestore is unavailable.

#### `src/adapters/spreadsheets/google_sheets/`

Purpose:
- read runtime config and write customer-facing results through Google Sheets.

Files:
- `__init__.py`
  - exports Sheets adapters.
- `result_export_settings_provider.py`
  - reads operational export presentation settings such as language from `SystemSettings`.
- `result_exporter.py`
  - writes legacy/internal rows plus review-mode-specific rows into `ChunkReview`, `FragmentReview`, and `ParcelReview`.
- `scoring_config_provider.py`
  - loads scoring rules and thresholds from Google Sheets.
- `vision_prompt_config_provider.py`
  - loads `VisionPromptSystem`, `VisionFeatureCatalog`, and `VisionRules` through a thin adapter orchestration layer.
- `vision_prompt_config_provider_support.py`
  - Google Sheets token/fetch helpers and row-parsing logic for vision prompt configuration.

#### `src/adapters/storage/google_drive/`

Purpose:
- customer artifact storage in Google Drive.

Files:
- `__init__.py`
  - exports Drive storage adapter.
- `drive_storage_adapter.py`
  - uploads source/derived artifacts and returns shareable links.

### `src/domain/`

Purpose:
- pure business models and contracts;
- no external SDK dependency.

Files:
- `__init__.py`
  - package marker.
- `channel_identity.py`
  - channel identity model builders from normalized ingress payloads.
- `constants.py`
  - cross-domain constants.
- `context_validation.py`
  - validation helpers for ingress/context boundaries.
- `normalized_ingress_event.py`
  - normalized inbound event representation.
- `pipeline_status.py`
  - pipeline result/status models returned by entry boundaries.

#### `src/domain/annotation/`

Purpose:
- annotation domain models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - annotation objects and related typed structures.

#### `src/domain/contracts/`

Purpose:
- backend ports for Geo-AI processing.

Files:
- `__init__.py`
  - package marker.
- `geo_ports.py`
  - defines ports for messaging, agents, geo providers, imagery, storage, scoring config, export, repository, clock, and related runtime boundaries.

#### `src/domain/geo/`

Purpose:
- cadastral and region models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - official region, parcel geometry, parcel, and fragment models.

#### `src/domain/imagery/`

Purpose:
- imagery request/response models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - typed imagery frame and request models.

#### `src/domain/jobs/`

Purpose:
- processing job and export row models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - task/job state, errors, legacy row models, and review-mode-specific export row contracts.

#### `src/domain/scoring/`

Purpose:
- scoring contracts and output models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - scoring config, scoring rule, priority status, review stage, screening decision, and parcel scoring result models.

#### `src/domain/vision_config/`

Purpose:
- vision prompt configuration models.

Files:
- `__init__.py`
  - package marker.
- `models.py`
  - typed representation of Sheets-driven vision config sections.

### `src/entrypoints/`

Purpose:
- transport boundaries into the backend;
- request validation and dependency access;
- no business logic ownership.

Files:
- `__init__.py`
  - package marker.
- `http_routes.py`
  - top-level FastAPI router composition.
- `idempotency_policies.py`
  - idempotency-key normalization policies for ingress events.
- `ingress_payload_support.py`
  - shared ingress request-size enforcement and JSON parsing helpers.
- `internal_task_routes.py`
  - internal routes for backend task operations.
- `internal_task_payloads.py`
  - deprecated internal-task DTOs kept only for import compatibility.
- `oidc_policies.py`
  - Google OIDC bearer verification policies for Pub/Sub and internal trusted callers.
- `payloads.py`
  - compatibility facade that re-exports ingress DTO contracts from dedicated transport modules.
- `policies.py`
  - compatibility facade that re-exports entrypoint policy helpers from dedicated modules.
- `pubsub_payloads.py`
  - Pub/Sub-specific DTOs and payload decoding helpers.
- `pubsub_pipeline.py`
  - Pub/Sub message processing bridge into the backend runtime.
- `pubsub_routes.py`
  - FastAPI routes for Pub/Sub push delivery.
- `runtime_adapter_factories.py`
  - adapter and agent factory helpers used by the runtime composition root.
- `runtime_container.py`
  - lazy runtime container that owns cached dependency lifecycle for the composition root.
- `runtime_dependencies.py`
  - thin public facade that exposes selected runtime accessors for entrypoints.
- `runtime_dependency_factories.py`
  - compatibility facade that re-exports runtime factory helpers from dedicated modules.
- `runtime_infra_factories.py`
  - environment-sensitive infrastructure factory helpers for task state and ingress rate limiting.
- `status_routes.py`
  - health/status endpoints.
- `token_policies.py`
  - shared-secret and loopback/public status authorization policies.
- `telegram_payloads.py`
  - Telegram-specific webhook DTOs and validation rules.
- `telegram_webhook_routes.py`
  - Telegram webhook endpoints.

### `src/llm/`

Purpose:
- provider-neutral LLM infrastructure;
- transport contracts, task builders, provider routing, and Vertex integration;
- not the place for business-agent identity ownership.

Files:
- `__init__.py`
  - package marker.
- `contract_kinds.py`
  - enumerates structured contract types.
- `llm_base_contracts.py`
  - base LLM transport contracts.
- `llm_service.py`
  - backend-owned orchestration service that executes registered LLM tasks through configured providers.
- `llm_service_support.py`
  - shared runtime-config, provider-resolution, and result-shaping helpers used by the LLM service.
- `llm_task_registry.py`
  - registry of available LLM tasks.
- `provider_routing.py`
  - provider selection logic.

#### `src/llm/core/`

Purpose:
- low-level transport request/result primitives.

Files:
- `__init__.py`
  - package marker.
- `errors.py`
  - LLM-core exceptions.
- `request.py`
  - request model(s) for transport execution.
- `result.py`
  - result model(s) for transport execution.
- `types.py`
  - common LLM core typed aliases/enums.

#### `src/llm/providers/`

Purpose:
- provider implementations.

Files:
- `__init__.py`
  - package marker.
- `base.py`
  - provider interface/abstraction.
- `fake_provider.py`
  - deterministic fake provider for tests.
- `gemini_structured_contract_support.py`
  - contract-kind resolution, response schema resolution, and payload validation helpers for the Gemini structured provider.
- `gemini_structured_provider.py`
  - structured Gemini provider implementation.
- `gemini_structured_support.py`
  - helper layer for Gemini multimodal request building, provider payload extraction, and contract-aware payload matching.
- `registry.py`
  - provider registry.

#### `src/llm/schema/`

Purpose:
- reserved schema contour for structured LLM contracts.

Files:
- `__init__.py`
  - package marker.

#### `src/llm/tasks/`

Purpose:
- transport-level task definitions;
- request assembly and response validation around bounded agents;
- not the source of agent identity.

Files:
- `__init__.py`
  - package marker.
- `geo_intake_task.py`
  - transport task for text intake interpretation.
  - imports bounded identity/contracts from `adk_agents`.
- `geo_spatial_planning_task.py`
  - transport task for selected-chunk spatial planning.
  - imports bounded identity/contracts from `adk_agents`.
- `geo_vision_analysis_task.py`
  - transport task for imagery analysis.
  - imports bounded identity/contracts from `adk_agents`.

##### `src/llm/tasks/helpers/`

Purpose:
- generic task request assembly helpers.

Files:
- `__init__.py`
  - package marker.
- `task_request_builder.py`
  - shared request construction helper(s).

#### `src/llm/transport/`

Purpose:
- provider-neutral structured response extraction and execution helpers.

Files:
- `__init__.py`
  - package marker.
- `executor.py`
  - orchestrates provider execution for transport tasks.
- `executor_support.py`
  - soft-prompt construction and payload sanitization helpers used by the transport executor.
- `json_extract.py`
  - extracts JSON payloads from raw model output.
- `registry.py`
  - transport-layer component registry.
- `result.py`
  - transport-layer result models.
- `structured_extractor.py`
  - structured output extraction and validation helpers.

#### `src/llm/vertex/`

Purpose:
- Vertex-specific wiring used by the LLM layer.

Files:
- `__init__.py`
  - package marker.
- `vertex_errors.py`
  - Vertex-specific exceptions.
- `vertex_identity.py`
  - Vertex provider identity helpers.
- `vertex_parser.py`
  - parses Vertex responses into transport structures.
- `vertex_provider.py`
  - Vertex provider implementation.
- `vertex_schema_builder.py`
  - builds structured schema payloads for Vertex.
- `vertex_schema_validator.py`
  - validates schemas for Vertex structured generation.
- `vertex_session.py`
  - Vertex runtime session/client helpers.

### `src/runtime_agents/`

Purpose:
- backend-facing agent adapters;
- invoke the LLM service using bounded task contracts;
- separate from both backend orchestration and ADK identity ownership.

Files:
- `__init__.py`
  - package marker.

#### `src/runtime_agents/geo_intake_agent/`

Purpose:
- runtime adapter for the text intake agent.

Files:
- `__init__.py`
  - package marker.
- `llm_geo_intake_agent.py`
  - implements the backend port by calling the intake LLM task.

#### `src/runtime_agents/geo_vision_analysis_agent/`

Purpose:
- runtime adapter for the vision analysis agent.

Files:
- `__init__.py`
  - package marker.
- `llm_geo_vision_analysis_agent.py`
  - implements the backend port by calling the vision LLM task with Sheets-driven prompt config.

#### `src/runtime_agents/geo_spatial_planning_agent/`

Purpose:
- runtime adapter for the spatial planning agent.

Files:
- `__init__.py`
  - package marker.
- `llm_geo_spatial_planning_agent.py`
  - implements the backend port by calling the spatial planning LLM task.

### `src/services/`

Purpose:
- runtime orchestration helpers and infrastructural services used by the backend.

Files:
- `__init__.py`
  - package marker.

#### `src/services/geo_processing/`

Purpose:
- active backend-owned Geo-AI ingress orchestration boundary.

Files:
- `__init__.py`
  - package marker.
- `chunk_flow.py`
  - region chunk map creation, chunk selection routing, and whole-chunk execution orchestration helpers.
- `chunk_mode_flow.py`
  - chunk-mode dispatcher for whole chunk, direct parcel/address review, batch progress messaging, and recovery actions.
- `direct_review_pipeline.py`
  - direct backend review pipeline that routes `ai_fragment` into `FragmentReview` and `cadastral_parcel` into `ParcelReview`.
- `ingress_orchestrator.py`
  - main Geo-AI command flow coordinator.
  - routes requests into smaller geo-processing service modules instead of owning every workflow step inline.
- `confirmation_flow.py`
  - confirmation reply orchestration, region reload, and selected-region execution handoff.
- `confirmation_flow_support.py`
  - confirmation-specific job-state and region-selection helpers used by the confirmation flow.
- `messaging.py`
  - owns safe outbound message delivery behavior for the Geo-AI flow.
- `new_task_flow.py`
  - owns `/new_task` intake handling through official-region confirmation and chunk-map setup.
- `preview_pipeline.py`
  - owns preview imagery fetch, vision analysis, scoring, and result export for the selected fragment.
- `selected_chunk_preview.py`
  - renders cadastre-aware and planner previews for selected chunks.
- `stage1_candidate_pipeline.py`
  - batched Stage 1 candidate screening pipeline with buffered Sheets and bounded Drive upload queue.
- `stage1_fragment_planner.py`
  - backend helpers for deterministic Stage 1 lot/plan batch groups.
- `spatial_planning.py`
  - backend orchestration helpers for region chunk planning and selected-chunk preview routing.
- `two_stage_region_pipeline.py`
  - backend-owned two-stage region screening pipeline that keeps Stage 1/2 internal flow, emits batch progress, and exports customer-facing fragment summaries into `ChunkReview`.

#### `src/services/pubsub/`

Purpose:
- Pub/Sub runtime helpers.

Files:
- `__init__.py`
  - package marker.
- `payload_builder.py`
  - validates normalized ingress payloads and serializes publish-ready Pub/Sub messages.
- `pubsub_service.py`
  - thin orchestration layer for publishing normalized ingress events to Pub/Sub.
- `publisher_client.py`
  - cached Pub/Sub publisher client lifecycle helper.

#### `src/services/rate_limit/`

Purpose:
- ingress/runtime rate limiting.

Files:
- `__init__.py`
  - package marker.
- `contracts.py`
  - rate limiter abstractions.
- `factory.py`
  - composition root that chooses and builds the configured limiter.
- `factory_support.py`
  - fail-mode wrapper and synthetic unavailable-limiter helpers used by the composition root.
- `firestore_rate_limiter.py`
  - distributed Firestore-backed limiter.
- `inmemory_rate_limiter.py`
  - local in-memory limiter for tests/fallback.

#### `src/services/runtime/`

Purpose:
- runtime infrastructure support.

Files:
- `__init__.py`
  - package marker.
- `step_idempotency.py`
  - helpers for per-step idempotent behavior.
- `step_keys.py`
  - canonical keys used for step tracking/idempotency.
- `system_clock.py`
  - runtime clock adapter implementation.

#### `src/services/timezone/`

Purpose:
- timezone support utilities.

Files:
- `__init__.py`
  - package marker.
- `contracts.py`
  - timezone resolver abstractions.
- `models.py`
  - timezone-related data models.
- `resolver.py`
  - deterministic timezone resolution orchestration policy.
- `resolver_support.py`
  - timezone alias registries, normalization helpers, and lookup primitives used by the resolver.

### `src/use_cases/`

Purpose:
- application logic;
- backend decisions without external SDK ownership.

Files:
- `__init__.py`
  - package marker.

#### `src/use_cases/fragment_processing/`

Purpose:
- parcel-aware fragment planning, region chunking, and preview selection.

Files:
- `__init__.py`
  - package marker.
- `candidate_focus.py`
  - builds candidate-centered review fragments from parcels.
- `chunking.py`
  - builds persistent region chunk layouts from parcels.
- `planner.py`
  - builds map fragments from resolved parcels.
- `planner_support.py`
  - geometry, bounds, and safe-area helpers used by the fragment planner.
- `preview_selector.py`
  - chooses which fragment to use for preview analysis.

#### `src/use_cases/geo_intake/`

Purpose:
- intake command parsing and confirmation logic.

Files:
- `__init__.py`
  - package marker.
- `command_parser.py`
  - parses Telegram text into command intent.
- `confirmation_flow.py`
  - builds confirmation messages and interprets YES/NO/option replies.

#### `src/use_cases/imagery/`

Purpose:
- preview and detailed-review imagery fetch flow.

Files:
- `__init__.py`
  - package marker.
- `preview_fetch.py`
  - fetches imagery for a preview fragment and stores the artifact.

#### `src/use_cases/result_export/`

Purpose:
- parcel result row construction and customer-facing localization.

Files:
- `__init__.py`
  - package marker.
- `localization.py`
  - localizes export-facing values such as status, reason, stage, and candidate decision.
- `row_builder.py`
  - builds `ResultRow` records from parcels, findings, scores, and links.
- `review_mode_row_builder.py`
  - builds `ChunkReviewRow`, `FragmentReviewRow`, and `ParcelReviewRow` contracts for the new customer-facing Sheets export.

#### `src/use_cases/scoring/`

Purpose:
- backend-owned parcel scoring and stage-1 screening state.

Files:
- `__init__.py`
  - package marker.
- `engine.py`
  - scores parcel findings using Sheets config and assigns review stage/screening decision.

#### `src/use_cases/task_status/`

Purpose:
- customer-facing Telegram status/result/help messaging.

Files:
- `__init__.py`
  - package marker.
- `status_messages.py`
  - builds `/start`, `/help`, `/status`, `/result`, confirmation, and task progress messages.

### `src/utils/`

Purpose:
- shared technical helpers.

Files:
- `__init__.py`
  - package marker.
- `log_redaction.py`
  - compatibility facade that re-exports the active log-redaction helpers.
- `logging_redaction_policy.py`
  - logging filter and root logger policy helpers for centralized redaction.
- `redaction_support.py`
  - core text and structure redaction helpers used across runtime modules.
- `stable_hashing.py`
  - stable non-reversible hashing helpers for log-safe identifiers such as Telegram chat ids.
- `structured_logging.py`
  - root structured-logging configuration policy.
- `structured_logging_support.py`
  - JSON formatter and managed-handler helpers used by structured logging configuration.

## 6. Current Architectural Reading

If you are entering this project later, read the source tree like this:

1. `main.py` and `entrypoints/` define how traffic enters the backend.
2. `runtime_dependencies.py` shows how the runtime is wired.
3. `services/geo_processing/ingress_orchestrator.py` shows the active end-to-end ingress flow.
4. `use_cases/` contains the backend business decisions used inside that flow.
5. `domain/` defines the contracts and typed models those decisions operate on.
6. `adapters/` shows where external systems are integrated.
7. `runtime_agents/` and `adk_agents/` together define the bounded AI contour.

## 7. Documentation Rule

For project structure and module responsibilities:
- this file is the canonical source of truth.

Do not use the retired preview-era project description, structure, tests, status, or old handoff docs.

Use the canonical docs listed in `README.md` instead.
