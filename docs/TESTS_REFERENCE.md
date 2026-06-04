# GeoProperty Scout QLD Tests Reference

## 1. Purpose

This document is the canonical source-of-truth reference for the current `tests/` directory.

It exists so that a new engineer can answer four questions quickly:
- what the active test contour is;
- which tests are business-flow tests versus adapter tests versus architectural guardrails;
- what each test file protects;
- where to add new tests without creating chaos.

This document describes only the active working `tests/` tree.

## 2. Testing Role In This Project

The test contour in this repository protects four things:

1. backend behavior
2. adapter behavior
3. agent and LLM contract boundaries
4. architectural cleanup guardrails

The tests are intentionally backend-first:
- AI agents are tested as bounded structured components;
- adapters are tested as replaceable infrastructure;
- the ingress orchestration flow is tested as backend-owned logic;
- architecture tests protect the codebase from drifting back into the old assistant skeleton.

## 3. Test Tree

```text
tests/
|-- conftest.py
|-- test_adk_agent_package_standard.py
|-- test_adk_agent_env_overrides.py
|-- test_agent_task_boundaries.py
|-- test_core_runtime_smoke.py
|-- test_entrypoint_payload_contracts.py
|-- test_confirmation_flow_support.py
|-- test_firestore_event_state_machine.py
|-- test_firestore_event_state_machine_updates.py
|-- test_firestore_task_state_repository.py
|-- test_chunk_flow.py
|-- test_chunk_map_renderer.py
|-- test_chunk_puzzle_planning.py
|-- test_fragment_planner.py
|-- test_geo_command_parser.py
|-- test_geo_domain_contracts.py
|-- test_geo_ingress_orchestrator.py
|-- test_geo_intake_agent.py
|-- test_geo_spatial_planning_agent.py
|-- test_geo_spatial_planning_task.py
|-- test_geo_vision_schema_validation.py
|-- test_google_drive_object_storage.py
|-- test_google_sheets_result_export_settings_provider.py
|-- test_google_sheets_result_exporter.py
|-- test_google_sheets_scoring_config_provider.py
|-- test_google_sheets_vision_prompt_config_provider.py
|-- test_gemini_structured_provider.py
|-- test_llm_core_types.py
|-- test_llm_geo_vision_analysis_agent.py
|-- test_geo_vision_analysis_task.py
|-- test_geo_vision_analysis_task_stage_prompt.py
|-- test_llm_provider_registry.py
|-- test_llm_service.py
|-- test_llm_transport_executor.py
|-- test_log_redaction.py
|-- test_provider_routing.py
|-- test_pubsub_idempotency.py
|-- test_pubsub_oidc_auth.py
|-- test_pubsub_service.py
|-- test_qld_arcgis_parcel_provider.py
|-- test_qld_arcgis_region_resolver.py
|-- test_queensland_imagery_provider.py
|-- test_rate_limiter.py
|-- test_result_row_builder.py
|-- test_review_result_row_builder.py
|-- test_lot_plan_batch_architecture.py
|-- test_runtime_container.py
|-- test_region_chunk_planning.py
|-- test_selected_chunk_preview.py
|-- test_stage2_review.py
|-- test_task_status_messages.py
|-- test_two_stage_region_pipeline.py
|-- test_two_stage_result_exports.py
|-- test_runtime_security.py
|-- test_scoring_engine.py
|-- test_settings.py
|-- test_structured_logging.py
|-- test_structured_extractor.py
|-- test_telegram_client.py
|-- test_timezone_resolver.py
`-- architecture/
    |-- test_active_geo_file_size_guardrails.py
    |-- test_entrypoint_contract_module_guardrails.py
    |-- test_entrypoint_policy_module_guardrails.py
    |-- test_entrypoint_runtime_factory_module_guardrails.py
    |-- test_confirmation_flow_module_guardrails.py
    |-- test_firestore_event_state_machine_module_guardrails.py
    |-- test_firestore_event_state_machine_updates_module_guardrails.py
    |-- test_gemini_structured_provider_module_guardrails.py
    |-- test_google_sheets_vision_prompt_config_provider_module_guardrails.py
    |-- test_llm_service_module_guardrails.py
    |-- test_llm_transport_executor_module_guardrails.py
    |-- test_pubsub_service_module_guardrails.py
    |-- test_qld_arcgis_parcel_provider_module_guardrails.py
    |-- test_qld_arcgis_region_resolver_module_guardrails.py
    |-- test_log_redaction_module_guardrails.py
    |-- test_rate_limit_factory_module_guardrails.py
    |-- test_runtime_dependencies_module_guardrails.py
    |-- test_structured_logging_module_guardrails.py
    |-- test_timezone_resolver_module_guardrails.py
    `-- test_geo_runtime_cleanup_guardrails.py
```

## 4. Test Harness

### `tests/conftest.py`

Purpose:
- shared pytest bootstrap;
- injects minimal environment defaults required by import-time runtime wiring;
- clears the cached settings object before and after each test.

What it protects:
- test isolation;
- deterministic settings behavior;
- prevention of cross-test env leakage.

## 5. Test Groups

### Runtime and ingress flow

These tests protect the active backend execution contour:
- `test_core_runtime_smoke.py`
- `test_entrypoint_payload_contracts.py`
- `test_geo_ingress_orchestrator.py`
- `test_pubsub_idempotency.py`
- `test_pubsub_oidc_auth.py`
- `test_pubsub_service.py`
- `test_runtime_security.py`
- `test_chunk_flow.py`
- `test_task_status_messages.py`
- `test_two_stage_region_pipeline.py`

`test_geo_ingress_orchestrator.py` now also protects:
- direct cadastral review start from Telegram without prior chunk processing;
- direct cadastral ambiguity confirmation flow;
- continued support for chunk-based parcel review.
- failed whole-chunk recovery commands:
  - `retry batch`
  - `restart chunk`
- whole-chunk batch-progress messaging after each completed batch;
- execution-focused chunk menu behavior after chunk selection;
- lot_plan multi-target direct review parsing.

`test_two_stage_region_pipeline.py` now also protects:
- batched Stage 1 execution;
- incremental per-batch progress checkpoints;
- resume from failed batch without re-running earlier completed batches.

`test_task_status_messages.py` now also protects:
- batch progress message wording;
- lot/plan terminology in status and completion messages;
- failed-batch recovery keyboard wording.

### Domain and use-case behavior

These tests protect pure or mostly pure backend decisions:
- `test_geo_command_parser.py`
- `test_fragment_planner.py`
- `test_region_chunk_planner.py`
- `test_chunk_puzzle_planning.py`
- `test_scoring_engine.py`
- `test_result_row_builder.py`
- `test_review_result_row_builder.py`
- `test_geo_domain_contracts.py`
- `test_settings.py`
- `test_timezone_resolver.py`
- `test_qld_arcgis_parcel_provider.py`

`test_qld_arcgis_parcel_provider.py` now covers both:
- region-scoped parcel fetch by official locality;
- global direct parcel lookup by parcel id / lot-plan / address.

`test_lot_plan_batch_architecture.py` now protects:
- stable backend parcel ordering by lot_plan;
- deterministic Stage 1 batch grouping;
- multi-target parcel resolution inside a selected chunk;
- Telegram review-menu shape after chunk selection.

### Agent and LLM boundaries

These tests protect bounded AI and transport structure:
- `test_adk_agent_package_standard.py`
- `test_adk_agent_env_overrides.py`
- `test_agent_task_boundaries.py`
- `test_gemini_structured_provider.py`
- `test_geo_intake_agent.py`
- `test_geo_spatial_planning_agent.py`
- `test_geo_spatial_planning_task.py`
- `test_geo_vision_schema_validation.py`
- `test_llm_geo_vision_analysis_agent.py`
- `test_geo_vision_analysis_task.py`
- `test_geo_vision_analysis_task_stage_prompt.py`
- `test_llm_core_types.py`
- `test_llm_provider_registry.py`
- `test_llm_transport_executor.py`
- `test_provider_routing.py`
- `test_structured_extractor.py`

### Adapter tests

These tests protect replaceable infrastructure integrations:
- `test_firestore_event_state_machine.py`
- `test_firestore_task_state_repository.py`
- `test_google_drive_object_storage.py`
- `test_chunk_map_renderer.py`
- `test_google_sheets_result_export_settings_provider.py`
- `test_google_sheets_result_exporter.py`
- `test_google_sheets_scoring_config_provider.py`
- `test_google_sheets_vision_prompt_config_provider.py`
- `test_qld_arcgis_parcel_provider.py`
- `test_qld_arcgis_region_resolver.py`
- `test_queensland_imagery_provider.py`
- `test_rate_limiter.py`
- `test_telegram_client.py`
- `test_selected_chunk_preview.py`
- `test_stage2_review.py`
- `test_two_stage_result_exports.py`

`test_two_stage_result_exports.py` now also protects:
- retry-safe Stage 1 upsert behavior by `idempotency_key`;
- retry-safe Stage 2 upsert behavior by `idempotency_key`.

### Architecture guardrails

These tests protect the codebase from legacy assistant contamination:
- `architecture/test_active_geo_file_size_guardrails.py`
- `architecture/test_geo_runtime_cleanup_guardrails.py`

## 6. File Reference

### `tests/test_adk_agent_package_standard.py`

Purpose:
- verifies that agent packages under `src/adk_agents/` follow the company package standard.

Protects:
- consistent agent package layout;
- future maintainability across projects;
- separation between bounded agent contour and backend runtime.

### `tests/test_adk_agent_env_overrides.py`

Purpose:
- verifies that ADK agent identity, model, and description can be overridden through environment variables.

Protects:
- deploy-time configurability for agent identity;
- safe externalization of agent metadata;
- compatibility between `.env` and ADK assembly.

### `tests/test_agent_task_boundaries.py`

Purpose:
- verifies that task-layer prompt assembly does not own agent identity incorrectly.

Protects:
- separation between `adk_agents` and `llm/tasks`;
- prevention of duplicated or drifting agent-role definitions.

### `tests/test_core_runtime_smoke.py`

Purpose:
- smoke tests the active webhook and Pub/Sub runtime contour.

Protects:
- basic FastAPI wiring;
- non-200 failure signaling where required;
- end-to-end ingress/pipeline response behavior.

### `tests/test_entrypoint_payload_contracts.py`

Purpose:
- verifies Telegram and Pub/Sub transport payload contracts after the entrypoint DTO split.

Protects:
- stable ingress DTO behavior;
- base64 Pub/Sub decoding validation;
- compatibility of the public payload import surface.

### `tests/test_confirmation_flow_support.py`

Purpose:
- verifies confirmation-specific job-state and region-selection helpers.

Protects:
- cancelled-job state shaping;
- queued-job state shaping after confirmation;
- authoritative region selection fallback behavior.

### `tests/test_firestore_event_state_machine.py`

Purpose:
- verifies Firestore-backed event/state transition helpers.

Protects:
- persistence-side state transition correctness;
- event processing safety in backend runtime flow.
- start/retry payload contract stability.

### `tests/test_firestore_event_state_machine_updates.py`

Purpose:
- verifies Firestore-backed update and terminal transition payload helpers.

Protects:
- lease renewal payload contract stability;
- completed-step payload shaping;
- completed/failed terminal transition payload behavior.

### `tests/test_firestore_task_state_repository.py`

Purpose:
- verifies the Firestore job/task repository implementation.

Protects:
- task persistence contract behavior;
- backend state management consistency.

### `tests/test_fragment_planner.py`

Purpose:
- verifies parcel-aware fragment planning behavior.

Protects:
- fragment generation logic;
- relation between parcels and produced map fragments;
- regressions in planning assumptions.

### `tests/test_geo_command_parser.py`

Purpose:
- verifies parsing of Telegram command text into backend command intent.

Protects:
- `/new_task` parsing behavior;
- command normalization;
- command routing stability before agent invocation.

### `tests/test_geo_domain_contracts.py`

Purpose:
- verifies important domain contracts and typed model assumptions.

Protects:
- strict contract compatibility across the Geo-AI backend.

### `tests/test_geo_ingress_orchestrator.py`

Purpose:
- verifies the main backend-owned Geo ingress orchestration flow.

Protects:
- confirmation handling;
- preview flow behavior;
- export behavior including zero-finding rows;
- job state transitions;
- integration between use-case steps at the orchestrator level.

### `tests/test_geo_intake_agent.py`

Purpose:
- verifies the runtime intake agent adapter behavior.

Protects:
- structured intake interpretation contract;
- backend interaction with the bounded text-intake agent.

### `tests/test_google_drive_object_storage.py`

Purpose:
- verifies the Google Drive storage adapter.

Protects:
- artifact upload behavior;
- storage contract compliance for source and derived imagery artifacts.

### `tests/test_google_sheets_result_export_settings_provider.py`

Purpose:
- verifies operational export settings loading from Google Sheets.

Protects:
- sheet-driven localization settings;
- fallback behavior when settings are absent.

### `tests/test_google_sheets_result_exporter.py`

Purpose:
- verifies writing review-mode-specific rows to Google Sheets tabs and preserving header/idempotency behavior.

Protects:
- `ChunkReview`, `FragmentReview`, and `ParcelReview` routing;
- header initialization and non-duplication;
- column ordering and idempotency-key presence.

### `tests/test_review_result_row_builder.py`

Purpose:
- verifies the review-mode-specific row builders.

Protects:
- newline-separated address/id lists for chunk and fragment review;
- separation of all addresses versus affected addresses in AI-fragment review;
- parcel review contract fields for address, coordinates, score, confidence, and certainty.

### `tests/test_google_sheets_scoring_config_provider.py`

Purpose:
- verifies scoring config loading from Google Sheets.

Protects:
- rule ingestion;
- threshold/config parsing;
- scoring runtime configurability.

### `tests/test_google_sheets_vision_prompt_config_provider.py`

Purpose:
- verifies vision prompt configuration loading from Google Sheets.

Protects:
- prompt system instructions;
- feature catalog loading;
- rule-surface loading for the vision agent.
- operational parsing helpers for configurable boolean and row mapping behavior.

### `tests/test_gemini_structured_provider.py`

Purpose:
- verifies Gemini structured provider orchestration around schema resolution and model invocation failure handling.

Protects:
- provider-level structured generation flow;
- contract/schema support integration;
- error-result behavior when model invocation fails.

### `tests/test_llm_core_types.py`

Purpose:
- verifies low-level LLM core typed primitives.

Protects:
- transport typing consistency;
- internal request/result type stability.

### `tests/test_llm_geo_vision_analysis_agent.py`

Purpose:
- verifies the runtime vision analysis agent adapter.

Protects:
- structured imagery-analysis contract;
- backend interaction with the bounded vision agent.

### `tests/test_geo_vision_schema_validation.py`

Purpose:
- verifies the strict structured schema for geo vision outputs.

Protects:
- transport contract shape for the vision agent;
- schema validation boundaries before backend processing;
- regression safety for parcel-level findings.

### `tests/test_llm_provider_registry.py`

Purpose:
- verifies provider registration and lookup.

Protects:
- predictable LLM provider availability and resolution.

### `tests/test_llm_service.py`

Purpose:
- verifies backend-owned LLM service orchestration behavior.

Protects:
- non-live short-circuit behavior;
- explicit-provider execution without hidden registry coupling;
- controlled routing error shaping before provider execution.

### `tests/test_llm_transport_executor.py`

Purpose:
- verifies strict and soft-fallback execution behavior in the LLM transport executor.

Protects:
- transport fallback behavior;
- payload sanitization after schema validation;
- orchestration between provider execution and extraction result assembly.

### `tests/test_log_redaction.py`

Purpose:
- verifies sensitive data redaction behavior in logs.

Protects:
- token/secret leakage prevention;
- production logging hygiene.

### `tests/test_provider_routing.py`

Purpose:
- verifies routing decisions between configured LLM providers.

Protects:
- correct provider selection behavior;
- stable runtime dispatch rules.

### `tests/test_structured_logging.py`

Purpose:
- verifies structured JSON logging formatting and managed handler lifecycle behavior.

Protects:
- Cloud Logging JSON payload shape;
- idempotent structured logging bootstrap;
- stable reuse of the managed root handler.

### `tests/test_pubsub_idempotency.py`

Purpose:
- verifies idempotent processing behavior for Pub/Sub event handling.

Protects:
- duplicate-event handling;
- safe retry behavior;
- backend event-processing correctness.

### `tests/test_pubsub_oidc_auth.py`

Purpose:
- verifies Pub/Sub OIDC authentication boundary checks.

Protects:
- route-level trust boundary for Pub/Sub push delivery.

### `tests/test_pubsub_service.py`

Purpose:
- verifies Pub/Sub publish orchestration and message serialization helpers.

Protects:
- normalized ingress payload serialization for Pub/Sub;
- topic/source construction during outbound publish;
- separation between publish orchestration and lower-level payload/client helpers.

### `tests/test_qld_arcgis_parcel_provider.py`

Purpose:
- verifies the ArcGIS parcel adapter.

Protects:
- parcel mapping correctness;
- geometry/address extraction behavior;
- provider-to-domain translation quality.

### `tests/test_qld_arcgis_region_resolver.py`

Purpose:
- verifies the ArcGIS region resolver.

Protects:
- official region lookup behavior;
- backend dependence on authoritative locality resolution.
- fallback query strategy and candidate-name normalization behavior.

### `tests/test_queensland_imagery_provider.py`

Purpose:
- verifies the Queensland imagery adapter.

Protects:
- imagery fetch behavior;
- domain mapping for fetched image frames.

### `tests/test_rate_limiter.py`

Purpose:
- verifies rate limiter behavior across supported limiter implementations.

Protects:
- ingress throttling correctness;
- safe runtime traffic controls.

### `tests/test_result_row_builder.py`

Purpose:
- verifies parcel result row construction.

Protects:
- export row shape;
- localization fields;
- address export field;
- candidate/stage export semantics.

### `tests/test_chunk_map_renderer.py`

Purpose:
- verifies chunk map rendering and chunk-number placement.

Protects:
- chunk label layout;
- chunk map presentation;
- selected chunk map readability.

### `tests/test_runtime_container.py`

Purpose:
- verifies lazy runtime container caching and orchestrator assembly behavior.

Protects:
- composition-root instance reuse per settings object;
- stable lazy construction of the ingress orchestrator;
- readable separation between public accessors and runtime container lifecycle.

### `tests/test_runtime_security.py`

Purpose:
- verifies runtime security-related boundary behavior.

Protects:
- request security checks;
- runtime safety assumptions at entry boundaries.

### `tests/test_scoring_engine.py`

Purpose:
- verifies backend parcel scoring logic.

Protects:
- score calculation;
- stage-1 screening decision assignment;
- backend ownership of prioritization logic.

### `tests/test_settings.py`

Purpose:
- verifies application settings loading and validation.

Protects:
- required env validation;
- safe defaults;
- config normalization behavior.

### `tests/test_structured_extractor.py`

Purpose:
- verifies structured JSON extraction from model responses.

Protects:
- model output parsing reliability;
- backend dependence on strict structured agent output.

### `tests/test_telegram_client.py`

Purpose:
- verifies the low-level Telegram adapter client behavior.

Protects:
- outbound Telegram API integration assumptions.

### `tests/test_timezone_resolver.py`

Purpose:
- verifies deterministic timezone resolution behavior for explicit IANA values and location-based lookup.

Protects:
- normalization and resolution behavior in the timezone service contour;
- stable city/country lookup behavior;
- failure semantics for ambiguous or insufficient location data.

### `tests/test_task_status_messages.py`

Purpose:
- verifies user-visible job status and result message wording.

Protects:
- Telegram/status copy consistency;
- Stage 1 / Stage 2 count presentation;
- chunk-mode progress wording.

### `tests/architecture/test_active_geo_file_size_guardrails.py`

Purpose:
- verifies that active Python source files stay within the project size guardrail.

Protects:
- prevention of new hub-files;
- sustained modular decomposition discipline;
- readability and maintainability of the active backend contour.

### `tests/architecture/test_entrypoint_contract_module_guardrails.py`

Purpose:
- verifies that `src/entrypoints/payloads.py` remains only a compatibility facade instead of turning back into a DTO hub-file.

Protects:
- transport-contract decomposition inside `src/entrypoints`;
- prevention of multi-role ingress payload modules;
- long-term readability of the HTTP boundary layer.

### `tests/architecture/test_entrypoint_policy_module_guardrails.py`

Purpose:
- verifies that `src/entrypoints/policies.py` remains only a compatibility facade instead of turning back into a mixed token/OIDC/idempotency hub.

Protects:
- decomposition of entrypoint policy responsibilities;
- prevention of multi-role authorization modules;
- readability of the security boundary layer.

### `tests/architecture/test_entrypoint_runtime_factory_module_guardrails.py`

Purpose:
- verifies that `src/entrypoints/runtime_dependency_factories.py` remains only a compatibility facade instead of turning back into a mixed adapter-plus-infrastructure factory hub.

Protects:
- composition-root decomposition inside `src/entrypoints`;
- separation between adapter factories and environment-sensitive infra factories;
- readability of runtime wiring.

### `tests/architecture/test_gemini_structured_provider_module_guardrails.py`

Purpose:
- verifies that `src/llm/providers/gemini_structured_provider.py` remains focused on provider orchestration and does not pull contract-resolution helpers back into the same file.

Protects:
- decomposition inside the Gemini provider contour;
- separation between provider runtime flow and contract/schema support helpers;
- readability of the provider implementation layer.

### `tests/architecture/test_log_redaction_module_guardrails.py`

Purpose:
- verifies that `src/utils/log_redaction.py` remains only a compatibility facade instead of turning back into a mixed redaction-plus-policy-plus-hashing hub.

Protects:
- decomposition of runtime redaction responsibilities;
- separation between redaction core, logging policy, and stable hashing;
- readability of the shared `utils` layer.

### `tests/architecture/test_rate_limit_factory_module_guardrails.py`

Purpose:
- verifies that `src/services/rate_limit/factory.py` remains a composition root and does not pull fail-mode policy classes back into the same file.

Protects:
- decomposition inside the rate-limit contour;
- separation between backend selection/orchestration and reusable fail-mode helpers;
- readability of the runtime throttling layer.

### `tests/architecture/test_llm_transport_executor_module_guardrails.py`

Purpose:
- verifies that `src/llm/transport/executor.py` remains an orchestration module and does not pull prompt-building and sanitization helpers back into the same file.

Protects:
- decomposition inside the LLM transport contour;
- separation between execution flow and reusable helper logic;
- readability of the provider-neutral transport layer.

### `tests/architecture/test_llm_service_module_guardrails.py`

Purpose:
- verifies that `src/llm/llm_service.py` remains a thin orchestration module and does not pull runtime-config or result-shaping helpers back into the same file.

Protects:
- decomposition inside the provider-neutral LLM service contour;
- isolation of runtime/provider support helpers;
- readability of backend-owned LLM orchestration.

### `tests/architecture/test_google_sheets_vision_prompt_config_provider_module_guardrails.py`

Purpose:
- verifies that `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py` remains a thin adapter orchestration module and does not pull token-loading, fetch, or row-parsing helpers back into the same file.

Protects:
- decomposition inside the Google Sheets vision-config contour;
- separation between adapter orchestration and reusable fetch/parser helpers;
- readability of customer-editable prompt configuration loading.

### `tests/architecture/test_confirmation_flow_module_guardrails.py`

Purpose:
- verifies that `src/services/geo_processing/confirmation_flow.py` remains a high-level orchestration module and does not pull confirmation-state or region-selection helpers back into the same file.

Protects:
- decomposition inside the confirmation flow contour;
- separation between orchestration and reusable confirmation helpers;
- readability of the confirmation-handling backend path.

### `tests/architecture/test_firestore_event_state_machine_module_guardrails.py`

Purpose:
- verifies that `src/adapters/database/firestore/event_state_machine.py` remains a public entry module and does not pull start/reclaim helper logic back into the same file.

Protects:
- decomposition inside the Firestore event-state contour;
- separation between public state-machine entrypoints and reusable start-support helpers;
- readability of persistence-side processing state control.

### `tests/architecture/test_firestore_event_state_machine_updates_module_guardrails.py`

Purpose:
- verifies that `src/adapters/database/firestore/event_state_machine_updates.py` remains a public transition module and does not pull update payload helpers back into the same file.

Protects:
- decomposition inside the Firestore update-transition contour;
- separation between public transition entrypoints and reusable update-support helpers;
- readability of persistence-side terminal update behavior.

### `tests/architecture/test_runtime_dependencies_module_guardrails.py`

Purpose:
- verifies that `src/entrypoints/runtime_dependencies.py` remains a thin public facade and does not re-own the lazy runtime container implementation.

Protects:
- decomposition inside the runtime composition-root contour;
- separation between public runtime accessors and container lifecycle ownership;
- readability of entrypoint wiring.

### `tests/architecture/test_timezone_resolver_module_guardrails.py`

Purpose:
- verifies that `src/services/timezone/resolver.py` remains focused on resolution flow and does not pull reference registries back into the same file.

Protects:
- separation between timezone reference data and resolution orchestration;
- readability of the timezone service contour;
- prevention of a new shared helper hub.

### `tests/architecture/test_pubsub_service_module_guardrails.py`

Purpose:
- verifies that `src/services/pubsub/pubsub_service.py` remains a thin orchestration layer instead of regaining payload validation, serialization, and client lifecycle responsibilities.

Protects:
- decomposition inside the shared Pub/Sub service contour;
- separation between payload building, publisher client lifecycle, and orchestration;
- readability of the runtime event-publishing layer.

### `tests/architecture/test_structured_logging_module_guardrails.py`

Purpose:
- verifies that `src/utils/structured_logging.py` remains a thin configuration module and does not pull formatter or handler-builder responsibilities back into the same file.

Protects:
- decomposition inside the structured logging contour;
- separation between logging policy and reusable formatter/handler helpers;
- readability of the shared runtime logging layer.

### `tests/architecture/test_qld_arcgis_parcel_provider_module_guardrails.py`

Purpose:
- verifies that `src/adapters/geo_data/qld_arcgis/parcel_provider.py` remains focused on fetch orchestration and does not pull geometry/address mapping helpers back into the same file.

Protects:
- decomposition inside the ArcGIS parcel adapter contour;
- separation between HTTP/page orchestration and provider-field/domain mapping helpers;
- readability of the geo-data adapter layer.

### `tests/architecture/test_qld_arcgis_region_resolver_module_guardrails.py`

Purpose:
- verifies that `src/adapters/geo_data/qld_arcgis/region_resolver.py` remains a thin adapter orchestration module and does not pull query strategy or geometry/domain mapping helpers back into the same file.

Protects:
- decomposition inside the ArcGIS region resolver contour;
- separation between adapter orchestration and reusable query/mapping helpers;
- readability of authoritative region resolution logic.

### `tests/architecture/test_geo_runtime_cleanup_guardrails.py`

Purpose:
- verifies that active Geo runtime files do not re-import legacy assistant contours.

Protects:
- cleanup integrity;
- prevention of accidental regressions into memory-agent/dialog-era code;
- active runtime separation from forbidden legacy modules.

## 7. Where To Add New Tests

Use this rule:

- backend flow changes -> add or update orchestrator/runtime/use-case tests
- pure business decision changes -> add or update domain/use-case tests
- adapter changes -> add or update adapter-specific tests
- agent contour changes -> add or update runtime-agent, ADK, or task-boundary tests
- architecture cleanup rules -> add or update `tests/architecture/` guardrails

Do not:
- mix architecture guardrails into ordinary behavior tests;
- test provider SDK details in domain tests;
- put backend business-flow assertions into low-level adapter test files;
- revive legacy assistant-oriented test files as if they were still active project truth.

## 8. Documentation Rule

For the current test contour:
- this file is the canonical source of truth.

Legacy test-reference docs from the preview-era contour were removed from the repo.

Use this document as the canonical test truth.
