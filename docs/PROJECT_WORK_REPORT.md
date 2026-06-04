# GeoProperty Scout QLD — Project Work Report

This document is the persistent work log for the GeoProperty Scout QLD project. It records completed logical steps, fixed decisions, changed files, verification status, and the next recommended action so future work can resume with full context.

## Current status summary

For the current project truth, use [PROJECT_STATUS_SUMMARY.md](PROJECT_STATUS_SUMMARY.md). The short version is:

- Quork 1 is closed at the architecture and live-backend level.
- Quork 2 is closed at the AI/scoring/export core level.
- Quork 3 is the remaining focus for final demo polish, validation, and handoff packaging.

## 2026-05-22 - Whole-chunk bug-fix pass from live logs, Telegram, Sheets, and Drive evidence

### Step name

Fixed the confirmed production bugs in the whole-chunk conveyor state handling, Stage 1 image-link backfill, and shared-drive folder reuse.

### Summary

Today's work used real evidence instead of assumptions:

- Cloud Run logs from the live backend;
- Telegram whole-chunk conversation;
- CSV exports from Google Sheets;
- current Stage 2 rows for job `geo-a68dfb445a04`.

The live evidence confirmed that the conveyor itself was working, but several production bugs remained around artifacts and final state:

- the Drive adapter could duplicate same-name folders because existing folders were not reliably found in shared drives;
- final Telegram summary could show `Stage 1 processed lot/plans: 0` after a successful whole-chunk run;
- `Stage1Candidates` rows could remain in `uploading` with missing `screening_image_link`;
- `Stage2Review` rows could be exported before Stage 1 upload backfill finished, so `screening_image_link` could be empty there too.

Implementation changes completed:

- shared-drive searches in the Google Drive adapter were hardened so existing folders/files can be found and reused;
- whole-chunk final job state now preserves the Stage 1 counters needed by the final Telegram summary;
- Stage 1 upload backfill is now synchronized into Sheets and in-memory pipeline state before the Stage 2 rows for the same batch are exported;
- regression tests were expanded to assert that:
  - final job state keeps the Stage 1 processed counts;
  - Stage 1 candidate rows reach `uploaded`;
  - Stage 2 rows receive `screening_image_link`.

### Changed files

- `src/adapters/storage/google_drive/drive_storage_adapter.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `tests/test_google_drive_object_storage.py`
- `tests/test_chunk_flow.py`
- `tests/test_two_stage_region_pipeline.py`
- `docs/NEXT_SESSION_HANDOFF_2026-05-22.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `python -m compileall src tests`
- `python -m pytest tests/test_chunk_flow.py tests/test_geo_ingress_orchestrator.py tests/test_task_status_messages.py tests/test_two_stage_region_pipeline.py tests/test_two_stage_result_exports.py tests/test_lot_plan_batch_architecture.py -q`

Latest verification outcome:

- compileall passed
- targeted pytest passed: `50 passed in 1.98s`

### Next recommended step

Run one new live Telegram whole-chunk execution and verify:

1. Drive reuses one region folder instead of creating another duplicate folder with the same name
2. `Stage1Candidates` rows finish with uploaded screening links
3. `Stage2Review` rows include `screening_image_link`
4. final Telegram summary shows the correct processed Stage 1 lot-plan count
5. export language is consistent for the configured language

## 2026-05-21 - Batch-progress UX, lot_plan selection, and docs sync

### Step name

Synced the documentation set with the current batch-oriented whole-chunk flow and the updated Telegram/user-facing review contract.

### Summary

The live backend now reflects the following operational truth:

- whole-chunk processing is backend-owned and deterministic;
- the selected chunk is processed as ordered lot/plan batches of 20 parcels each;
- the AI planner is no longer used to split a selected chunk into whole-chunk execution fragments;
- the client now sees batch progress after each completed batch;
- failed whole-chunk runs expose recovery actions:
  - `retry batch`
  - `restart chunk`
- chunk-level parcel selection uses stable `lot_plan` values instead of temporary local numbering;
- direct cadastral review supports a single `lot_plan`, an address, or multiple targets in one request;
- the chunk selection menu now focuses on execution actions instead of fragment terminology.

Documentation updates made in this pass:

- `README.md` now reflects the current execution-mode flow.
- `docs/PROJECT_STATUS_SUMMARY.md` now reflects the batch conveyor, the progress messages, and the chunk menu truth.
- `docs/PROJECT_SOURCE_REFERENCE.md` now describes the backend-owned lot/plan batching contour and the current geo-processing responsibilities.
- `docs/GOOGLE_SHEETS_CONFIGURATION.md` now keeps the review-mode tabs and internal/debug tabs aligned with the live export contract.
- `docs/TESTS_REFERENCE.md` now covers the batch-progress and lot_plan-oriented orchestration tests.
- `docs/NEXT_SESSION_HANDOFF_2026-05-21.md` was created for the new session handoff truth.

Implementation files touched in this phase:

- `src/domain/jobs/models.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/chunk_mode_flow.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `src/use_cases/task_status/status_messages.py`
- `src/use_cases/task_status/__init__.py`
- `tests/test_task_status_messages.py`
- `tests/test_geo_ingress_orchestrator.py`

### Verification status

Commands run for this step:

- `python -m compileall src tests`
- `pytest tests/test_chunk_flow.py tests/test_two_stage_region_pipeline.py tests/test_task_status_messages.py tests/test_geo_ingress_orchestrator.py -q`

Latest verification outcome:

- compileall passed
- targeted pytest passed: `34 passed`

### Next recommended step

Run one live Telegram smoke test with the current deployed revision:

1. select a region
2. select a chunk
3. run `whole chunk`
4. confirm batch-progress messages are delivered
5. confirm failed-batch recovery actions appear only when `failed_batch_index` is present
6. confirm `lot_plan` / address direct review still works for single and multi-target input
7. confirm Drive and Sheets artifacts still follow the current naming and row contracts

## 2026-05-20 - Google Sheets export split by review mode

### Step name

Replaced the old customer-facing stage-oriented Sheets export with review-mode-specific tabs.

### Summary

The backend now exports customer-facing review results into three independent Google Sheets tabs:

- `whole_chunk -> ChunkReview`
- `ai_fragment -> FragmentReview`
- `cadastral_parcel -> ParcelReview`

Key implementation changes:

- added strict row contracts:
  - `ChunkReviewRow`
  - `FragmentReviewRow`
  - `ParcelReviewRow`
- added dedicated builders in `src/use_cases/result_export/review_mode_row_builder.py`
- extended the Google Sheets exporter with append-or-update logic keyed by `idempotency_key`
- kept `Stage1Candidates` and `Stage2Review` available as internal/debug tabs
- changed `two_stage_region_pipeline.py` to export fragment-level `ChunkReview` rows
- changed `direct_review_pipeline.py` to export `FragmentReview` or `ParcelReview` depending on `selection_mode`
- added direct tests for row builders and tab routing

### Changed files

- `src/domain/jobs/models.py`
- `src/domain/jobs/__init__.py`
- `src/domain/contracts/geo_ports.py`
- `src/use_cases/result_export/__init__.py`
- `src/use_cases/result_export/review_mode_row_builder.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `src/services/geo_processing/chunk_flow.py`
- `src/services/geo_processing/direct_review_pipeline.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `tests/test_google_sheets_result_exporter.py`
- `tests/test_review_result_row_builder.py`
- `tests/test_two_stage_result_exports.py`
- `tests/test_two_stage_region_pipeline.py`
- `tests/test_chunk_flow.py`
- `tests/test_geo_ingress_orchestrator.py`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_STATUS_SUMMARY.md`
- `docs/NEXT_SESSION_HANDOFF_2026-05-20.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `python -m compileall src tests`
- `python -m pytest tests/test_google_sheets_result_exporter.py tests/test_review_result_row_builder.py tests/test_chunk_flow.py tests/test_two_stage_region_pipeline.py tests/test_two_stage_result_exports.py tests/test_geo_ingress_orchestrator.py -q`

Latest verification outcome:

- compileall passed
- targeted pytest passed: `25 passed`

### Next recommended step

Run one live customer flow for each review mode and confirm:

1. `ChunkReview` gets one row per processed fragment
2. `FragmentReview` gets one row for selected AI fragment review
3. `ParcelReview` gets one row for selected cadastral parcel review
4. repeated delivery updates the same row by `idempotency_key`

## 2026-05-20 - Documentation and chunk-mode truth synchronized

### Step name

Synchronized the canonical documentation set with the live tri-mode chunk review flow, the selected-chunk AI puzzle planner, and the current Sheets / Drive export contour.

### Summary

The project documentation now reflects the actual live backend behavior:

- `README.md` now describes the current chunk-selection flow and the three review modes:
  - `whole_chunk`
  - `ai_fragment`
  - `cadastral_parcel`
- `docs/PROJECT_STATUS_SUMMARY.md` now reflects backend-deterministic region chunking and the selected-chunk AI planner role.
- `docs/PROJECT_SOURCE_REFERENCE.md` and `docs/TESTS_REFERENCE.md` now align with the live source tree and test tree.
- `docs/PROJECT_DEVELOPMENT_PLAN.md` now reflects the current three-agent contour and the fact that AI planning is only used inside the selected chunk.
- `docs/GOOGLE_SHEETS_CONFIGURATION.md` now matches the current Stage 1 / Stage 2 sheet schema and buffered Stage 1 candidate flow.
- A fresh handoff document was created for the next session.
- Stale legacy docs were retired so the canonical documents remain the only project truth.

The live runtime truth being documented is:

```text
Telegram -> geo_intake_agent -> official region resolve -> backend deterministic chunk map -> chunk selection -> review mode selection -> whole_chunk / ai_fragment / cadastral_parcel -> Stage 1 + Stage 2 or direct Stage 2 -> Drive / Sheets / Telegram export
```

Region chunking is backend-owned.
AI spatial planning is only used inside the selected chunk.
The vision agent remains the parcel-aware analysis layer.

### Changed files

- `README.md`
- `docs/PROJECT_STATUS_SUMMARY.md`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/PROJECT_DEVELOPMENT_PLAN.md`
- `docs/TESTS_REFERENCE.md`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/NEXT_SESSION_HANDOFF_2026-05-20.md`
- `docs/PROJECT_WORK_REPORT.md`
- `docs/THREE_QUORK_STATUS_REPORT.md`
- `docs/NEXT_SESSION_HANDOFF_2026-05-18.md`

### Verification status

Commands already run during the current work session:

- `python -m compileall src tests`
- `pytest tests/test_geo_command_parser.py tests/test_geo_ingress_orchestrator.py tests/test_chunk_flow.py tests/test_two_stage_region_pipeline.py -q`
- `pytest tests/test_two_stage_result_exports.py tests/test_google_sheets_result_exporter.py -q`

Latest verification outcomes:

- targeted backend flow suite passed: `22 passed`
- Sheets/exporter suite passed: `5 passed`

### Next recommended step

Tomorrow start from the canonical docs and the live chunk review flow:

1. use the README and handoff doc as the primary context
2. verify one live chunk selection end to end
3. confirm that the selected-chunk planner preview matches the Drive artifact
4. confirm that Stage 1 candidate rows and Stage 2 review rows export cleanly
5. continue from the tri-mode chunk routing truth, not the old preview-only contour

## 2026-05-19 - Runtime tuning and canonical docs synchronized with current chunk flow

### Step name

Aligned the project docs with the current manual chunk-driven live backend and tuned the hot-path runtime to reduce analysis noise.

### Summary

The current backend state is now reflected in the canonical project docs:

- `README.md` now describes the live `chunk map build/reuse -> selected chunk execution` contour instead of the older preview-first contour.
- `docs/PROJECT_SOURCE_REFERENCE.md` now includes the current chunk-map and two-stage execution files:
  - `src/services/geo_processing/chunk_flow.py`
  - `src/services/geo_processing/two_stage_region_pipeline.py`
  - `src/adapters/geo_data/chunk_map/pillow_chunk_map_renderer.py`
  - `src/adapters/persistence/*/region_chunk_map_repository.py`
  - `src/use_cases/fragment_processing/chunking.py`
  - `src/use_cases/fragment_processing/candidate_focus.py`

The live runtime path was also tightened to make chunk analysis more stable and less noisy:

- vision prompt configuration is now cached for a bounded TTL instead of being reread from Sheets for every fragment;
- Gemini structured generation now uses a retry backoff for retriable `429` errors;
- the geo vision runtime now enforces a minimum interval between analysis calls;
- stage 1 screening uploads are no longer emitted for every fragment as intermediate Drive clutter;
- chunk-map artifacts are routed to the dedicated chunk-map Drive folder.

### Changed files

- `README.md`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `src/settings.py`
- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py`
- `src/runtime_agents/geo_vision_analysis_agent/llm_geo_vision_analysis_agent.py`
- `src/entrypoints/runtime_adapter_factories.py`
- `src/entrypoints/runtime_container.py`
- `src/llm/providers/gemini_structured_provider.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `tests/test_google_sheets_vision_prompt_config_provider.py`
- `tests/test_gemini_structured_provider.py`
- `tests/test_runtime_container.py`
- `tests/test_two_stage_region_pipeline.py`

### Verification status

Commands run for this step:

- `python -m compileall src tests`
- `pytest tests/test_two_stage_region_pipeline.py tests/test_google_sheets_vision_prompt_config_provider.py tests/test_gemini_structured_provider.py tests/test_runtime_container.py -q`

Latest verification outcome:

- compileall passed
- targeted pytest passed: `9 passed`

### Next recommended step

Tomorrow start with targeted tests on the deployed revision, then validate chunk behavior and vision analysis after the runtime tuning:

1. run backend tests first
2. smoke-check one region chunk flow
3. verify chunk map generation and selected-chunk execution
4. verify stage 1 and stage 2 result export behavior
5. inspect Drive/Sheets output for duplicate or missing artifacts

## 2026-05-19 - Manual chunk-driven execution foundation started

### Step name

Started replacing full-suburb execution assumptions with manual chunk-driven backend foundations.

### Summary

The product direction is now clarified further:

- suburb or region remains the customer-facing request scope;
- backend execution must run by chunk, not by whole suburb;
- chunk progression is manual, not automatic;
- the client must be able to request:
  - region chunk map
  - one chunk
  - multiple selected chunks

Implementation foundation added:

- new geo domain models for `RegionChunk` and `RegionChunkMap`;
- `ProcessingJob` extensions for chunk count, selected chunk IDs, and chunk-map link;
- deterministic backend `build_region_chunk_map(...)` use case;
- initial intake/command contract support for `chunk_ids`;
- command parser support for phrases like `Labrador chunk 1 and 3`.

This is not the final chunk execution flow yet. It is the correct foundation layer needed before rewiring Telegram/backend processing around manual chunk selection.

### Changed files

- `src/domain/geo/models.py`
- `src/domain/geo/__init__.py`
- `src/domain/jobs/models.py`
- `src/use_cases/fragment_processing/chunking.py`
- `src/use_cases/fragment_processing/__init__.py`
- `src/adk_agents/geo_intake_agent/contracts.py`
- `src/adk_agents/geo_intake_agent/prompt_config.py`
- `src/llm/tasks/geo_intake_task.py`
- `src/use_cases/geo_intake/command_parser.py`
- `tests/test_region_chunk_planner.py`
- `tests/test_geo_command_parser.py`
- `docs/PROJECT_DEVELOPMENT_PLAN.md`

### Verification status

Commands planned immediately after this documentation step:

- `pytest tests/test_region_chunk_planner.py tests/test_geo_command_parser.py tests/test_geo_intake_task.py -q`
- `python -m compileall src`

### Next recommended step

Complete the backend execution foundation for manual chunks:

1. chunk map persistence contract
2. chunk map rendering/storage
3. Telegram/backend intent routing for `show chunk map` and `run selected chunks`
4. replace full-region two-stage run entry with selected-chunk execution

## 2026-05-18 - Final production clarification and two-stage region pipeline started

### Step name

Reframed the live product from preview-first export into the final two-stage region screening workflow and started the backend implementation.

### Summary

The product direction is now fixed as final production behavior, not an intermediate MVP contour.

The authoritative workflow is now:

- full-region Stage 1 parcel screening;
- shortlist of candidate parcels only;
- Stage 2 detailed review for shortlisted parcels;
- separate customer-facing Google Sheets tabs:
  - `Stage1Candidates`
  - `Stage2Review`

The final Stage 2 customer-facing status was also clarified:

- it represents AI certainty, not neglect severity;
- the required levels are:
  - `clear_sign`
  - `probable_sign`
  - `human_review`

Implementation work started in code:

- new domain row models for Stage 1 and Stage 2 exports;
- new Stage 2 review result contract;
- new Stage 2 evaluation use case;
- new candidate-focused fragment builder;
- new two-stage backend pipeline entry;
- Google Sheets exporter support for `Stage1Candidates` and `Stage2Review`.

### Changed files

- `src/domain/jobs/models.py`
- `src/domain/jobs/__init__.py`
- `src/domain/scoring/models.py`
- `src/domain/scoring/__init__.py`
- `src/domain/contracts/geo_ports.py`
- `src/use_cases/scoring/stage2_review.py`
- `src/use_cases/scoring/__init__.py`
- `src/use_cases/result_export/stage_row_builder.py`
- `src/use_cases/result_export/__init__.py`
- `src/use_cases/fragment_processing/candidate_focus.py`
- `src/use_cases/fragment_processing/__init__.py`
- `src/services/geo_processing/two_stage_region_pipeline.py`
- `src/services/geo_processing/confirmation_flow.py`
- `src/use_cases/task_status/status_messages.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `tests/test_stage2_review.py`
- `tests/test_two_stage_result_exports.py`
- `docs/PROJECT_DEVELOPMENT_PLAN.md`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/NEXT_SESSION_HANDOFF_2026-05-18.md`

### Verification status

Commands run for this step:

- `pytest tests/test_two_stage_result_exports.py tests/test_stage2_review.py tests/test_geo_domain_contracts.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Risks and blockers

- The old preview-oriented orchestration tests still need full migration to the new Stage 1 / Stage 2 wording and acceptance criteria.
- The current implementation does not yet generate real annotated Stage 2 images.
- Russian localization for the new Stage 2 certainty/reason texts is not yet fully expanded beyond the core sheet contract.

### Next recommended step

Finish migrating orchestration tests and then run a live Cloud Run verification of:

1. full-region Stage 1 candidate export
2. Stage 2 detailed review export
3. Telegram status/result wording for the new two-stage workflow

## 2026-05-17 — Created full roadmap from TZ

### Step name

Created the project development roadmap from the technical specification.

### Summary

Read the documents in `docs/`, especially `docs/tz.txt`, and created a full step-by-step roadmap for implementing the production Geo-AI Queensland property screening system.

The roadmap splits implementation into three paid quorks:

- Quork 1: project cleanup, infrastructure, Telegram connection, region resolving, parcel fetching, fragment planning, Pub/Sub foundation.
- Quork 2: imagery fetching, AI vision analysis, backend scoring, confidence handling, Google Drive storage, Google Sheets export.
- Quork 3: Telegram management completion, final integration, testing, observability, deployment, and handoff.

### Source documents or requirements used

- `docs/tz.txt`.
- `docs/project_description.md`.
- `docs/project_structure.md`.
- `docs/tests_description.md`.
- `AGENTS.md`.
- User requirement: Telegram must be connected in the first quork for early testing.
- User requirement: project must be production-ready enterprise architecture, not MVP.
- User requirement: first implementation step must be cleanup of the old assistant core.

### Architecture decision notes

- The old assistant memory architecture must be removed from the active Geo-AI runtime.
- The project should use two Geo-AI agents: `geo_intake_agent` and `geo_vision_analysis_agent`.
- The old generic `primary_agent` should not remain as a conversational assistant; its useful role is the Geo intake agent.
- Google Sheets is the customer-facing result and scoring-settings surface.
- Google Drive is object storage for source and annotated images.
- Firestore is recommended as internal operational state storage for task state, idempotency, retry state, and Telegram confirmation state.
- Pub/Sub remains the asynchronous processing layer.
- Telegram remains a control and notification channel, not the core of the product.

### Changed files

- `docs/PROJECT_DEVELOPMENT_PLAN.md` was created.
- `AGENTS.md` was updated with the rule requiring a persistent project work report.
- `docs/PROJECT_WORK_REPORT.md` was created.

### Verification status

- No code was changed.
- No test suite was run because this step produced documentation only.
- Manual file creation was completed.

### Risks and blockers

- `docs/secret.txt` contains a live Telegram token and project credential context. The token must be rotated and moved to Secret Manager.
- The repository still contains legacy assistant modules that must be cleaned before implementing Geo-AI logic.
- The current docs and console output show encoding issues in some Russian text; the content is usable, but future documentation should be kept in stable UTF-8.

### Next recommended step

Start Quork 1, Step 1: clean the assistant core from memory agents, memory layer, CRM/lead/dialog-specific runtime, and unrelated tests while preserving neutral infrastructure needed for Geo-AI.

## 2026-05-17 — Quork 1 Step 1/2 started: active runtime cleanup and Geo domain foundation

### Step name

Cleaned active assistant runtime imports and added initial Geo-AI domain contracts.

### Summary

Started implementation of the approved roadmap. The active FastAPI runtime was detached from legacy assistant memory/dialog/CRM orchestration. The application now boots as `GeoProperty Scout QLD Backend`, exposes only active Geo-relevant routes, and routes Pub/Sub messages into a new `GeoIngressOrchestrator` instead of the old `DialogService`.

Added the first set of strict Geo-AI domain models and ports for backend-first implementation:

- geo models;
- imagery and vision finding models;
- scoring models;
- annotation models;
- job/result models;
- Geo-AI processing ports.

### Source documents or requirements used

- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `AGENTS.md`.
- User instruction: start implementation and stop only when manual secret/input work is required.

### Architecture decision notes

- Active runtime must not import `memory_layer`, memory summary services, `DialogService`, CRM services, or lead/dialog use cases.
- Legacy assistant files are not physically deleted yet; they are disconnected from active entrypoints first to reduce blast radius and preserve neutral code until the remaining tests are migrated.
- `/tasks/memory-summary` is no longer included in the active app router.
- `internal_task_routes.py` was converted into an empty deprecated router so accidental imports fail closed without reactivating memory behavior.
- `GeoIngressOrchestrator` is currently a controlled shell; region intake, official resolver, task state, and Telegram replies are wired in later Quork 1 steps.
- Firestore remains planned for operational state/idempotency, but memory-specific Firestore requirements were removed from settings validation.

### Changed files

- `.env.example`.
- `.gitignore`.
- `src/main.py`.
- `src/settings.py`.
- `src/entrypoints/http_routes.py`.
- `src/entrypoints/internal_task_routes.py`.
- `src/entrypoints/pubsub_routes.py`.
- `src/entrypoints/pubsub_pipeline.py`.
- `src/entrypoints/runtime_dependencies.py`.
- `src/entrypoints/telegram_webhook_routes.py`.
- `src/services/geo_processing/__init__.py`.
- `src/services/geo_processing/ingress_orchestrator.py`.
- `src/domain/geo/*`.
- `src/domain/imagery/*`.
- `src/domain/scoring/*`.
- `src/domain/annotation/*`.
- `src/domain/jobs/*`.
- `src/domain/contracts/geo_ports.py`.
- `src/domain/contracts/__init__.py`.
- `tests/test_settings.py`.
- `tests/test_core_runtime_smoke.py`.
- `tests/test_geo_domain_contracts.py`.
- `tests/architecture/test_geo_runtime_cleanup_guardrails.py`.

### Verification status

Commands run:

- `python -c "from src.main import app; print(app.title); print([r.path for r in app.routes])"` passed.
- `pytest tests/test_settings.py -q` passed: 12 passed.
- `pytest tests/test_core_runtime_smoke.py::test_webhook_publish_success_returns_200 tests/test_core_runtime_smoke.py::test_pubsub_success_marks_completed tests/test_core_runtime_smoke.py::test_pubsub_dialog_error_marks_failed tests/test_core_runtime_smoke.py::test_pubsub_failed_retry_reprocessed -q` passed: 4 passed, 1 external deprecation warning.
- `pytest tests/architecture/test_geo_runtime_cleanup_guardrails.py -q` passed: 1 passed.
- `pytest tests/test_geo_domain_contracts.py tests/architecture/test_geo_runtime_cleanup_guardrails.py tests/test_settings.py -q` passed: 16 passed.
- `python -m compileall src` passed.
- Combined targeted verification passed: 15 passed, 1 external deprecation warning.

Full test suite was not run because many legacy assistant memory/dialog/CRM tests still exist and must be migrated or removed as part of the cleanup work.

### Risks and blockers

- Manual blocker: `docs/secret.txt` contains a live Telegram token. `.gitignore` now ignores `docs/secret.txt`, but the token must still be rotated in Telegram BotFather and replaced through Secret Manager.
- Manual blocker: Secret Manager values are required before real Telegram webhook/GCP integration can be completed.
- Remaining technical cleanup: legacy assistant modules still exist outside active runtime and need either removal or quarantine after test coverage is migrated.

### Next recommended step

Manual action first: rotate the Telegram bot token and prepare Secret Manager values. After that, continue Quork 1 with Telegram webhook deployment wiring and official region resolver implementation.

## 2026-05-17 — Quork 1 Step 1 completed: legacy assistant core removed

### Step name

Physically removed legacy assistant memory/dialog/CRM code and stabilized the Geo-AI runtime baseline.

### Summary

Completed the requested project cleanup before continuing with live integrations. The old assistant runtime was removed from the active source tree, including memory agents, primary conversational agent, dialog pipeline, CRM/lead logic, identity-core assistant logic, Google Maps legacy adapter, assistant-specific Firestore stores, and old tests tied to that business domain.

The remaining backend now has a Geo-AI foundation:

- FastAPI app starts as `GeoProperty Scout QLD Backend`.
- Telegram and Pub/Sub entrypoints stay active.
- Pub/Sub routes into `GeoIngressOrchestrator`.
- Only the two target agent packages remain: `geo_intake_agent` and `geo_vision_analysis_agent`.
- LLM task registry contains only `geo_intake_task` and `geo_vision_analysis_task`.
- Firestore code is reduced to generic storage primitives and event state machine support.
- Domain models and ports are aligned with parcel-aware Geo-AI processing.

### Source documents or requirements used

- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `AGENTS.md`.
- User instruction: clean the project from all legacy before continuing with manual secret setup.
- User requirement: keep Pub/Sub, Telegram, Google Sheets, Google Drive, and only the two Geo-AI agents.

### Architecture decision notes

- Memory agents were removed because Geo-AI needs processing state, not conversational long-term memory.
- CRM/lead modules were removed because this project exports parcel-level results, not sales leads.
- The old `primary_agent` was removed because the active text understanding role is now `geo_intake_agent`.
- Firestore was kept only as neutral operational infrastructure for state, idempotency, retry and Pub/Sub event processing.
- Google Sheets and Google Drive remain external result/storage adapters; they are not internal state machines.
- Legacy tests were deleted or rewritten because keeping tests for forbidden assistant behavior would protect the wrong architecture.

### Changed files

- Legacy directories removed under `src/memory_layer`, `src/services/dialog`, `src/services/crm`, `src/services/context`, `src/services/inbound`, `src/use_cases/dialog`, `src/use_cases/lead`, `src/use_cases/memory`, `src/identity_core`, `src/adapters/crm`, `src/adapters/calendar`, `src/adapters/external_apis/google_maps`, and legacy agent folders.
- Legacy LLM task/profile/runtime-agent files removed under `src/llm/tasks/memory`, `src/llm/tasks/primary_agent`, `src/llm/profiles`, `src/runtime_agents/memory_agent`, and `src/runtime_agents/primary_agent`.
- `src/llm/*` updated for Geo-only tasks, schemas, provider routing, and parser contracts.
- `src/settings.py` cleaned from memory/CRM configuration and extended with Geo project settings.
- `src/adapters/database/firestore/storage_primitives.py` reduced to generic Firestore primitives.
- `scripts/architecture_rules.py` updated for Geo architecture checks.
- Remaining tests rewritten around Geo runtime, settings, provider routing, redaction, and domain contracts.

### Verification status

Commands run:

- `rg -n "<legacy patterns>" src tests scripts` completed. Remaining matches are expected guardrail strings and valid `llm_provider` settings references.
- `python -m compileall src` passed.
- `pytest -q` passed: 55 passed.
- `python scripts/check_architecture.py` passed.

### Risks and blockers

- Manual blocker: `docs/secret.txt` contained a live Telegram token earlier in the project context. The token must be rotated in BotFather before production use.
- Manual blocker: real Secret Manager values are required before configuring live Telegram webhook, Google Sheets, Google Drive, Vertex AI, and QLD/ArcGIS integrations.
- Technical next step depends on those secrets only for live integration; local contract/use-case work can continue without secrets if needed.

### Next recommended step

Stop before live integration and perform manual secret preparation: rotate Telegram token, create required Google Cloud Secret Manager entries, and provide non-secret config IDs through environment variables. After that, continue Quork 1 with Telegram webhook wiring and official region resolver implementation.

## 2026-05-18 - Quork 1 infrastructure baseline fixed in project documents

### Step name

Recorded the current GCP, Secret Manager, Firestore, Pub/Sub, Vertex, Google Sheets, and Google Drive baseline.

### Summary

The infrastructure baseline is now fixed in the project documentation based on the already completed manual setup work. The project currently uses:

- GCP project `geoproperty-001`.
- local `gcloud` config `geoproperty`.
- active account `admin@aisoulfabrica.com`.
- Cloud Run target region `europe-west1`.
- Firestore Native in `europe-west1`.
- Pub/Sub topic `geo-property-tasks` and subscription `geo-property-tasks-sub`.
- runtime service account `geoproperty-runtime@geoproperty-001.iam.gserviceaccount.com`.
- Secret Manager secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_WEBHOOK_SECRET`, and `STATUS_ENDPOINT_TOKEN`.
- Google Sheet and Google Drive folder IDs already assigned in local environment.
- Vertex runtime configured for `global` with `gemini-3.1-flash-lite` and `gemini-3.1-pro-preview`.
- QLD ArcGIS and imagery endpoints fixed in local configuration.

This baseline was also reflected in the development roadmap so the next implementation steps start from the actual live infrastructure instead of placeholders that were correct only before the manual setup.

### Source documents or requirements used

- User-provided infrastructure baseline dated 2026-05-18.
- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `AGENTS.md`.

### Architecture decision notes

- Secret Manager remains limited to real secrets only: Telegram bot token, Telegram webhook secret, and status endpoint token.
- Google Sheets ID, Google Drive folder ID, Pub/Sub names, Vertex model names, ArcGIS URLs, and layer IDs remain environment configuration, not secrets.
- Firestore is confirmed as the operational state store and is no longer a pending architectural decision.
- The remaining integration placeholder is `PUBSUB_PUSH_AUDIENCE`, because the Cloud Run URL will only exist after deploy.

### Changed files

- `docs/PROJECT_WORK_REPORT.md`.
- `docs/PROJECT_DEVELOPMENT_PLAN.md`.

### Verification status

Commands run:

- `python -m compileall src` passed.
- `pytest -q` passed: 55 passed.
- `python scripts/check_architecture.py` passed.

### Risks and blockers

- `PUBSUB_PUSH_AUDIENCE` is still a placeholder until the first Cloud Run deploy returns the service URL.
- Secret values remain outside the repository by design and must continue to be sourced through Secret Manager in runtime environments.
- The infrastructure baseline is ready, but Telegram webhook wiring and official region resolver implementation are still pending application work.

### Next recommended step

Continue Quork 1 application implementation on top of the fixed infrastructure baseline: Telegram webhook deployment wiring, official region resolver adapter, and Firestore-backed task state for the first real end-to-end Telegram test.

## 2026-05-18 - Quork 1 application baseline: command flow and Firestore task state

### Step name

Implemented the first live application control loop on top of the prepared infrastructure baseline.

### Summary

The Geo-AI runtime now performs backend-owned Telegram command handling inside the Pub/Sub processing path instead of only accepting messages as a shell.

New baseline behavior:

- `/start` sends an onboarding response.
- `/help` sends supported commands.
- `/new_task <suburb>` creates a `ProcessingJob` with status `queued`.
- plain text like `Carrara` is treated as an implicit new task request.
- `/status` returns the latest stored task for the current chat.
- `/result` returns the current result state of the latest task.

Operational task state now has a concrete repository layer:

- Firestore-backed repository for real runtime.
- in-memory repository for tests and local fallback when Firestore is unavailable.

This is still Quork 1 foundation work. The system now has a real control loop, but not yet the official region resolver, parcel fetching, fragment planning, or vision pipeline.

### Source documents or requirements used

- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- User instruction to continue implementation.
- Infrastructure baseline fixed on 2026-05-18.

### Architecture decision notes

- Command parsing was moved into `use_cases/geo_intake` so Telegram text routing does not become embedded inside the orchestrator.
- Telegram-visible response formatting was separated into `use_cases/task_status` to keep the orchestrator from becoming a formatting hub.
- Firestore task state is backend-owned operational persistence, not customer-facing reporting storage.
- The runtime container now decides between Firestore and in-memory task state repositories based on environment/runtime availability.

### Changed files

- `src/services/geo_processing/ingress_orchestrator.py`.
- `src/entrypoints/runtime_dependencies.py`.
- `src/domain/contracts/geo_ports.py`.
- `src/adapters/messaging/telegram/telegram_messaging_adapter.py`.
- `src/adapters/persistence/firestore/task_state_repository.py`.
- `src/adapters/persistence/inmemory/task_state_repository.py`.
- `src/services/runtime/system_clock.py`.
- `src/use_cases/geo_intake/telegram_command_parser.py`.
- `src/use_cases/task_status/telegram_status_messages.py`.
- `docs/CLOUD_RUN_DEPLOYMENT.md`.
- test files for command parsing and ingress orchestration.

### Verification status

Commands run:

- `python -m compileall src`
- `pytest -q`
- `python scripts/check_architecture.py`

### Risks and blockers

- Real Telegram and Pub/Sub live validation still requires the first Cloud Run deployment.
- `PUBSUB_PUSH_AUDIENCE` still depends on the final Cloud Run URL.
- Task state is real, but official region resolution and downstream Geo-AI execution are still pending.

### Next recommended step

Deploy Cloud Run, bind the final `PUBSUB_PUSH_AUDIENCE`, register the Telegram webhook, and run the first real Telegram command test against the deployed runtime. After that, implement official region resolver and confirmation flow.

## 2026-05-18 - Vision prompt/config architecture fixed in project documents

### Step name

Fixed the target architecture for editable vision prompts without breaking the backend contract.

### Summary

The project documentation now fixes the preferred enterprise solution for `geo_vision_analysis_agent` prompt evolution.

The key decision is:

- the backend-to-agent output contract stays fixed;
- the customer may extend detection behavior through Google Sheets;
- the customer may not change the JSON transport shape expected by backend.

This means the editable surface is a Sheets-driven feature catalog and vision prompt configuration, not an editable response schema.

The documented target model is:

- `VisionPromptSystem` tab for the base system instruction;
- `VisionFeatureCatalog` tab for editable detection targets such as `broken_fence`, `damaged_roof`, `junk`, `tarp`, and other future features;
- `VisionRules` tab for ambiguity, ignore, and review rules.

The backend remains responsible for:

- loading the config from Sheets;
- validating it with strict Pydantic contracts;
- composing the final prompt;
- validating agent output;
- quarantining unknown features;
- scoring only validated catalog features;
- rendering annotations generically from `image_zone` plus catalog labels.

### Source documents or requirements used

- User clarification on 2026-05-18 about editable customer-managed image scanning instructions.
- `docs/tz.txt`.
- `AGENTS.md`.
- `docs/PROJECT_DEVELOPMENT_PLAN.md`.

### Architecture decision notes

- Prompt extensibility must not mean schema extensibility.
- New features are added as catalog records, not as new top-level JSON fields.
- Annotation must be backend-owned and generic, so a new feature from Sheets does not require a new hardcoded drawing branch.
- Unknown `feature_key` values must not crash the pipeline; they go into controlled quarantine and are excluded from final scoring until catalog validation passes.

### Changed files

- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `docs/PROJECT_WORK_REPORT.md`.

### Verification status

- Documentation only.
- No code changed in this step.
- No runtime verification required for this step.

### Risks and blockers

- The Google Sheets structure now needs dedicated tabs for vision prompt/config management before the full Quork 2 implementation.
- The future Sheets adapter must enforce strict validation so customer edits do not silently degrade runtime behavior.

### Next recommended step

After the current deploy test is confirmed, implement Quork 2 using this fixed architecture:

- Sheets-driven vision prompt/config loader.
- fixed `geo_vision_analysis_agent` transport contract.
- unknown-feature quarantine.
- backend-owned generic annotation.
- backend scoring and Sheets export.

## 2026-05-18 - Quork 2 live integration reached preview-result stage

### Step name

Integrated preview-level vision/scoring/export path and stabilized Telegram outbound failure behavior.

### Summary

The project moved beyond Quork 1 infrastructure and imagery baseline into the first real Quork 2 execution contour.

Implemented and/or integrated:

- multimodal image transport into the Gemini structured provider;
- Sheets-driven vision prompt/config loading;
- internal `geo_vision_analysis_agent`;
- backend scoring engine;
- Google Sheets `Results` exporter;
- preview-level `vision -> scoring -> result rows` path;
- job-state fields for preview export visibility;
- non-fatal Telegram outbound delivery policy.

The most important reliability fix in this step was changing Telegram delivery failure semantics.

Before the fix:

- backend could finish useful work;
- Telegram `sendMessage` could return `502` or a network timeout;
- the exception propagated out of the orchestrator;
- `/pubsub` returned `500`;
- Pub/Sub retried the same event again;
- duplicate side effects became possible.

After the fix:

- Telegram outbound reply failures are treated as recoverable delivery failures;
- backend stores `telegram_delivery_failed` in the job error list;
- the Pub/Sub event completes instead of retry-looping;
- already completed backend side effects are not replayed only because Telegram had a temporary outage.

### Source documents or requirements used

- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- User requirement: backend must remain the owner of logic, agents only interpret/analyze.
- User requirement: Telegram-facing behavior must be customer-friendly, but analysis must stay internal.
- User requirement: vision prompt/config must be editable via Google Sheets without breaking the backend contract.
- Live runtime behavior observed through Cloud Run logs and Telegram tests.

### Architecture decision notes

- Vision prompt/config is now implemented as a Sheets-driven config surface over a fixed backend transport contract.
- Preview result export is currently integrated as a controlled first slice of Quork 2, not yet full region batch execution.
- Telegram outbound delivery failure must not define the success/failure of the entire geo event once backend side effects were already committed.
- The backend still owns validation, scoring, export, and job state; the vision agent remains a structured analyzer only.

### Changed files

Representative files touched during this step:

- `src/llm/core/request.py`
- `src/llm/tasks/helpers/task_request_builder.py`
- `src/llm/providers/gemini_structured_provider.py`
- `src/llm/tasks/geo_vision_analysis_task.py`
- `src/domain/vision_config/*`
- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py`
- `src/runtime_agents/geo_vision_analysis_agent/*`
- `src/adapters/spreadsheets/google_sheets/scoring_config_provider.py`
- `src/use_cases/result_export/row_builder.py`
- `src/adapters/spreadsheets/google_sheets/result_exporter.py`
- `src/entrypoints/runtime_dependencies.py`
- `src/services/geo_processing/ingress_orchestrator.py`
- `src/domain/jobs/models.py`
- `src/use_cases/task_status/status_messages.py`
- `tests/test_geo_ingress_orchestrator.py`

### Verification status

Commands run during this work:

- `python -m compileall src`
- `pytest -q`
- `python scripts/check_architecture.py`

Latest local verification status:

- `pytest -q` passed: 100 passed.
- `python -m compileall src` passed.
- `python scripts/check_architecture.py` passed.

### Live validation status

Live confirmation path is now working without Pub/Sub retry loops:

- `/new_task Merrimac`
- confirmation prompt delivered
- `YES`
- task confirmed
- region resolved
- parcels fetched
- fragments planned
- source image uploaded to Google Drive
- Pub/Sub completion observed in logs

Observed live confirmation output:

- `Parcels fetched: 3790`
- `Fragments planned: 4003`
- `Source image: https://drive.google.com/file/d/13CWL8pFRs3QAPhPYFwoV1LpdsWM3qAcR/view`
- `Preview result rows: 0`

### Risks and blockers

The current blocker is no longer infrastructure failure. It is now a quality/debug blocker:

1. `Preview result rows: 0`
2. `Fragments planned: 4003` for `3790` parcels

Interpretation:

- preview vision/scoring/export path now completes far enough to report zero rows;
- the exact drop-off point needs more observability;
- current fragment planner is overly aggressive and is creating too many fragments.

Likely next technical causes to inspect:

- no findings returned by vision;
- findings filtered out before scoring;
- scoring thresholds eliminated all rows;
- preview fragment selection did not pick a fragment with exportable evidence;
- fragment planner created an inefficient near-per-parcel fragmentation pattern.

### Next recommended step

Resume with two focused tasks:

1. Add explicit observability for preview analysis:
   - count of findings returned by vision;
   - count after filtering;
   - count after scoring;
   - count of rows exported.
2. Tune the edge-safe fragment planner so the fragment count drops materially below the current `4003` while preserving close residential preview quality.

After those fixes, repeat the live test and continue toward:

- first non-zero `Results` row;
- annotation;
- annotated image upload;
- broader fragment batch execution beyond preview-only mode.

## 2026-05-18 - Results export localization moved into Google Sheets SystemSettings

### Step name

Added a customer-editable Google Sheets configuration surface for export language.

### Summary

The `Results` export language is no longer a code-only or deploy-only setting.

A dedicated Google Sheets settings provider now reads `result_export_language` from the `SystemSettings` tab and uses it during parcel row export. The backend currently supports:

- `ru`
- `en`

Russian remains the safe default fallback.

The provider was hardened so the pipeline does not fail if `SystemSettings` is missing or not yet created. In that case the backend logs a fallback event and continues exporting in Russian.

Documentation for the spreadsheet operating surface was added as a dedicated project document.

### Source documents or requirements used

- User requirement: non-technical operators must be able to change export language without touching code.
- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `AGENTS.md`.

### Architecture decision notes

- Export language is presentation configuration, not domain logic and not scoring logic.
- Therefore it belongs in a dedicated customer-editable Sheets tab, not inside the scoring tables and not inside runtime code paths as a hardcoded constant.
- `SystemSettings` is the correct place for future non-domain presentation settings.
- Missing `SystemSettings` must degrade safely to `ru`, because localization is optional but processing continuity is mandatory.

### Changed files

- `src/adapters/spreadsheets/google_sheets/result_export_settings_provider.py`
- `src/services/geo_processing/ingress_orchestrator.py`
- `src/entrypoints/runtime_dependencies.py`
- `src/domain/contracts/geo_ports.py`
- `src/domain/contracts/__init__.py`
- `src/adapters/spreadsheets/google_sheets/__init__.py`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/PROJECT_DEVELOPMENT_PLAN.md`
- `docs/PROJECT_WORK_REPORT.md`
- related tests for Sheets settings provider and orchestrator wiring

### Verification status

Commands run:

- `pytest tests/test_google_sheets_result_export_settings_provider.py tests/test_result_row_builder.py tests/test_geo_ingress_orchestrator.py tests/test_google_sheets_result_exporter.py tests/test_settings.py tests/test_scoring_engine.py tests/test_google_sheets_scoring_config_provider.py tests/test_google_sheets_vision_prompt_config_provider.py -q`
- `python -m compileall src`

Latest local verification status:

- targeted pytest passed: `30 passed`
- compileall passed

### Risks and blockers

- The `SystemSettings` tab still has to be created manually in the live spreadsheet if the operator wants active language switching from the sheet.
- Only export row language is controlled here for now; Telegram user-facing texts still use the current code-side wording.

### Next recommended step

Create the `SystemSettings` tab in the live spreadsheet and set:

- `result_export_language | ru`

Then confirm one more live preview run and verify that newly appended `Results` rows appear in the chosen language.

## 2026-05-18 - Two-stage parcel screening and address export requirement fixed in plan

### Step name

Recorded the product decision for two-stage parcel screening and address enrichment.

### Summary

The screening logic was clarified at the product level:

- stage 1 must perform broad candidate screening across parcels;
- stage 2 must spend deeper analysis effort only on parcels that look problematic enough to escalate.

The candidate-selection signal set was fixed for stage 1:

- trees overhanging roofs or outbuildings;
- green / dark / empty pool;
- strong overgrowth;
- rubbish / storage clutter;
- tarp / temporary structure;
- poor roof condition;
- 3+ vehicles;
- general appearance of neglect.

The customer-facing spreadsheet was also recognized as incomplete without an address field. `parcel_id` alone is not sufficient for manual follow-up, so address enrichment is now part of the target export contract.

### Source documents or requirements used

- User product clarification on 2026-05-18.
- `docs/PROJECT_DEVELOPMENT_PLAN.md`.
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`.

### Architecture decision notes

- Two-stage screening is a backend workflow decision, not a free-form agent behavior.
- The Google Sheets prompt/rules surface may guide the agent, but the backend remains responsible for when a parcel is only screened versus deeply reviewed.
- Address export is part of the customer action surface and must be treated as a first-class output field.

### Changed files

- `docs/PROJECT_DEVELOPMENT_PLAN.md`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

- Documentation-only step.
- No runtime code changed in this step.

### Next recommended step

Update the live Google Sheets vision instruction surface so the agent is explicitly guided toward two-stage candidate screening, then implement:

1. address enrichment for export
2. stage-1 candidate flagging
3. stage-2 detailed candidate review

## 2026-05-18 - Documentation normalized around one canonical source reference

### Step name

Rebuilt project documentation to match the real Geo-AI backend and removed legacy skeleton ambiguity.

### Summary

The repository documentation was normalized so that project structure is now described from one canonical document instead of several stale assistant-era files.

What was done:

- `README.md` was rewritten from the old assistant skeleton baseline to the actual GeoProperty Scout QLD product.
- `docs/PROJECT_SOURCE_REFERENCE.md` was created as the canonical source reference for the current working `src/` tree.
- The new source reference now contains:
  - a project description;
  - the current `src/` tree;
  - folder responsibilities;
  - file responsibilities inside each working folder.
- Legacy structural documents were retired and replaced with explicit pointer notices:
  - `docs/project_description.md`
  - `docs/project_structure.md`
  - `docs/tests_description.md`

### Source documents or requirements used

- User request on 2026-05-18 to consolidate documentation into one clear project/source document.
- Real current `src/` tree in the repository.
- Existing project docs in `docs/`.

### Architecture decision notes

- One structural source of truth is required to avoid future divergence between code and documentation.
- A new engineer should be able to open one document and understand what exists in `src/`, where it lives, and why it exists.
- Retiring stale docs is safer than leaving them partially correct, because partially correct structural docs create enterprise maintenance risk.

### Changed files

- `README.md`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/project_description.md`
- `docs/project_structure.md`
- `docs/tests_description.md`

### Verification status

- Documentation-only step.
- Verified the resulting Markdown files locally after rewrite.

### Next recommended step

Keep all future structural documentation changes synchronized through `docs/PROJECT_SOURCE_REFERENCE.md` and avoid reviving parallel project-structure documents.

## 2026-05-18 - Test documentation normalized around one canonical tests reference

### Step name

Rebuilt the test documentation contour so the active `tests/` tree is documented from one canonical source.

### Summary

The repository now has a dedicated test reference document that maps the real active test contour instead of relying on a stale assistant-era file.

What was done:

- `docs/TESTS_REFERENCE.md` was created as the canonical reference for the working `tests/` tree.
- The new test reference includes:
  - the role of the test contour;
  - the active `tests/` tree;
  - groupings by runtime, adapters, agents/LLM, domain/use-case logic, and architecture guardrails;
  - file-by-file responsibility descriptions.
- `docs/tests_description.md` was converted into a legacy pointer that now directs readers to the canonical test reference.
- `README.md` was updated so test documentation is discoverable from the main project entry document.

### Source documents or requirements used

- User request on 2026-05-18 to standardize documentation around one clear project standard.
- Real current `tests/` tree in the repository.
- Existing `docs/tests_description.md` legacy state.

### Architecture decision notes

- Test documentation must mirror the same single-source-of-truth discipline as source-code documentation.
- A clean enterprise repository should make it obvious which tests protect backend flow, adapters, agents, and architecture guardrails.
- Architectural cleanup guardrails are important enough to be documented as a first-class test category, not left implicit.

### Changed files

- `docs/TESTS_REFERENCE.md`
- `docs/tests_description.md`
- `README.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

- Documentation-only step.
- Verified the resulting Markdown files locally after rewrite.

### Next recommended step

When new tests are added, update `docs/TESTS_REFERENCE.md` in the same change so test documentation does not drift away from the active repository state.

## 2026-05-18 - Active runtime cleanup and file-size guardrails enforced

### Step name

Decomposed oversized backend modules and added architecture enforcement to stop hub-files from returning.

### Summary

A cleanup pass was completed on the heaviest active backend files.

Main runtime changes:

- `src/services/geo_processing/ingress_orchestrator.py` was split into smaller backend-owned modules:
  - `messaging.py`
  - `new_task_flow.py`
  - `confirmation_flow.py`
  - `preview_pipeline.py`
- `src/settings.py` was slimmed down by moving runtime bootstrap helpers into:
  - `src/settings_runtime.py`
- Firestore event-processing state logic was decomposed into:
  - `src/adapters/database/firestore/event_state_machine_support.py`
  - `src/adapters/database/firestore/event_state_machine_updates.py`
- Gemini structured provider support logic was decomposed into:
  - `src/llm/providers/gemini_structured_support.py`

Architecture protection added:

- `tests/architecture/test_active_geo_file_size_guardrails.py` now prevents active Python files from silently exceeding the project size guardrail.

### Source documents or requirements used

- Global and project AGENTS rules on anti-spaghetti structure and decomposition.
- User instruction to fully normalize the project and remove hub-files / double-role files.

### Architecture decision notes

- The orchestrator should coordinate, not inline every step of the flow.
- Firestore event state support logic should be separated from terminal state updates.
- Provider helper logic should not live inside the provider class when it can be extracted into reusable support functions.
- Structural standards are not reliable unless they are enforced by tests.

### Changed files

- `src/services/geo_processing/ingress_orchestrator.py`
- `src/services/geo_processing/messaging.py`
- `src/services/geo_processing/new_task_flow.py`
- `src/services/geo_processing/confirmation_flow.py`
- `src/services/geo_processing/preview_pipeline.py`
- `src/settings.py`
- `src/settings_runtime.py`
- `src/adapters/database/firestore/event_state_machine.py`
- `src/adapters/database/firestore/event_state_machine_support.py`
- `src/adapters/database/firestore/event_state_machine_updates.py`
- `src/llm/providers/gemini_structured_provider.py`
- `src/llm/providers/gemini_structured_support.py`
- `tests/architecture/test_active_geo_file_size_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

- `pytest tests/test_geo_ingress_orchestrator.py tests/test_core_runtime_smoke.py tests/test_fragment_planner.py tests/test_result_row_builder.py tests/test_scoring_engine.py -q`
- `pytest tests/test_settings.py tests/test_firestore_event_state_machine.py tests/test_llm_provider_registry.py tests/test_geo_ingress_orchestrator.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup on medium-sized active files such as `entrypoints/runtime_dependencies.py`, `entrypoints/payloads.py`, and `use_cases/fragment_processing/planner.py`, but only where decomposition improves responsibility clarity instead of creating artificial fragmentation.

## 2026-05-18 - Entrypoint payload contracts split by transport responsibility

### Step name

Decomposed the entrypoint payload hub into dedicated transport contract modules.

### Summary

`src/entrypoints/payloads.py` was previously acting as a mixed transport contract hub for:

- Telegram webhook DTOs
- Pub/Sub DTOs and decoding
- shared ingress request parsing helpers
- a deprecated internal-task DTO

That shape violated the project rule that one module should own one clear responsibility. The entrypoint contract surface is now split into dedicated modules:

- `src/entrypoints/ingress_payload_support.py`
- `src/entrypoints/telegram_payloads.py`
- `src/entrypoints/pubsub_payloads.py`
- `src/entrypoints/internal_task_payloads.py`

`src/entrypoints/payloads.py` remains only as a thin compatibility facade so existing imports do not break.

Routes and adapter consumers were updated to import concrete transport modules directly instead of continuing to rely on the old hub file.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti rules.
- User instruction to normalize the whole project to one consistent enterprise standard.

### Architecture decision notes

- Telegram DTOs and Pub/Sub DTOs are different ingress contours and should not share one ownership file.
- Shared request-body parsing belongs in a neutral ingress support module, not inside a transport-specific DTO file.
- The deprecated internal task DTO should remain isolated so assistant-era compatibility does not pollute active Geo-AI ingress code.
- A compatibility facade is acceptable only when it stops being a working hub and becomes a stable import bridge.

### Changed files

- `src/entrypoints/ingress_payload_support.py`
- `src/entrypoints/telegram_payloads.py`
- `src/entrypoints/pubsub_payloads.py`
- `src/entrypoints/internal_task_payloads.py`
- `src/entrypoints/payloads.py`
- `src/entrypoints/telegram_webhook_routes.py`
- `src/entrypoints/pubsub_routes.py`
- `src/adapters/messaging/telegram/telegram_handler.py`
- `tests/test_entrypoint_payload_contracts.py`
- `tests/architecture/test_entrypoint_contract_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_entrypoint_payload_contracts.py tests/test_core_runtime_smoke.py tests/architecture/test_entrypoint_contract_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `9 passed`
- compileall passed

### Next recommended step

Continue structural cleanup in the same style on the next real multi-role boundary, with preference for `entrypoints/runtime_dependencies.py` or any remaining mixed-responsibility module that still serves as a hub instead of a clean contour.

## 2026-05-18 - Entrypoint policies split into token, OIDC, and idempotency contours

### Step name

Decomposed the entrypoint policy hub into dedicated security and idempotency modules.

### Summary

`src/entrypoints/policies.py` previously mixed five distinct concerns:

- shared-secret token validation
- loopback/public status authorization
- Pub/Sub OIDC verification
- internal service-to-service OIDC verification
- idempotency key normalization

That was a classic boundary-layer hub file with multiple unrelated roles. The module was decomposed into:

- `src/entrypoints/token_policies.py`
- `src/entrypoints/oidc_policies.py`
- `src/entrypoints/idempotency_policies.py`

`src/entrypoints/policies.py` now remains only as a compatibility facade. Active runtime consumers were switched to direct imports from the new modules.

As part of the same cleanup, `src/services/pubsub/pubsub_service.py` was moved off the old payload facade and now imports the concrete Pub/Sub payload contract directly.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to fully normalize the project structure and remove hub files.

### Architecture decision notes

- Token-based webhook/status authorization and Google-issued OIDC verification are different security contours and should not share one ownership file.
- Idempotency key normalization is not an authorization concern and should not live in the same module as auth policies.
- A compatibility facade is acceptable only when real runtime callers no longer depend on it as the active implementation surface.

### Changed files

- `src/entrypoints/token_policies.py`
- `src/entrypoints/oidc_policies.py`
- `src/entrypoints/idempotency_policies.py`
- `src/entrypoints/policies.py`
- `src/entrypoints/telegram_webhook_routes.py`
- `src/entrypoints/status_routes.py`
- `src/entrypoints/pubsub_routes.py`
- `src/entrypoints/pubsub_pipeline.py`
- `src/services/pubsub/pubsub_service.py`
- `tests/test_runtime_security.py`
- `tests/test_pubsub_oidc_auth.py`
- `tests/test_pubsub_idempotency.py`
- `tests/architecture/test_entrypoint_policy_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_runtime_security.py tests/test_pubsub_oidc_auth.py tests/test_pubsub_idempotency.py tests/test_core_runtime_smoke.py tests/architecture/test_entrypoint_policy_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `24 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining mixed-responsibility active module, with preference for `src/services/pubsub/pubsub_service.py` or `src/entrypoints/runtime_dependency_factories.py` if further contour separation materially improves readability and ownership clarity.

## 2026-05-18 - Runtime dependency factories split by adapter and infrastructure ownership

### Step name

Decomposed runtime dependency factories into separate adapter and infrastructure contours.

### Summary

`src/entrypoints/runtime_dependency_factories.py` previously mixed:

- adapter and agent builders
- environment-sensitive task repository selection
- ingress rate limiter construction

That made one file responsible for both stable runtime adapter wiring and environment-dependent infrastructure policy.

The module is now split into:

- `src/entrypoints/runtime_adapter_factories.py`
- `src/entrypoints/runtime_infra_factories.py`

`src/entrypoints/runtime_dependency_factories.py` now remains only as a compatibility facade, while `src/entrypoints/runtime_dependencies.py` imports directly from the concrete factory modules.

### Source documents or requirements used

- Global and project `AGENTS.md` one-file-one-responsibility rules.
- User instruction to continue full enterprise cleanup without stopping at partial normalization.

### Architecture decision notes

- Adapter construction and environment-sensitive infrastructure selection are different ownership contours.
- The composition root should read as runtime assembly, not as a bucket of unrelated builders.
- A compatibility facade is acceptable only when real runtime wiring no longer depends on it directly.

### Changed files

- `src/entrypoints/runtime_adapter_factories.py`
- `src/entrypoints/runtime_infra_factories.py`
- `src/entrypoints/runtime_dependency_factories.py`
- `src/entrypoints/runtime_dependencies.py`
- `tests/architecture/test_entrypoint_runtime_factory_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_core_runtime_smoke.py tests/architecture/test_entrypoint_runtime_factory_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `6 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining active module where role boundaries are still mixed, with preference for `src/services/pubsub/pubsub_service.py` or another active runtime helper if decomposition yields clearer ownership instead of cosmetic fragmentation.

## 2026-05-18 - Settings contract helpers extracted from the main settings module

### Step name

Separated settings normalization and validation helpers from `src/settings.py`.

### Summary

`src/settings.py` still mixed three concerns:

- typed settings schema
- field-level normalization helpers
- cross-field runtime validation rules

The runtime logging/bootstrap side had already been moved earlier into `src/settings_runtime.py`, but the main settings file still carried too much contract-helper logic. That helper layer is now extracted into:

- `src/settings_contract_support.py`

`src/settings.py` now keeps the typed settings model and the public load entry surface, while delegating normalization and cross-field validation to the dedicated support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and readability rules.
- User instruction to continue enterprise cleanup across the whole project, not only entrypoints.

### Architecture decision notes

- The main settings module should primarily describe configuration shape and loading entry points.
- Reusable normalization and validation helpers are a separate contract-support concern and should not keep inflating the root settings file.
- This cleanup reduces the blast radius of future config changes and keeps the root config layer easier to read for new developers.

### Changed files

- `src/settings.py`
- `src/settings_contract_support.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_settings.py tests/architecture/test_active_geo_file_size_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `10 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining active module with mixed responsibility, with preference for `src/services/pubsub/pubsub_service.py`, `src/utils/log_redaction.py`, or another active helper where decomposition materially improves readability and ownership clarity.

## 2026-05-18 - Log redaction helpers split into redaction core, logging policy, and stable hashing

### Step name

Decomposed the shared log redaction utility into separate runtime concerns.

### Summary

`src/utils/log_redaction.py` previously mixed:

- text redaction patterns
- recursive structure redaction
- log-record mutation policy
- root logging filter installation
- stable chat-id hashing

That made one utility file responsible for both redaction primitives and runtime logging policy wiring.

The utility layer is now split into:

- `src/utils/redaction_support.py`
- `src/utils/logging_redaction_policy.py`
- `src/utils/stable_hashing.py`

`src/utils/log_redaction.py` now remains only as a compatibility facade. Active runtime consumers were switched to import the specific helper modules they actually use.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to continue enterprise cleanup through the whole active source tree.

### Architecture decision notes

- Redaction primitives and logging-policy wiring are different responsibilities.
- Stable hashing for log-safe identifiers is not itself a redaction-policy concern and should not live in the same ownership module.
- Shared utility modules should stay readable because they are touched by multiple runtime contours.

### Changed files

- `src/utils/redaction_support.py`
- `src/utils/logging_redaction_policy.py`
- `src/utils/stable_hashing.py`
- `src/utils/log_redaction.py`
- `src/settings_runtime.py`
- `src/entrypoints/telegram_webhook_routes.py`
- `src/adapters/messaging/telegram/telegram_client.py`
- `src/adapters/database/firestore/firestore_client_factory.py`
- `src/llm/vertex/vertex_errors.py`
- `tests/architecture/test_log_redaction_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_log_redaction.py tests/test_settings.py tests/architecture/test_log_redaction_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `19 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining active module with mixed responsibility, with preference for `src/services/pubsub/pubsub_service.py` or another small but shared helper where decomposition improves ownership clarity more than it increases file count.

## 2026-05-18 - Pub/Sub publish helpers split into orchestration, payload building, and client lifecycle

### Step name

Decomposed the shared Pub/Sub publish helper into separate runtime concerns.

### Summary

`src/services/pubsub/pubsub_service.py` previously mixed:

- normalized payload validation
- payload serialization
- channel identity/source derivation
- publisher client lifecycle
- publish orchestration

That made a small file do several different jobs inside one shared runtime contour.

The Pub/Sub helper layer is now split into:

- `src/services/pubsub/payload_builder.py`
- `src/services/pubsub/publisher_client.py`
- `src/services/pubsub/pubsub_service.py`

`pubsub_service.py` now stays as the thin orchestration surface, while validation/serialization and cached client lifecycle live in dedicated modules.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep pushing full enterprise cleanup across the active runtime.

### Architecture decision notes

- Payload validation/serialization is not the same responsibility as client lifecycle.
- Shared event-publishing helpers should stay easy to audit because they sit on the transport boundary between webhook ingress and background processing.
- Thin orchestration modules make failures and ownership easier to reason about than mixed helper hubs.

### Changed files

- `src/services/pubsub/payload_builder.py`
- `src/services/pubsub/publisher_client.py`
- `src/services/pubsub/pubsub_service.py`
- `tests/test_pubsub_service.py`
- `tests/architecture/test_pubsub_service_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_pubsub_service.py tests/test_core_runtime_smoke.py tests/architecture/test_pubsub_service_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `8 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining shared active module where multiple roles are still mixed, with preference for `src/services/timezone/resolver.py` or another helper where decomposition improves ownership clarity instead of only moving lines around.

## 2026-05-18 - Timezone resolver split into resolution flow and reference-data support

### Step name

Separated timezone resolution orchestration from timezone reference data and normalization helpers.

### Summary

`src/services/timezone/resolver.py` previously mixed:

- country alias registry
- city alias registry
- city/country timezone registry
- token normalization
- IANA validation
- resolution orchestration

That made one shared service file own both reference data and business flow.

The timezone contour is now split into:

- `src/services/timezone/resolver.py`
- `src/services/timezone/resolver_support.py`

The resolver now owns only deterministic resolution flow, while alias/reference registries and normalization helpers live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep pushing cleanup across the active runtime and shared helper contours.

### Architecture decision notes

- Reference data and lookup orchestration are different responsibilities even when both are deterministic.
- Shared resolution services should stay readable because they become default integration points for future surfaces.
- Adding an explicit test anchor for the timezone contour prevents it from remaining an unowned helper area.

### Changed files

- `src/services/timezone/resolver.py`
- `src/services/timezone/resolver_support.py`
- `tests/test_timezone_resolver.py`
- `tests/architecture/test_timezone_resolver_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_timezone_resolver.py tests/architecture/test_timezone_resolver_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `5 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining shared active module where roles are still mixed, with preference for `src/domain/context_validation.py` or another high-reuse helper if decomposition improves ownership clarity more than it increases indirection.

## 2026-05-18 - LLM transport executor split into orchestration and reusable support helpers

### Step name

Separated the LLM transport executor flow from its prompt-building and sanitization helpers.

### Summary

`src/llm/transport/executor.py` previously mixed:

- provider fallback orchestration
- soft-prompt construction
- validated payload sanitization
- raw response truncation

That made one transport file own both execution flow and reusable helper logic.

The transport contour is now split into:

- `src/llm/transport/executor.py`
- `src/llm/transport/executor_support.py`

The executor now keeps orchestration responsibility, while soft-prompt construction and payload-sanitization utilities live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing the project toward one consistent enterprise standard.

### Architecture decision notes

- Execution flow and reusable helper logic are different concerns even inside the same transport contour.
- The provider-neutral transport layer is shared by multiple future tasks, so keeping the executor thin reduces future coupling.
- Restoring a direct test anchor for the executor is important because the repository previously only showed an old compiled artifact for this contour.

### Changed files

- `src/llm/transport/executor.py`
- `src/llm/transport/executor_support.py`
- `tests/test_llm_transport_executor.py`
- `tests/architecture/test_llm_transport_executor_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_llm_transport_executor.py tests/architecture/test_llm_transport_executor_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `3 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining shared active module where multiple roles are still mixed, with preference for `src/domain/context_validation.py` only if a real separation point emerges, otherwise move to the next higher-signal helper rather than decomposing models for appearance only.

## 2026-05-18 - Rate limit factory split into composition root and fail-mode support

### Step name

Separated rate limiter composition from fail-mode and unavailable-backend policy helpers.

### Summary

`src/services/rate_limit/factory.py` previously mixed:

- backend selection logic
- synthetic unavailable-limiter behavior
- fail-mode wrapper policy

That made one throttling module own both composition-root behavior and reusable policy classes.

The rate-limit contour is now split into:

- `src/services/rate_limit/factory.py`
- `src/services/rate_limit/factory_support.py`

The factory now stays focused on selecting and constructing the active limiter, while fail-mode and unavailable-backend helpers live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to continue structural normalization across the active runtime.

### Architecture decision notes

- Backend selection/orchestration and reusable fail-mode policy are different responsibilities.
- The runtime throttling contour is shared by multiple entrypoints, so keeping the factory thin reduces future coupling.
- Direct tests on the factory-policy layer are necessary because this contour affects ingress protection and failure semantics.

### Changed files

- `src/services/rate_limit/factory.py`
- `src/services/rate_limit/factory_support.py`
- `src/services/rate_limit/__init__.py`
- `tests/test_rate_limiter.py`
- `tests/architecture/test_rate_limit_factory_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_rate_limiter.py tests/architecture/test_rate_limit_factory_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `5 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining shared active module only where a real responsibility split exists; otherwise preserve dense contract modules and move to the next higher-signal helper or adapter.

## 2026-05-18 - ArcGIS parcel provider split into fetch orchestration and mapping support

### Step name

Separated ArcGIS parcel fetching from geometry mapping and address enrichment helpers.

### Summary

`src/adapters/geo_data/qld_arcgis/parcel_provider.py` previously mixed:

- HTTP paging/fetch orchestration
- ArcGIS polygon-to-domain geometry mapping
- best-available address enrichment

That made one adapter file own both transport interaction and reusable provider-field/domain mapping helpers.

The parcel adapter contour is now split into:

- `src/adapters/geo_data/qld_arcgis/parcel_provider.py`
- `src/adapters/geo_data/qld_arcgis/parcel_provider_support.py`

The provider now stays focused on paged ArcGIS fetch flow and parcel assembly, while geometry mapping and address construction live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to continue full structural normalization across active adapters and runtime helpers.

### Architecture decision notes

- HTTP/page orchestration and provider-field mapping are different adapter responsibilities.
- Parcel geometry and address enrichment helpers are reusable enough to justify their own support layer.
- The ArcGIS parcel adapter is part of a customer-visible output path because `address_text` reaches exported results, so its mapping behavior must stay easy to audit.

### Changed files

- `src/adapters/geo_data/qld_arcgis/parcel_provider.py`
- `src/adapters/geo_data/qld_arcgis/parcel_provider_support.py`
- `tests/architecture/test_qld_arcgis_parcel_provider_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_qld_arcgis_parcel_provider.py tests/architecture/test_qld_arcgis_parcel_provider_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `2 passed`
- compileall passed

### Next recommended step

Continue cleanup on the next remaining active module only where a real separation point exists; otherwise keep dense but coherent modules intact and move to the next higher-signal contour.

## 2026-05-18 - Gemini structured provider split into provider orchestration and contract support

### Step name

Separated Gemini provider runtime flow from its contract/schema resolution helpers.

### Summary

`src/llm/providers/gemini_structured_provider.py` previously mixed:

- retry/orchestration flow
- response schema resolution
- contract-kind resolution
- task payload validation

That made one provider file own both runtime orchestration and contract-support helper logic.

The Gemini provider contour is now split into:

- `src/llm/providers/gemini_structured_provider.py`
- `src/llm/providers/gemini_structured_contract_support.py`

The provider now keeps runtime invocation and retry orchestration, while contract-kind resolution, response-schema resolution, and payload validation live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing active provider and transport contours to one enterprise standard.

### Architecture decision notes

- Provider runtime flow and contract/schema support are different responsibilities.
- The Gemini structured provider is a central integration point for agent execution, so keeping it thin reduces future coupling and review cost.
- Restoring a direct test anchor for the provider contour is important because the repository previously only showed a compiled leftover for that test surface.

### Changed files

- `src/llm/providers/gemini_structured_provider.py`
- `src/llm/providers/gemini_structured_contract_support.py`
- `tests/test_gemini_structured_provider.py`
- `tests/architecture/test_gemini_structured_provider_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_gemini_structured_provider.py tests/architecture/test_gemini_structured_provider_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed: `3 passed`
- compileall passed

### Next recommended step

Continue cleanup only on the next active module with an actual responsibility split, not on dense but coherent contract modules. Prioritize modules that still mix orchestration with reusable helper logic.

## 2026-05-18 - LLM service split into orchestration and runtime support helpers

### Step name

Separated backend LLM task orchestration from runtime-config, provider-resolution, and result-shaping helpers.

### Summary

`src/llm/llm_service.py` previously mixed:

- backend-owned task execution flow
- runtime mode/model shaping
- provider-resolution support
- routing error shaping
- provider error result shaping

That made one provider-neutral backend file own both orchestration and reusable support logic.

The LLM service contour is now split into:

- `src/llm/llm_service.py`
- `src/llm/llm_service_support.py`

The service now stays focused on task execution flow, while runtime configuration, provider selection, and normalized error-result shaping live in the support module.

An additional cleanup was made in the same step: when an explicit provider is injected, the runtime config no longer performs a redundant provider-registry lookup. That removes hidden coupling from test and adapter-owned execution paths.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing active backend and agent-support contours to one enterprise standard.

### Architecture decision notes

- The backend-owned LLM service should read as orchestration code first, not as a helper hub.
- Runtime config shaping and error result shaping are reusable support concerns that should not live in the execution flow file.
- Explicit dependency injection must not trigger unnecessary provider-registry resolution because that creates hidden coupling and makes the runtime path harder to reason about.

### Changed files

- `src/llm/llm_service.py`
- `src/llm/llm_service_support.py`
- `tests/test_llm_service.py`
- `tests/architecture/test_llm_service_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_llm_service.py tests/architecture/test_llm_service_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only where an active module still mixes orchestration with reusable helper logic or transport/policy concerns.

## 2026-05-18 - Structured logging split into configuration policy and reusable formatter helpers

### Step name

Separated structured logging bootstrap policy from JSON formatter and managed-handler helpers.

### Summary

`src/utils/structured_logging.py` previously mixed:

- Cloud JSON formatter implementation
- managed stdout handler discovery/building
- root structured logging configuration policy

That made one shared runtime utility own both reusable formatter/handler logic and root logger configuration behavior.

The contour is now split into:

- `src/utils/structured_logging.py`
- `src/utils/structured_logging_support.py`

The main module now stays focused on root logger configuration policy, while the JSON formatter and managed-handler lifecycle helpers live in the support module. Public compatibility is preserved: `CloudJsonFormatter` remains importable from `src.utils.structured_logging`.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing shared runtime contours to one company standard.

### Architecture decision notes

- Shared logging configuration is high-reuse runtime code and should not become a new helper hub.
- Formatter implementation and handler lifecycle helpers are reusable concerns distinct from root logging policy.
- A direct test anchor is required so structured logging behavior is not only verified indirectly through settings bootstrap.

### Changed files

- `src/utils/structured_logging.py`
- `src/utils/structured_logging_support.py`
- `tests/test_structured_logging.py`
- `tests/architecture/test_structured_logging_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_structured_logging.py tests/architecture/test_structured_logging_module_guardrails.py tests/test_settings.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only on the next active module where a real responsibility split still exists.

## 2026-05-18 - Runtime dependencies split into lazy container and public facade

### Step name

Separated runtime composition-root container ownership from public entrypoint runtime accessors.

### Summary

`src/entrypoints/runtime_dependencies.py` previously mixed:

- lazy runtime container implementation
- dependency caching lifecycle
- public entrypoint accessor functions

That made one entrypoint-facing module own both composition-root internals and the public facade consumed by routes.

The contour is now split into:

- `src/entrypoints/runtime_container.py`
- `src/entrypoints/runtime_dependencies.py`

The new container module owns lazy dependency lifecycle and caching. The public module now stays a thin facade that exposes the small set of runtime accessors used by entrypoints.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing composition-root and runtime wiring contours to one company standard.

### Architecture decision notes

- Entry routes should depend on a small public accessor surface, not on the full lazy container implementation.
- Composition-root lifecycle code is a different responsibility from public accessor wiring.
- A direct test anchor is required because runtime container behavior was previously only exercised indirectly through route smoke tests.

### Changed files

- `src/entrypoints/runtime_container.py`
- `src/entrypoints/runtime_dependencies.py`
- `tests/test_runtime_container.py`
- `tests/architecture/test_runtime_dependencies_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_runtime_container.py tests/architecture/test_runtime_dependencies_module_guardrails.py tests/test_core_runtime_smoke.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only where an active module still mixes public facade behavior with internal lifecycle/helper ownership.

## 2026-05-18 - Google Sheets vision prompt provider split into orchestration and support helpers

### Step name

Separated Sheets vision-config adapter orchestration from token/fetch/parser helper logic.

### Summary

`src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py` previously mixed:

- Google auth token loading
- Sheets HTTP fetch logic
- row parsing and config shaping
- adapter orchestration

That made one Sheets adapter file own both runtime transport details and reusable parsing helpers.

The contour is now split into:

- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py`
- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider_support.py`

The provider now stays focused on orchestrating the three tab reads and returning the domain config. Token loading, range fetch helpers, and row/config parsing now live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing adapter contours to one company standard.

### Architecture decision notes

- Customer-editable prompt configuration is a high-change operational surface, so its adapter must stay easy to audit.
- Token loading, HTTP fetch helpers, and row parsing are different responsibilities from adapter orchestration.
- A guardrail is important here because config adapters tend to regress into “one file does everything” modules.

### Changed files

- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider.py`
- `src/adapters/spreadsheets/google_sheets/vision_prompt_config_provider_support.py`
- `tests/test_google_sheets_vision_prompt_config_provider.py`
- `tests/architecture/test_google_sheets_vision_prompt_config_provider_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_google_sheets_vision_prompt_config_provider.py tests/architecture/test_google_sheets_vision_prompt_config_provider_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup on the next remaining adapter or use-case module only where transport/query logic is still mixed with reusable mapping or parsing helpers.

## 2026-05-18 - ArcGIS region resolver split into orchestration and query/mapping helpers

### Step name

Separated official ArcGIS region resolver orchestration from query strategy and domain mapping helpers.

### Summary

`src/adapters/geo_data/qld_arcgis/region_resolver.py` previously mixed:

- candidate-name normalization
- ArcGIS query URL and where-clause strategy
- fallback query execution
- geometry/domain mapping
- adapter orchestration

That made one authoritative geo-data adapter own both transport/query details and reusable mapping helpers.

The contour is now split into:

- `src/adapters/geo_data/qld_arcgis/region_resolver.py`
- `src/adapters/geo_data/qld_arcgis/region_resolver_support.py`

The resolver now stays focused on orchestration. Query strategy, fallback lookup execution, candidate normalization, and domain boundary mapping now live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing remaining active adapter contours to one company standard.

### Architecture decision notes

- Official region resolution is a critical authoritative boundary and must stay easy to audit.
- Query strategy and geometry/domain mapping are different responsibilities from adapter orchestration.
- A guardrail is important here because geo-data adapters tend to regrow into fetch-plus-mapping hub files.

### Changed files

- `src/adapters/geo_data/qld_arcgis/region_resolver.py`
- `src/adapters/geo_data/qld_arcgis/region_resolver_support.py`
- `tests/test_qld_arcgis_region_resolver.py`
- `tests/architecture/test_qld_arcgis_region_resolver_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_qld_arcgis_region_resolver.py tests/architecture/test_qld_arcgis_region_resolver_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only on the next remaining use-case or adapter module where orchestration is still mixed with reusable mapping or parsing helpers.

## 2026-05-18 - Firestore event state machine split into public entry flow and start-support helpers

### Step name

Separated Firestore event start/reclaim support logic from the public event state-machine entry module.

### Summary

`src/adapters/database/firestore/event_state_machine.py` previously mixed:

- public start-processing entry flow
- initial payload shaping
- retry payload shaping
- stale-reclaim transaction logic
- existing-state decision evaluation

That made one persistence module own both public state-machine entrypoints and reusable start/reclaim helper logic.

The contour is now split into:

- `src/adapters/database/firestore/event_state_machine.py`
- `src/adapters/database/firestore/event_state_machine_start_support.py`

The public module now stays focused on the start-processing entry flow, while payload shaping, stale-reclaim behavior, and existing-state evaluation live in the start-support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing remaining active persistence contours to one company standard.

### Architecture decision notes

- Persistence state-machine entry surfaces should stay easy to audit because they guard idempotency and duplicate-event safety.
- Start/reclaim helper logic is distinct from the public entrypoint surface and should not live in the same file.
- A guardrail is useful here because persistence modules often regress into dense transition hubs over time.

### Changed files

- `src/adapters/database/firestore/event_state_machine.py`
- `src/adapters/database/firestore/event_state_machine_start_support.py`
- `tests/test_firestore_event_state_machine.py`
- `tests/architecture/test_firestore_event_state_machine_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_firestore_event_state_machine.py tests/architecture/test_firestore_event_state_machine_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only where an active use-case or persistence module still mixes public orchestration with reusable helper logic.

## 2026-05-18 - Firestore event updates split into public transitions and update-support helpers

### Step name

Separated Firestore event update/terminal transition support logic from the public update transition module.

### Summary

`src/adapters/database/firestore/event_state_machine_updates.py` previously mixed:

- public lease renew / complete / fail / step-mark transition entrypoints
- owner/status guard logic
- lease renewal payload shaping
- completed-step payload shaping
- completed/failed terminal payload shaping

That made one persistence transition module own both public transition entrypoints and reusable update payload helpers.

The contour is now split into:

- `src/adapters/database/firestore/event_state_machine_updates.py`
- `src/adapters/database/firestore/event_state_machine_update_support.py`

The public module now stays focused on transition entrypoints. Owner/status gating and payload shaping for lease renewals, completed steps, and terminal states now live in the update-support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing the remaining active Firestore persistence contour to one company standard.

### Architecture decision notes

- Persistence transition entrypoints should stay easy to audit because they sit on the idempotency and failure-recovery boundary.
- Update payload shaping is a different responsibility from the public transition API.
- A direct test anchor is useful here because this support logic was previously only exercised indirectly through runtime flow tests.

### Changed files

- `src/adapters/database/firestore/event_state_machine_updates.py`
- `src/adapters/database/firestore/event_state_machine_update_support.py`
- `tests/test_firestore_event_state_machine_updates.py`
- `tests/architecture/test_firestore_event_state_machine_updates_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_firestore_event_state_machine_updates.py tests/architecture/test_firestore_event_state_machine_updates_module_guardrails.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only where a remaining use-case or runtime module still mixes public orchestration with reusable helper logic.

## 2026-05-19 - Manual chunk flow and agent-driven ingress completed

### Work completed

- Backend chunk processing is now manual-first:
  - suburb -> persistent chunk map
  - explicit client-selected chunk(s)
  - stage 1 screening only inside selected chunk
  - stage 2 only for candidate parcels from that chunk
- Added persistent `RegionChunkMap` / `RegionChunk` state, chunk map repository adapters, and a backend chunk map renderer.
- Added region-specific chunk status tracking (`not_started`, `completed`, `partial`, `failed`).
- Converted `geo_intake_agent` from fuzzy suburb normalization only into a backend intent translator.
- Natural-language ingress now routes through structured intents such as:
  - `show_chunk_map`
  - `run_chunks`
  - `show_status`
  - `show_result`
  - `help`
- Chunk maps now render over the real Queensland imagery background instead of a schematic whiteboard-only layout.
- Chunk map artifacts are routed to a dedicated Google Drive folder through `GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID`.

### Architecture decision notes

- Telegram is now only a transport surface; backend remains the owner of orchestration, chunk state, and execution.
- `geo_intake_agent` interprets human language, while backend validates, resolves official regions, loads persisted chunk maps, and executes selected chunks.
- Automatic full-suburb progression is intentionally not part of the runtime path.

### Verification status

Commands run for this step:

- `pytest tests/test_geo_ingress_orchestrator.py tests/test_geo_intake_agent.py tests/test_geo_intake_task.py tests/test_runtime_container.py tests/test_region_chunk_planner.py tests/test_geo_command_parser.py tests/test_two_stage_region_pipeline.py -q`
- `python -m compileall src tests`

Latest verification outcome:

- targeted pytest passed
- compileall passed

## 2026-05-18 - ADK agent identity now supports environment overrides

### Step name

Externalized ADK agent identity/model/description overrides into environment variables.

### Summary

`src/adk_agents/geo_intake_agent/agent.py` and `src/adk_agents/geo_vision_analysis_agent/agent.py` previously hardcoded agent name, model, and description inside the ADK assembly file.

That made agent identity less configurable than the rest of the project runtime.

The ADK assembly now reads optional environment overrides for:

- agent name;
- agent model;
- agent description.

This keeps the bounded agent contour compatible with `.env`-driven deployment while preserving safe defaults in code.

### Source documents or requirements used

- Global and project `AGENTS.md` rules about environment-driven configuration and no hardcoded runtime metadata.
- User requirement to make the two agent packages configurable in `.env` like the rest of the project.

### Architecture decision notes

- ADK agent identity is still owned by the bounded agent contour, but it no longer has to be code-only.
- Environment overrides improve deploy-time flexibility without moving business logic out of the agent package.
- The change keeps the agent contour compatible with existing deploy and local-debug workflows.

### Changed files

- `src/adk_agents/geo_intake_agent/agent.py`
- `src/adk_agents/geo_vision_analysis_agent/agent.py`
- `.env.example`
- `tests/test_adk_agent_env_overrides.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_adk_agent_env_overrides.py tests/test_adk_agent_package_standard.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

If you want, mirror the same overrides into the live `.env` or keep them only in `.env.example` as the deploy template.

## 2026-05-18 - ADK agent deploy variables documented in the project env template

### Step name

Added the two ADK agents' deploy-time identity overrides to the project environment template and deploy docs.

### Summary

The ADK agent contour now exposes optional environment overrides for:

- intake agent name, model, description;
- vision agent name, model, description;
- shared ADK project/region/staging bucket variables.

These values are now documented in:

- `.env.example`
- `README.md`
- `docs/CLOUD_RUN_DEPLOYMENT.md`

### Source documents or requirements used

- User request to keep agent-related configuration in `.env`.
- Existing project standard that deploy-time metadata should be environment-driven when possible.

### Architecture decision notes

- ADK deploy configuration should be readable as a standard env template.
- Identity overrides help keep the agent contour configurable without changing the agent contracts.
- Documentation and env templates should stay in sync with code-level defaults.

### Changed files

- `.env.example`
- `README.md`
- `docs/CLOUD_RUN_DEPLOYMENT.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `rg -n "GEO_ADK_PROJECT_ID|GEO_INTAKE_AGENT_NAME|GEO_VISION_ANALYSIS_AGENT_NAME|ADK agent config|Agent deploy template" README.md docs/CLOUD_RUN_DEPLOYMENT.md .env.example`

Latest verification outcome:

- template and docs are in sync

### Next recommended step

If needed, mirror the same block into the live `.env` file on this machine as the final local deploy convenience step.

## 2026-05-18 - Confirmation flow split into orchestration and support helpers

### Step name

Separated confirmation reply orchestration from confirmation-specific state and region-selection helpers.

### Summary

`src/services/geo_processing/confirmation_flow.py` previously mixed:

- YES/NO and option-based branching
- cancelled-job state shaping
- authoritative region fallback selection
- queued-job state shaping
- region reload and preview execution orchestration

That made one backend confirmation module own both orchestration and reusable confirmation helpers.

The contour is now split into:

- `src/services/geo_processing/confirmation_flow.py`
- `src/services/geo_processing/confirmation_flow_support.py`

The flow module now stays focused on orchestration, while confirmation-specific job-state and region-selection helpers live in the support module.

### Source documents or requirements used

- Global and project `AGENTS.md` anti-spaghetti and one-file-one-responsibility rules.
- User instruction to keep normalizing remaining active backend orchestration contours to one company standard.

### Architecture decision notes

- Confirmation handling is part of the live backend command flow, so the orchestration surface should stay easy to read.
- Confirmation-specific job-state shaping and region-selection fallback are reusable helper concerns, not orchestration concerns.
- A direct test anchor is important because confirmation handling is one of the highest-signal user-facing backend flows.

### Changed files

- `src/services/geo_processing/confirmation_flow.py`
- `src/services/geo_processing/confirmation_flow_support.py`
- `tests/test_confirmation_flow_support.py`
- `tests/architecture/test_confirmation_flow_module_guardrails.py`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`
- `docs/PROJECT_WORK_REPORT.md`

### Verification status

Commands run for this step:

- `pytest tests/test_confirmation_flow_support.py tests/architecture/test_confirmation_flow_module_guardrails.py tests/test_geo_ingress_orchestrator.py -q`
- `python -m compileall src`

Latest verification outcome:

- targeted pytest passed
- compileall passed

### Next recommended step

Continue cleanup only where a remaining use-case or runtime module still mixes public orchestration with reusable helper logic.
