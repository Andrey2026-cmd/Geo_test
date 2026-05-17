# GeoProperty Scout QLD — Project Work Report

This document is the persistent work log for the GeoProperty Scout QLD project. It records completed logical steps, fixed decisions, changed files, verification status, and the next recommended action so future work can resume with full context.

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
