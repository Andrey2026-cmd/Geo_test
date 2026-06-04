# GeoProperty Scout QLD — Project Development Roadmap

## 0. Preparation: what must be connected before implementation

### Google Cloud project

- Project ID: `geo-project-498406`.
- Local `gcloud` config: `geoproperty`.
- Active Google account: `admin@aisoulfabrica.com`.
- Required runtime: Cloud Run.
- Required async layer: Pub/Sub.
- Required secrets layer: Secret Manager.
- Required AI layer: Vertex AI / Gemini Vision.
- Required service account: Cloud Run runtime service account with least-privilege IAM.
- Current Cloud Run target region: `europe-west1`.
- ADC quota project: `geo-project-498406`.

Current runtime service account:

- `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`.

Current runtime IAM roles:

- `roles/aiplatform.user`.
- `roles/datastore.user`.
- `roles/logging.logWriter`.
- `roles/pubsub.publisher`.
- `roles/pubsub.subscriber`.
- `roles/secretmanager.secretAccessor`.

Required Google APIs:

- Cloud Run API.
- Cloud Resource Manager API.
- Secret Manager API.
- Pub/Sub API.
- Vertex AI API.
- Google Sheets API.
- Google Drive API.
- Firestore API.
- IAM API.
- Logging API.

Enabled APIs in the current baseline:

- `cloudresourcemanager`.
- `secretmanager`.
- `run`.
- `logging`.
- `sheets`.
- `drive`.
- `aiplatform`.
- `pubsub`.
- `firestore`.
- `iam`.

### Secrets required in Secret Manager

- `TELEGRAM_BOT_TOKEN`.
- `TELEGRAM_WEBHOOK_SECRET`.
- `STATUS_ENDPOINT_TOKEN`.

Current Secret Manager status:

- `TELEGRAM_BOT_TOKEN`: version 1 enabled.
- `TELEGRAM_WEBHOOK_SECRET`: version 1 enabled.
- `STATUS_ENDPOINT_TOKEN`: version 1 enabled.

These values are configuration, not secrets, and should remain in `.env` or deployment env vars:

- `GOOGLE_SHEETS_SPREADSHEET_ID`.
- `GOOGLE_DRIVE_OUTPUT_FOLDER_ID`.
- `VERTEX_PROJECT`.
- `VERTEX_LOCATION`.
- `VERTEX_TEXT_MODEL`.
- `VERTEX_VISION_MODEL`.
- `PUBSUB_TOPIC_NAME`.
- `PUBSUB_SUBSCRIPTION_ID`.
- `PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL`.
- `PUBSUB_PUSH_AUDIENCE`.
- `QLD_ARCGIS_BASE_URL`.
- `QLD_REGION_LAYER_ID`.
- `QLD_PARCEL_LAYER_ID`.
- `QLD_IMAGERY_EXPORT_URL`.

### Immediate security cleanup

- Telegram secrets have been moved into Secret Manager.
- `.env` must not be treated as a source of truth for production secrets.
- `.env.example` should contain only placeholder names, never real IDs or tokens.

### Google Sheets structure to prepare

Create one spreadsheet with these tabs:

- `Results`: final parcel-level rows.
- `SystemSettings`: customer-editable non-domain export and presentation settings.
- `ScoringRules`: editable feature weights, thresholds, enabled flags, minimum confidence.
- `PriorityThresholds`: high / medium / low priority score thresholds.
- `RunSettings`: batch limits, fragment settings, pilot suburbs, output toggles.
- `RunLog`: human-readable processing summary, not the authoritative state store.
- `VisionPromptSystem`: backend-loaded system instruction for the vision agent.
- `VisionFeatureCatalog`: editable feature catalog used to extend what the vision agent should detect.
- `VisionRules`: editable ambiguity / ignore / review rules for image interpretation.

### Vision prompt and contract decision

The customer may extend what the vision agent looks for, but must not be able to break the backend contract.

Decision:

- Keep one fixed backend-to-agent transport contract.
- Make the editable part a Google Sheets-driven detection catalog, not a free-form output schema.
- Allow the customer to add or disable detection targets such as `broken_fence`, `damaged_roof`, `tarp`, `junk`, `overgrown_yard`, or similar features through Sheets.
- Do not allow the customer to change the JSON output shape, required fields, coordinate schema, or parcel-level structure.

What is editable in Sheets:

- `feature_key`.
- `feature_label`.
- `category`.
- `enabled`.
- `prompt_description`.
- `examples`.
- `negative_examples`.
- `annotation_label`.
- `score_weight`.
- `min_confidence`.

What is fixed in code:

- parcel-level output structure.
- finding object structure.
- `image_zone` schema.
- confidence field types and ranges.
- backend scoring pipeline shape.
- backend annotation pipeline shape.

Required behavior:

- Backend loads `VisionPromptSystem`, `VisionFeatureCatalog`, and `VisionRules` through a Sheets adapter.
- Backend validates the config with strict Pydantic models.
- Backend composes the final vision prompt from the validated config.
- `geo_vision_analysis_agent` may only return findings inside the fixed transport contract.
- New customer-defined features must still arrive through the same fields, especially `feature_key`, `confidence`, `evidence_description`, and `image_zone`.

Fallback safety:

- Unknown `feature_key` values must not crash the pipeline.
- Unknown features go into a quarantine / unmapped bucket for audit.
- Backend must not include unknown features in final scoring until they are present in the validated feature catalog.

Annotation rule:

- Annotation must be generic and backend-owned.
- Backend renders bbox/polygon evidence using `image_zone`.
- Labels come from the validated catalog, for example `annotation_label` or `feature_label`.
- Adding a new feature in Sheets must not require a new hardcoded drawing branch in code.

### Two-stage parcel selection decision

The parcel screening workflow must be split into two backend-owned stages.

Stage 1: candidate screening

- Backend sends parcel-aware fragments for broad screening.
- The vision agent does not try to produce the final customer report for every parcel in the region.
- The first task is to identify candidate parcels that look problematic enough for deeper review.
- Candidate-selection features at this stage are:
  - trees overhanging roofs or outbuildings;
  - green / dark / empty pool;
  - strong overgrowth;
  - rubbish / storage clutter;
  - tarp / temporary structure;
  - poor roof condition;
  - 3+ vehicles;
  - general appearance of neglect.

Stage 2: detailed candidate review

- Backend focuses follow-up analysis only on candidate parcels from stage 1.
- The second pass produces higher-value parcel findings, scoring inputs, annotations, and customer-facing export rows.
- Non-candidate parcels are not the main review target and should not consume the same deep-analysis budget.
- Stage 2 uses candidate-focused imagery: one target parcel plus adjacent context parcels.
- The target parcel remains the primary review subject even when adjacent parcels are visible in the same image.

Final customer-facing status semantics

- The final Stage 2 status is not neglect severity.
- It is AI certainty about the detected issue.
- Required final certainty levels are:
  - `clear_sign`
  - `probable_sign`
  - `human_review`
- Meaning:
  - `clear_sign`: AI sees the problem clearly and has minimal doubt.
  - `probable_sign`: AI sees likely evidence, but some error risk remains.
  - `human_review`: AI cannot confidently determine what it sees or cannot confidently assign the signal to the parcel.

Final export decision

- Clean parcels screened out at Stage 1 do not go into the final customer-facing spreadsheet tabs.
- They remain backend-internal diagnostics only.
- Stage 1 and Stage 2 customer-facing data must be written to separate spreadsheet tabs, not mixed into one sheet.
- The previous preview-only contour is no longer the target product behavior.
- The production target is full-region Stage 1 screening followed by Stage 2 review of shortlisted parcels.

What changes:

- the vision layer is no longer treated as one flat pass over all parcels;
- the product becomes a screening pipeline first, detailed parcel review second;
- preview and production behavior should align with this two-stage intent.

Why this is needed:

- many parcels in expensive or dense townhouse areas are not likely problem targets;
- the system should spend deeper analysis budget only where the first screening pass found meaningful signals;
- this makes the product more operationally useful and more defensible in a customer-facing case study.

Layer affected:

- `use_cases/fragment_processing`
- `use_cases/vision_analysis`
- `use_cases/scoring`
- `use_cases/result_export`
- Google Sheets vision instruction surface

What this protects:

- cost efficiency;
- screening relevance;
- customer trust in why certain parcels were escalated.

What errors it prevents:

- spending equal effort on clean parcels and likely-problem parcels;
- exporting large volumes of unimportant parcels as if they were equally interesting;
- presenting the product as generic image analysis instead of targeted neglected-property screening.

### Manual chunk-driven processing decision

The customer-facing unit of request remains the suburb or region name, but the backend execution unit must change from one long suburb run to backend-owned region chunks.

Decision:

- The system must not auto-process the whole suburb after one accidental user command.
- Automatic chunk-to-chunk progression is disabled.
- Backend must build a persistent chunk map for the region and expose it to the client.
- The client manually selects which chunk or chunks to process.
- Stage 1 and Stage 2 then run only inside the selected chunk scope.

Required behavior:

- Backend resolves the official region.
- Backend fetches parcels for that region.
- Backend deterministically builds a persistent `RegionChunkMap`.
- Backend stores chunk geometry, chunk numbering, and a map artifact for later reuse.
- The same region should reuse the same chunk layout version unless the layout policy changes.
- The client can later say:
  - `Labrador chunk 2`

### Updated Stage 1 execution architecture

The previous `chunk -> AI planner -> visual fragments` step is no longer the production execution path for whole-chunk processing.

Decision:

- `region -> chunks` remains backend-owned.
- `chunk -> parcel list / lot_plan list` remains backend-owned.
- Whole-chunk Stage 1 starts immediately from the backend parcel list inside the selected chunk.
- Backend sorts chunk parcels in a stable `lot_plan -> address -> parcel_id` order.
- Backend groups that ordered list into deterministic Stage 1 parcel batches.
- Target Stage 1 batch size: `20` parcels / lot_plans per batch.
- Stage 2 remains candidate-focused and starts from candidates emitted by completed Stage 1 batches.
- The execution model is a conveyor:
  - Stage 1 works on the next parcel batch.
  - Stage 2 works on candidates from earlier completed batches.

What changes:

- The planner is removed from whole-chunk execution routing.
- The planner is no longer required to split a selected chunk into review fragments.
- Stage 1 batch progress is measured by deterministic parcel batches, not planner fragments.
- Customer direct review inside a chunk is now based on `lot_plan` / address selection, including multiple targets in one request.
- Telegram now reports batch progress after every completed whole-chunk batch.
- Failed whole-chunk jobs expose recovery controls only when a failed batch exists:
  - `retry batch`
  - `restart chunk`

Why this is needed:

- visual chunk fragments were unstable and sometimes rejected by backend assumptions;
- planner-based splitting added failure modes without adding reliable customer value;
- deterministic parcel batching gives stable checkpoints, repeatable retries, and simpler resume semantics;
- `lot_plan` is a stable customer-facing identifier, unlike local temporary numbering.

Customer-facing direct review rules:

- after selecting a chunk, the customer can choose:
  - `whole chunk`
  - `lot_plan / address`
- the customer can submit one or more targets in one request:
  - single: `1RP100001`
  - multiple: `1RP100001, 2RP100001`
- backend may also support ordinal range fallback inside the current chunk ordering for operational convenience, but `lot_plan` remains the preferred identifier.
  - `Labrador chunk 1 and 3`
  - `show Labrador chunk map`
- The intake agent interprets this as structured backend intent.
- Backend validates chunk IDs and runs only the selected chunks.

Execution rule:

- `region = client scope`
- `chunk = execution scope`
- `parcel = result scope`

What changes:

- the product no longer treats the full suburb as one runtime processing job;
- the client controls which chunks consume tokens and time;
- large regions become resumable and operationally safe because no single run has to own the whole suburb.

Why this is needed:

- long-running full-suburb jobs are too slow and unstable for Cloud Run + Pub/Sub runtime;
- clients may want to inspect only a specific part of the suburb instead of paying for the whole area;
- the same region may be revisited weeks later, so chunk layouts must persist in backend state.

Layer affected:

- `domain/geo`
- `domain/jobs`
- `use_cases/fragment_processing`
- `use_cases/geo_intake`
- `services/geo_processing`
- `adapters/storage`

What this protects:

- token spend control;
- predictable runtime boundaries;
- resumability by chunk instead of by whole suburb;
- client-controlled prioritization of map areas.

What errors it prevents:

- accidental full-suburb processing from one mistaken Telegram command;
- region runs timing out or being shut down before completion;
- losing progress because one large execution path owned too much of the suburb.

### Address enrichment decision

The customer-facing export must include a parcel address field.

Decision:

- `parcel_id` alone is not enough for manual follow-up.
- Backend must enrich parcel-level export rows with address or best-available official property address text before final export.

Required export additions:

- `address_text` or equivalent address field in `Results`.

Why this is needed:

- the customer ultimately reviews real properties, not parcel IDs in isolation;
- address visibility makes the spreadsheet immediately actionable;
- a case-study-quality output must be understandable without requiring GIS lookup outside the product.

Layer affected:

- `adapters/geo_data`
- `use_cases/result_export`
- `domain/jobs`
- Google Sheets `Results` contract

### Google Drive structure to prepare

Create one parent folder:

- `GeoProperty Scout QLD Outputs`.

Inside it, system-created per-run folders:

- `{run_id}/source_fragments`.
- `{run_id}/annotated_fragments`.
- `{run_id}/diagnostics`.

### Firestore decision

Firestore is confirmed and already provisioned for production-grade task state, idempotency, retry state, and Telegram conversation state.

Current Firestore baseline:

- Database: `(default)`.
- Location: `europe-west1`.
- Mode: `FIRESTORE_NATIVE`.

Google Sheets and Google Drive are not enough as the only persistence layer:

- Google Sheets is the customer-facing result and settings surface, not a reliable transactional job state machine.
- Google Drive is object storage for imagery and annotated files, not a database.
- Pub/Sub is at-least-once delivery, so the backend needs durable idempotency and task progress records.
- Telegram testing from the first quork requires remembering pending confirmations, selected regions, task IDs, and user chat state.

Decision:

- Use Firestore as internal operational state storage.
- Use Google Sheets as result/config database visible to the customer.
- Use Google Drive as object storage.
- Do not use Firestore for final customer reports unless needed for backend recovery references.

### Current infrastructure baseline

Provisioned resources:

- Pub/Sub topic: `geo-property-tasks`.
- Pub/Sub subscription: `geo-property-tasks-sub`.
- Google Sheet ID: `170r4cvvKj_8tzmEmc5-Lgo8iHWw-cWUIwWXLTR2YrHU`.
- Google Drive output folder ID: `1s6GG8jD80MdX-4uDvrNAI2ee68BMjjqi`.
- `ADMIN_CHAT_IDS`: use a JSON list such as `[123456789]`; when admin notifications are not needed, use `[]`.

Current Vertex configuration:

- `LLM_MODEL=gemini-3.1-flash-lite`.
- `VERTEX_LOCATION=global`.
- `VERTEX_TEXT_MODEL=gemini-3.1-flash-lite`.
- `VERTEX_VISION_MODEL=gemini-3.1-pro-preview`.

Current QLD ArcGIS configuration:

- `QLD_ARCGIS_BASE_URL=https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework/MapServer`.
- `QLD_REGION_LAYER_ID=19`.
- `QLD_PARCEL_LAYER_ID=4`.
- `QLD_IMAGERY_EXPORT_URL=https://spatial-img.information.qld.gov.au/arcgis/rest/services/Basemaps/LatestStateProgram_AllUsers/ImageServer/exportImage`.

Current placeholders still expected:

- `TELEGRAM_BOT_TOKEN=replace-with-secret-manager-value`.
- `PUBSUB_PUSH_AUDIENCE=https://your-cloud-run-url/pubsub`.

Current verification baseline:

- `python -m compileall src` passed.
- `pytest -q` passed: 55 passed.
- `python scripts/check_architecture.py` passed.
- Clean baseline pushed to GitHub: `https://github.com/FudoROK/GeoProperty`, branch `main`.

## 1. Architectural correction before development

The current repository is an AI assistant backend skeleton. It contains assistant-specific memory, CRM, lead, dialog, daily memory, rolling memory, and generic primary-agent logic.

For this project, the working architecture must become a backend-first Geo-AI batch processing system.

### Agent boundary

Project `AGENTS.md` allows three Geo-AI agents:

- `geo_intake_agent`: interprets Telegram text and returns structured intent.
- `geo_spatial_planning_agent`: groups parcels inside the selected chunk into puzzle-like Stage 1 fragments.
- `geo_vision_analysis_agent`: analyzes map fragment images and returns structured parcel-level findings.

The user-facing phrase "primary agent" should be implemented as `geo_intake_agent`, not as the old generic assistant `primary_agent`. This avoids importing old conversational assistant behavior into Geo-AI.

What changes:

- Remove memory agents from runtime.
- Replace generic assistant primary behavior with Geo-specific intake behavior.
- Add a dedicated vision analysis agent for parcel-aware map fragments.

Why this is needed:

- The project is not a memory-based assistant.
- The result is parcel-level geo screening, not a conversation summary.
- Backend must remain the orchestrator.

Layer affected:

- `adk_agents`.
- `runtime_agents`.
- `llm`.
- `use_cases`.
- `entrypoints`.

What this protects:

- Prevents hidden assistant-side effects.
- Prevents memory/CRM logic from leaking into Geo-AI processing.
- Keeps scoring, persistence, export, and notification under backend control.

Errors prevented:

- LLM writing directly to Google Sheets.
- Agents coordinating each other directly.
- Region processing being hidden inside Telegram or assistant dialog logic.
- Result rows being generated per message or per fragment instead of per parcel.

## 2. Target architecture

### Main flow

```text
Telegram
-> FastAPI webhook
-> inbound validation
-> geo_intake_agent, when text interpretation is needed
-> official region resolver
-> confirmation flow
-> task state creation
-> Pub/Sub task dispatch
-> cadastral parcel fetching
-> parcel-aware fragment building
-> selected-chunk review mode selection
-> whole chunk screening OR AI fragment review OR parcel/address review
-> imagery fetching
-> geo_vision_analysis_agent
-> backend validation
-> backend scoring
-> annotation
-> Google Drive upload
-> Google Sheets export
-> Telegram status/result notification
```

### Backend-first rule

AI agents only return structured JSON. Backend performs:

- validation;
- orchestration;
- state persistence;
- retries;
- scoring;
- annotation;
- image storage;
- Google Sheets export;
- Telegram notifications.

### Target module structure

```text
src/
  main.py
  settings.py
  entrypoints/
    telegram_webhook_routes.py
    pubsub_routes.py
    status_routes.py
    payloads.py
    runtime_dependencies.py
  adk_agents/
    geo_intake_agent/
    geo_vision_analysis_agent/
  runtime_agents/
    geo_intake_agent/
    geo_vision_analysis_agent/
  domain/
    geo/
    imagery/
    scoring/
    annotation/
    jobs/
    contracts/
  use_cases/
    geo_intake/
    region_resolution/
    parcel_processing/
    fragment_processing/
    imagery/
    vision_analysis/
    scoring/
    annotation/
    result_export/
    task_status/
  services/
    geo_processing/
    task_state/
    idempotency/
    logging/
    runtime/
    pubsub/
  adapters/
    messaging/telegram/
    geo_data/qld_arcgis/
    imagery/queensland_imagery/
    ai/vertex_gemini/
    storage/google_drive/
    spreadsheets/google_sheets/
    persistence/firestore/
```

## 3. Quork 1 — project setup, infrastructure, and base region/parcel logic

Goal: the system can be deployed, receive Telegram commands, resolve official Queensland regions, fetch parcels, build processing tasks, and run through a non-AI processing skeleton safely.

Telegram must be connected in this quork so manual tests can start early.

### Step 1. Clean the assistant core

What changes:

- Remove or quarantine `memory_layer`.
- Remove `adk_agents/daily_memory_agent`.
- Remove `adk_agents/rolling_memory_agent`.
- Remove `runtime_agents/memory_agent`.
- Remove memory LLM profiles and memory tasks.
- Remove CRM/lead/dialog flows that are not required for Geo-AI.
- Remove tests that assert memory/CRM assistant behavior.
- Keep reusable neutral infrastructure: FastAPI app, settings, Telegram webhook foundation, Pub/Sub routes, OIDC policies, LLM provider abstraction, logging, architecture tests.

Why this is needed:

- The current skeleton is optimized for a conversational assistant.
- GeoProperty Scout is a batch geo-processing backend with Telegram as a control channel.

Layer affected:

- `src/adk_agents`.
- `src/runtime_agents`.
- `src/memory_layer`.
- `src/services`.
- `src/use_cases`.
- `tests`.

What this protects:

- Prevents legacy memory from becoming hidden business logic.
- Reduces test noise and implementation drag.
- Makes the next modules reflect the actual product.

Errors prevented:

- Daily/rolling memory jobs running in production.
- Firestore collections being shaped around assistant leads instead of geo jobs.
- Primary agent behavior drifting into generic chat.

Deliverables:

- Clean import graph.
- No memory-agent runtime entrypoints.
- Updated tests focused on remaining infrastructure.
- Passing smoke tests.

### Step 2. Define Geo-AI domain models and ports

What changes:

- Add strict Pydantic domain models:
  `OfficialRegion`, `RegionBoundary`, `CadastralParcel`, `ParcelGeometry`, `MapFragment`, `ImageryFrame`, `ProcessingJob`, `ProcessingStatus`, `TaskError`.
- Add required ports:
  `MessagingChannelPort`, `GeoIntakeAgentPort`, `RegionResolverPort`, `ParcelProviderPort`, `ImageryProviderPort`, `TaskStateRepositoryPort`, `NotificationPort`, `IdempotencyPort`, `ClockPort`.

Why this is needed:

- The domain must describe parcels, regions, fragments, and jobs without depending on Telegram, ArcGIS, Vertex, Sheets, or Drive.

Layer affected:

- `src/domain`.
- `src/domain/contracts`.

What this protects:

- Keeps use cases testable.
- Allows QLD ArcGIS or imagery providers to be replaced later.

Errors prevented:

- Importing SDKs into use cases.
- Returning one result per fragment instead of one result per parcel.

Deliverables:

- Domain models with `extra="forbid"`.
- Port interfaces.
- Unit tests for model validation.

### Step 3. Build configuration and runtime dependency container

What changes:

- Replace assistant settings with GeoProperty settings.
- Add environment-driven configuration for GCP, Pub/Sub, Telegram, Vertex, Sheets, Drive, QLD ArcGIS.
- Wire dependency container around ports/adapters.

Why this is needed:

- Production deployment must not rely on hardcoded project IDs, URLs, folder IDs, or tokens.

Layer affected:

- `src/settings.py`.
- `src/entrypoints/runtime_dependencies.py`.
- `src/adapters/factories`.

What this protects:

- Safe deployment to the client infrastructure later.
- Clean local/prod configuration split.

Errors prevented:

- Secrets committed to repo.
- Wrong Google project or spreadsheet hardcoded in code.

Deliverables:

- Updated `.env.example`.
- Secret Manager mapping documentation.
- Settings tests.

Current status:

- Completed for the current baseline.
- Remaining follow-up is deployment-time wiring of Cloud Run env vars and Secret Manager bindings.

### Step 4. Telegram command channel

What changes:

- Implement `/start`, `/new_task`, `/status`, `/result`, `/help`.
- Add Telegram webhook validation.
- Add Telegram DTO parsing and normalized command model.
- Add confirmation flow for selected region.

Why this is needed:

- Telegram is the customer test surface from quork 1.
- Telegram remains a thin control adapter, not the processing core.

Layer affected:

- `src/entrypoints/telegram_webhook_routes.py`.
- `src/adapters/messaging/telegram`.
- `src/use_cases/geo_intake`.
- `src/use_cases/task_status`.

What this protects:

- Future admin panel can call the same use cases.
- Region processing is not coupled to Telegram.

Errors prevented:

- Business logic inside webhook route.
- Starting a task without official region validation.

Deliverables:

- Telegram bot connected to deployed Cloud Run.
- Webhook secret validation.
- Basic status/result replies.
- Integration tests with fake messaging adapter.

Current status:

- Webhook foundation exists in code.
- Backend command routing now exists for `/start`, `/help`, `/new_task`, `/status`, and `/result`.
- Firestore-backed task creation/status lookup is implemented behind the runtime container.
- Live webhook connection is pending the first Cloud Run deploy and the final `PUBSUB_PUSH_AUDIENCE` value.

### Step 5. Geo intake agent

What changes:

- Implement `geo_intake_agent` as structured text interpreter.
- It returns user intent, raw input, candidate suburb names, ambiguity flags, and confirmation text.
- It does not create tasks or call maps.

Why this is needed:

- User input can contain typos, Russian/English text, multiple suburbs, and informal commands.

Layer affected:

- `src/adk_agents/geo_intake_agent`.
- `src/runtime_agents/geo_intake_agent`.
- `src/use_cases/geo_intake`.
- `src/llm`.

What this protects:

- Official region resolution remains backend-owned.
- AI output is validated before use.

Errors prevented:

- Processing the wrong suburb based only on AI guess.
- Silent selection among ambiguous candidates.

Deliverables:

- Strict intake output contract.
- Parser and semantic validator.
- Tests for examples like `Carara -> Carrara`.

### Step 6. Official region resolver

What changes:

- Implement Queensland official region resolver through ArcGIS/QLD spatial data adapter.
- Support pilot suburbs: Carrara, Molendinar, Helensvale, Mudgeeraba, Worongary, Merrimac.
- Return official boundary geometry and ambiguity cases.

Why this is needed:

- AI is not the source of truth for geography.

Layer affected:

- `src/adapters/geo_data/qld_arcgis`.
- `src/use_cases/region_resolution`.
- `src/domain/geo`.

What this protects:

- Prevents processing wrong location.
- Keeps official geodata dependency isolated.

Errors prevented:

- Hardcoded suburb boundaries.
- Silent use of approximate geocoding.

Deliverables:

- Region resolver adapter.
- Unit tests with fixture responses.
- Integration toggle for live QLD ArcGIS tests.

### Step 7. Parcel fetching and fragment planning

What changes:

- Fetch cadastral parcels inside official region boundary.
- Build parcel-aware map fragments.
- Persist job plan and fragment plan.

Why this is needed:

- The result unit is the parcel, not the image fragment.

Layer affected:

- `src/use_cases/parcel_processing`.
- `src/use_cases/fragment_processing`.
- `src/domain/geo`.
- `src/services/geo_processing`.

What this protects:

- Preserves parcel-to-fragment mapping for later AI analysis and export.

Errors prevented:

- Random grid slicing.
- Losing parcels at fragment boundaries.
- One spreadsheet row per image.

Deliverables:

- Parcel fetch use case.
- Fragment planning use case.
- Job plan persisted in Firestore.
- Telegram can start a dry-run task and show parcel/fragment counts.

### Step 8. Pub/Sub async execution foundation

What changes:

- Telegram task start publishes a Pub/Sub message.
- Pub/Sub handler loads job state, processes next stage, updates progress, and schedules continuation if needed.
- Add idempotency keys per region, parcel batch, and fragment.

Why this is needed:

- Area processing is long-running and must not block Telegram webhook.

Layer affected:

- `src/entrypoints/pubsub_routes.py`.
- `src/services/pubsub`.
- `src/services/task_state`.
- `src/services/idempotency`.

What this protects:

- Reliable retries.
- Safe recovery from duplicated Pub/Sub delivery.

Errors prevented:

- Double export rows.
- Lost task progress after timeout.
- Telegram request timeout during processing.

Deliverables:

- Pub/Sub topic/subscription setup.
- Task state transitions.
- Idempotent dry-run processing.
- Telegram `/status` shows current task state.

Current status:

- Topic and subscription are already provisioned.
- Application-side task state baseline is implemented.
- Full continuation logic for official region resolution and downstream stages still needs to be implemented on top of the provisioned infrastructure.

### Quork 1 acceptance criteria

- Cloud Run deploys.
- Telegram webhook works.
- `/new_task Carrara` triggers intake, official region resolution, confirmation, task creation, Pub/Sub dispatch.
- System fetches official parcels and builds fragment plan.
- Firestore stores operational task state.
- No memory agents or CRM/lead assistant flow remains in runtime.
- Tests pass for cleaned architecture, settings, Telegram, region resolver, parcel fetch, fragment planning, Pub/Sub idempotency.

## 4. Quork 2 — AI image analysis, scoring, confidence, and Google Sheets output

Goal: the system analyzes imagery, scores each parcel, stores images in Drive, and writes parcel-level rows to Google Sheets.

### Step 1. Imagery provider

What changes:

- Implement Queensland imagery adapter for fragment image retrieval.
- Store source imagery metadata: provider, capture date if available, bbox, resolution, coordinate reference.

Why this is needed:

- Vision quality depends on stable, traceable imagery inputs.

Layer affected:

- `src/adapters/imagery/queensland_imagery`.
- `src/use_cases/imagery`.
- `src/domain/imagery`.

What this protects:

- Later provider replacement without changing scoring/export.

Errors prevented:

- Untraceable screenshots.
- Image scale too low for AI detection.

Deliverables:

- Imagery adapter.
- Image validation.
- Fixture and live integration tests.

### Step 2. Vision analysis agent

What changes:

- Implement `geo_vision_analysis_agent`.
- It receives fragment image plus parcel overlay/context and returns strict structured output by `parcel_id`.
- Output includes findings, confidence, evidence description, image zones, ambiguity flags.
- The prompt for what to detect is assembled by backend from Google Sheets configuration, not hardcoded only in code.

Why this is needed:

- Vision AI must identify visual evidence, but backend must validate and score it.

Layer affected:

- `src/adk_agents/geo_vision_analysis_agent`.
- `src/runtime_agents/geo_vision_analysis_agent`.
- `src/use_cases/vision_analysis`.
- `src/domain/imagery`.

What this protects:

- Keeps AI as interpreter, not orchestrator.
- Makes evidence auditable.
- Lets the customer expand the detection catalog without changing the transport contract.

Errors prevented:

- AI returning only generic text.
- AI assigning final status as source of truth.
- Findings not linked to parcels.
- Customer prompt edits breaking the backend parser.
- New detection targets forcing code changes in output schema or annotation logic.

Deliverables:

- Vision output contract.
- Sheets-driven vision prompt/config contract.
- Parser and semantic validator.
- Tests for malformed AI output.
- Tests for unknown feature quarantine and catalog-driven feature validation.

### Step 3. Scoring settings from Google Sheets

What changes:

- Implement Google Sheets settings reader for scoring rules.
- Load feature weights, enabled flags, minimum confidence, priority thresholds.
- Validate settings before each run or cache with controlled TTL.

Why this is needed:

- Customer can tune scoring without code changes.

Layer affected:

- `src/adapters/spreadsheets/google_sheets`.
- `src/use_cases/scoring`.
- `src/domain/scoring`.

What this protects:

- Business rules remain backend-owned and configurable.

Errors prevented:

- Hardcoded score thresholds.
- Invalid spreadsheet settings breaking a run silently.

Deliverables:

- Scoring settings contract.
- Google Sheets adapter.
- Validation tests.

### Step 4. Backend scoring and confidence

What changes:

- Score every parcel independently.
- Apply confidence thresholds and ambiguity policy.
- Assign final `PriorityStatus`.
- Keep ambiguous medium-priority parcels for manual review.

Why this is needed:

- Final score/status must be reproducible and explainable.

Layer affected:

- `src/domain/scoring`.
- `src/use_cases/scoring`.

What this protects:

- Backend control over customer-visible results.

Errors prevented:

- AI hallucinated score becoming final truth.
- Medium-confidence parcels being dropped.

Deliverables:

- Scoring engine.
- Unit tests for all feature categories and thresholds.

### Step 5. Image annotation

What changes:

- Create annotated images with parcel boundaries, parcel IDs, findings, and evidence zones.
- Keep annotation generation as backend logic.
- Drive annotation labels and colors from the validated feature catalog instead of hardcoded per-feature branches.

Why this is needed:

- Customer needs visual evidence to manually verify parcels.

Layer affected:

- `src/domain/annotation`.
- `src/use_cases/annotation`.
- `src/adapters/storage/google_drive`.

What this protects:

- AI does not produce final artifacts with side effects.

Errors prevented:

- Findings without visual trace.
- Drive adapter containing business annotation rules.

Deliverables:

- Annotation service.
- Visual fixture tests.
- Source and annotated image artifacts.
- Generic annotation renderer that supports newly added catalog features without transport contract changes.

### Step 6. Google Drive storage

What changes:

- Upload source and annotated fragment images to Google Drive.
- Return stable links for Sheets export.

Why this is needed:

- Google Sheets should reference images without storing binary data.

Layer affected:

- `src/adapters/storage/google_drive`.
- `src/use_cases/result_export`.

What this protects:

- Result rows remain lightweight.
- Output artifacts are organized by run.

Errors prevented:

- Images lost after local runtime cleanup.
- Unstructured Drive folder sprawl.

Deliverables:

- Drive adapter.
- Per-run folder creation.
- Permission handling.

### Step 7. Google Sheets result export

What changes:

- Export one row per cadastral parcel.
- Include region, parcel ID, coordinates, features, confidence, score, priority status, evidence description, map/source/annotated image links.
- Add filters/sort-ready columns.

Why this is needed:

- Customer needs a practical parcel-level inspection list.

Layer affected:

- `src/adapters/spreadsheets/google_sheets`.
- `src/use_cases/result_export`.
- `src/domain/jobs`.

What this protects:

- Prevents fragment-level reporting.

Errors prevented:

- One row per image.
- Missing parcel IDs.
- No explainability for score.

Deliverables:

- Results export adapter.
- Idempotent append/update behavior.
- Export tests.

### Quork 2 acceptance criteria

- For a selected region, system fetches imagery, analyzes fragments, validates AI output, scores parcels, creates annotated images, uploads to Drive, and writes parcel-level results to Sheets.
- Scoring rules are loaded from Sheets.
- AI confidence and backend priority status are both visible.
- Ambiguous findings are retained for manual review.
- Duplicate Pub/Sub delivery does not duplicate result rows.

## 5. Quork 3 — Telegram management, final integration, testing, and handoff

Goal: complete production workflow, harden reliability, test end-to-end, and prepare transfer to customer infrastructure.

### Step 1. Telegram management completion

What changes:

- Finalize `/status`, `/result`, `/help`, cancellation, multi-region input, ambiguity selection, error messages.
- Send progress notifications at meaningful milestones.

Why this is needed:

- Customer operates the tool through Telegram.

Layer affected:

- `src/entrypoints/telegram_webhook_routes.py`.
- `src/adapters/messaging/telegram`.
- `src/use_cases/task_status`.
- `src/use_cases/result_export`.

What this protects:

- Prevents support confusion during long runs.

Errors prevented:

- User not knowing whether a task is running, failed, or complete.

Deliverables:

- Full Telegram UX.
- Multi-region task support.
- Telegram integration tests.

### Step 2. Error handling and recovery

What changes:

- Add structured errors per stage.
- Add partial success policy for parcels/fragments that fail.
- Add retry rules for ArcGIS, imagery, Vertex, Sheets, Drive.
- Add dead-letter handling for Pub/Sub if configured.

Why this is needed:

- Large geo tasks will have partial failures.

Layer affected:

- `src/services/task_state`.
- `src/use_cases/*`.
- `src/entrypoints/pubsub_routes.py`.

What this protects:

- Successful parcels are not lost because one fragment fails.

Errors prevented:

- Silent failures.
- Whole-region failure from one external API issue.

Deliverables:

- Structured error model.
- Retry policy.
- Failure notification.
- Recovery tests.

### Step 3. Observability and audit logs

What changes:

- Add correlation IDs per Telegram update, task, region, fragment, parcel.
- Add structured logs with secret redaction.
- Add run summary records.

Why this is needed:

- Production support requires traceability.

Layer affected:

- `src/services/logging`.
- `src/utils`.
- all entrypoints and use cases.

What this protects:

- Debuggability during customer tests.

Errors prevented:

- Inability to explain why a parcel received a score.
- Credentials leaking into logs.

Deliverables:

- Structured logging.
- Redaction tests.
- Run diagnostics.

### Step 4. Full verification suite

What changes:

- Add unit tests for domain/scoring/fragment planning.
- Add contract tests for agents.
- Add adapter tests with fakes.
- Add live integration tests behind explicit environment flags.
- Add architecture tests preventing SDK imports in domain/use cases.

Why this is needed:

- Fast delivery still needs guardrails.

Layer affected:

- `tests`.
- `scripts`.

What this protects:

- Prevents future regression into spaghetti architecture.

Errors prevented:

- External SDK leakage.
- Reintroduction of memory agents.
- Fragment-level result regression.

Deliverables:

- Passing `pytest`.
- Static type check.
- Architecture check.
- Self-review.

### Step 5. Deployment and customer handoff

What changes:

- Prepare Cloud Run deployment instructions.
- Prepare Secret Manager setup instructions.
- Prepare Sheets/Drive setup instructions.
- Prepare Telegram webhook setup script.
- Prepare transfer checklist for customer GCP project.

Why this is needed:

- The final tool must be transferable and maintainable.

Layer affected:

- `docs`.
- `scripts`.
- deployment config.

What this protects:

- Avoids vendor-locking the system to the developer's local environment.

Errors prevented:

- Manual deployment steps being undocumented.
- Missing secrets during handoff.

Deliverables:

- Deployment guide.
- Operator guide.
- Customer handoff checklist.
- Final tested production configuration.

### Quork 3 acceptance criteria

- Telegram can launch, monitor, cancel, and retrieve results.
- End-to-end run works for pilot suburbs.
- Customer receives Google Sheet with parcel-level results and Drive links.
- Logs and errors are structured.
- Deployment and transfer documentation is complete.
- No legacy assistant memory/CRM runtime remains.

## 6. Implementation order summary

1. Clean assistant core from memory/CRM/lead/dialog-specific runtime.
2. Preserve only neutral infrastructure: FastAPI, Telegram webhook, Pub/Sub, settings, LLM provider abstraction, logging/security foundations.
3. Add Geo-AI domain models and ports.
4. Build settings and dependency container.
5. Provision and document infrastructure baseline: GCP project, Firestore, Pub/Sub, Secret Manager, Sheets, Drive, Vertex, QLD ArcGIS.
6. Deploy Cloud Run to obtain the final service URL and set `PUBSUB_PUSH_AUDIENCE`.
7. Connect Telegram in quork 1.
8. Implement `geo_intake_agent`.
9. Implement official region resolver.
10. Implement parcel fetching.
11. Implement parcel-aware fragment planner and selected-chunk puzzle planner.
12. Implement Firestore task state and idempotency.
13. Implement Pub/Sub async task execution.
14. Implement imagery provider.
15. Implement `geo_vision_analysis_agent`.
16. Implement scoring settings from Google Sheets.
17. Implement backend scoring/confidence/status.
18. Implement annotation.
19. Implement Google Drive output storage.
20. Implement Google Sheets parcel-level export.
21. Complete Telegram management and notifications.
22. Harden errors, retries, logs, and partial success.
23. Run full verification and self-review.
24. Prepare deployment and customer handoff.

## 7. Definition of done

### Current execution truth update

- The runtime path is now manual chunk-driven, not automatic full-suburb progression.
- Client-facing control flow is:
  - ask for a suburb
  - backend prepares and persists the chunk map
  - client explicitly chooses chunk(s)
  - backend chooses whole chunk, AI fragment, or parcel/address review mode
  - backend runs stage 1 and stage 2 only inside the selected chunk scope or jumps directly to stage 2 for direct-review modes
- `geo_intake_agent` is treated as a natural-language translator into backend intents rather than as a command parser fallback.
- Telegram is only the transport surface; backend remains the owner of chunk state, chunk map persistence, and chunk execution.

- Architecture follows backend-first ports/adapters separation.
- Domain and use cases do not import Telegram, Google Sheets, Google Drive, Vertex, ArcGIS, or Firestore SDKs.
- Three Geo-AI agents are active: `geo_intake_agent`, `geo_spatial_planning_agent`, and `geo_vision_analysis_agent`.
- Memory agents and assistant memory pipeline are removed from runtime.
- Results are one row per cadastral parcel.
- Scoring is backend-owned and configurable through Google Sheets.
- Source and annotated images are saved to Google Drive.
- Telegram is connected and usable from quork 1.
- Pub/Sub handles long-running processing asynchronously.
- Firestore stores internal job state and idempotency.
- Secrets are in Secret Manager, not repository files.
- Linter, type checker, tests, architecture checks, and self-review pass before delivery.
