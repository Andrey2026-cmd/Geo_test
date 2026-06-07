# GeoProperty Scout QLD

GeoProperty Scout QLD is a production-oriented Geo-AI backend for screening Queensland suburbs for potentially neglected residential properties from aerial / satellite imagery.

The system is backend-first and parcel-first:
- Telegram is only a control channel.
- AI agents only interpret text or imagery and return structured output.
- The backend resolves official regions, fetches parcels, builds persistent chunk maps, routes chunk selection, validates AI output, scores parcel findings, stores artifacts, exports rows, and sends status updates.

## What The System Does

Current live contour:

`Telegram -> FastAPI webhook -> backend ingress orchestration -> official QLD region resolve -> parcel fetch -> backend chunk map build/reuse -> client chunk selection -> execution mode choice -> whole chunk batch screening OR direct lot_plan/address review -> imagery fetch -> vision analysis -> parcel scoring -> Google Drive artifact links -> Google Sheets export -> Telegram status/result message`

Primary business result:
- one result row per cadastral parcel, not per image fragment.

Current AI agents:
- `geo_intake_agent` - interprets user text into backend intents for region, chunk, status, and result flows.
- `geo_spatial_planning_agent` - plans chunk puzzle fragments inside the selected chunk only; region chunking remains backend-owned.
- `geo_vision_analysis_agent` - analyzes imagery and returns parcel-level findings.

Chunk execution modes are now part of the live product:
- `whole_chunk` - Stage 1 screening plus Stage 2 review of candidates.
- `ai_fragment` - backend compatibility path for direct Stage 2 review on one selected fragment.
- `cadastral_parcel` - direct Stage 2 review on one parcel/address selection, including multiple targets in one request.

## Architecture

The codebase follows a backend-owned ports-and-adapters model:

- `src/entrypoints` receives HTTP, Telegram webhook, and Pub/Sub traffic.
- `src/use_cases` contains application logic for intake, chunk planning, fragment planning, imagery, scoring, export, and status messaging.
- `src/domain` contains typed business models and ports.
- `src/adapters` integrates Telegram, ArcGIS, Queensland imagery, Google Sheets, Google Drive, Firestore, and external bounded agent services.
- `src/adk_agents` is the separate agent contour and the source of truth for agent identity, contracts, prompt ownership, and standalone agent service runtimes.
- `src/services` contains orchestration and runtime infrastructure helpers.

## Canonical Documentation

Use these documents in this order:

- `docs/PROJECT_SOURCE_REFERENCE.md` - canonical description of the current project and the full working `src/` tree.
- `docs/TESTS_REFERENCE.md` - canonical description of the current working `tests/` tree.
- `docs/PROJECT_STATUS_SUMMARY.md` - concise current truth for the three quorks and the live backend contour.
- `docs/PROJECT_DEVELOPMENT_PLAN.md` - approved target architecture and implementation roadmap, updated with the live chunk-mode and planner contour.
- `docs/PROJECT_WORK_REPORT.md` - factual work log of what has already been implemented.
- `docs/GOOGLE_SHEETS_CONFIGURATION.md` - operational configuration surface in Google Sheets.
- `docs/CLOUD_RUN_DEPLOYMENT.md` - deployment and live wiring instructions.
- `docs/NEXT_SESSION_HANDOFF_2026-05-21.md` - latest handoff state.
- `docs/tz.txt` - business requirements baseline.

Legacy documents intentionally retired and removed from the repo:
- The older project description / structure / tests / status / handoff docs from the preview-era contour were removed from the repo.

Do not use those files as project truth; the canonical reference docs above replace them.

## Source Layout

The full authoritative source map lives in:

- `docs/PROJECT_SOURCE_REFERENCE.md`

Top-level source contours:

- `src/adk_agents` - bounded agent packages.
- `src/adapters` - external system integrations.
- `src/domain` - business models and ports.
- `src/entrypoints` - FastAPI and Pub/Sub boundaries.
- `src/services` - orchestration and runtime services.
- `src/use_cases` - application logic.
- `src/utils` - logging utilities.

## Configuration

Runtime configuration is loaded from environment variables through `src/settings.py`.

Important operational configuration areas:
- Telegram token and webhook settings
- GCP project and Pub/Sub settings
- external bounded agent service URLs and audiences
- Google Sheets spreadsheet ID
- Google Drive output folder ID
- QLD ArcGIS and imagery endpoints
- result export language fallback

Bounded agents are deployed as separate Cloud Run services:
- `geo-intake-agent`
- `geo-spatial-planning-agent`
- `geo-vision-analysis-agent`

The backend no longer executes embedded bounded agent logic. It invokes those services through authenticated internal HTTP adapters.

Customer-facing export language is now operationally controlled through the Google Sheets `SystemSettings` tab, with backend fallback to `RESULT_EXPORT_LANGUAGE`.

Chunk map layout and persistent chunk state are backend-owned and reused across later client requests for the same region.

ADK agent identity can also be overridden through environment variables when needed:
- `GEO_INTAKE_AGENT_NAME`
- `GEO_INTAKE_AGENT_MODEL`
- `GEO_INTAKE_AGENT_DESCRIPTION`
- `GEO_SPATIAL_PLANNING_AGENT_NAME`
- `GEO_SPATIAL_PLANNING_AGENT_MODEL`
- `GEO_SPATIAL_PLANNING_AGENT_DESCRIPTION`
- `GEO_VISION_ANALYSIS_AGENT_NAME`
- `GEO_VISION_ANALYSIS_AGENT_MODEL`
- `GEO_VISION_ANALYSIS_AGENT_DESCRIPTION`

Agent deploy template:

```text
GOOGLE_GENAI_USE_VERTEXAI=1
GOOGLE_CLOUD_LOCATION=europe-west1
GEO_ADK_PROJECT_ID=geo-project-498406
GEO_ADK_REGION=europe-west1
GEO_ADK_STAGING_BUCKET=gs://geoproperty-agent-staging
GEO_INTAKE_AGENT_NAME=Geo_Intake_Agent
GEO_INTAKE_AGENT_MODEL=gemini-2.5-flash
GEO_INTAKE_AGENT_DESCRIPTION=Project-bounded text intake agent for Queensland property-screening commands.
GEO_SPATIAL_PLANNING_AGENT_NAME=Geo_Spatial_Planning_Agent
GEO_SPATIAL_PLANNING_AGENT_MODEL=gemini-2.5-flash
GEO_SPATIAL_PLANNING_AGENT_DESCRIPTION=Project-bounded spatial planning agent for chunk grouping and Stage 1 puzzle planning inside selected chunks.
GEO_VISION_ANALYSIS_AGENT_NAME=Geo_Vision_Analysis_Agent
GEO_VISION_ANALYSIS_AGENT_MODEL=gemini-2.5-flash
GEO_VISION_ANALYSIS_AGENT_DESCRIPTION=Project-bounded parcel-aware vision screening agent for Queensland imagery.
```

## Local Run

Example local startup:

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8080
```

## Verification

Typical verification commands:

```bash
pytest
python -m compileall src
```

For architecture and deployment details, use the documents listed above instead of relying on old skeleton references.
