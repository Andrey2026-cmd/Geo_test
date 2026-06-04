# GeoProperty Scout QLD - Cloud Run Deployment Wiring

## Purpose

This document describes the first live deployment flow for the current Quork 1 runtime:

```text
Telegram webhook
-> Cloud Run /webhook/telegram
-> Pub/Sub topic geo-property-tasks
-> Cloud Run /pubsub
-> GeoIngressOrchestrator
-> Firestore task state
-> Telegram status reply
```

The goal of this deployment is not final full Geo-AI processing yet. The goal is to activate the first production-like control loop and verify:

- Cloud Run runtime boot.
- Telegram webhook ingress.
- Pub/Sub enqueue.
- Pub/Sub OIDC protection.
- Firestore-backed task creation/state lookup.
- Telegram reply delivery from backend-owned orchestration.

## Current prerequisites

Already prepared:

- GCP project `geo-project-498406`.
- Cloud Run region `europe-west1`.
- runtime service account `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`.
- Pub/Sub topic `geo-property-tasks`.
- Pub/Sub subscription `geo-property-tasks-sub`.
- Firestore Native in `europe-west1`.
- Secret Manager secrets:
  - `TELEGRAM_BOT_TOKEN`
  - `TELEGRAM_WEBHOOK_SECRET`
  - `STATUS_ENDPOINT_TOKEN`

Still required after the first deploy:

- Final Cloud Run service URL.
- Final `PUBSUB_PUSH_AUDIENCE` value based on that URL.
- Telegram webhook registration against the deployed URL.

## Deploy command shape

Use the runtime service account and inject Secret Manager-backed values for the real secrets.

Example command shape:

```powershell
gcloud run deploy geoproperty-scout-qld `
  --project geo-project-498406 `
  --region europe-west1 `
  --platform managed `
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --allow-unauthenticated `
  --source . `
  --set-env-vars "ENVIRONMENT=prod" `
  --set-env-vars "GCP_PROJECT_ID=geo-project-498406" `
  --set-env-vars "GOOGLE_CLOUD_PROJECT=geo-project-498406" `
  --set-env-vars "MESSAGING_PROVIDER=telegram" `
  --set-env-vars "PUBSUB_TOPIC_NAME=geo-property-tasks" `
  --set-env-vars "PUBSUB_TOPIC_ID=geo-property-tasks" `
  --set-env-vars "PUBSUB_SUBSCRIPTION_ID=geo-property-tasks-sub" `
  --set-env-vars "PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --set-env-vars "LLM_PROVIDER=gemini_structured" `
  --set-env-vars "LLM_GATEWAY_MODE=live" `
  --set-env-vars "VERTEX_PROJECT=geo-project-498406" `
  --set-env-vars "VERTEX_LOCATION=global" `
  --set-env-vars "LLM_MODEL=gemini-3.1-flash-lite" `
  --set-env-vars "VERTEX_TEXT_MODEL=gemini-3.1-flash-lite" `
  --set-env-vars "VERTEX_VISION_MODEL=gemini-3.1-pro-preview" `
  --set-env-vars "GOOGLE_SHEETS_SPREADSHEET_ID=replace-with-client-spreadsheet-id" `
  --set-env-vars "GOOGLE_DRIVE_OUTPUT_FOLDER_ID=replace-with-client-drive-folder-id" `
  --set-env-vars "GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=replace-with-client-chunk-map-folder-id" `
  --set-env-vars "ADMIN_CHAT_IDS=[]" `
  --set-env-vars "QLD_ARCGIS_BASE_URL=https://spatial-gis.information.qld.gov.au/arcgis/rest/services/PlanningCadastre/LandParcelPropertyFramework/MapServer" `
  --set-env-vars "QLD_REGION_LAYER_ID=19" `
  --set-env-vars "QLD_PARCEL_LAYER_ID=4" `
  --set-env-vars "QLD_IMAGERY_EXPORT_URL=https://spatial-img.information.qld.gov.au/arcgis/rest/services/Basemaps/LatestStateProgram_AllUsers/ImageServer/exportImage" `
  --set-env-vars "RATE_LIMIT_BACKEND=firestore" `
  --set-env-vars "RATE_LIMIT_FAIL_MODE=closed" `
  --set-secrets "TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest" `
  --set-secrets "TELEGRAM_WEBHOOK_SECRET=TELEGRAM_WEBHOOK_SECRET:latest" `
  --set-secrets "STATUS_ENDPOINT_TOKEN=STATUS_ENDPOINT_TOKEN:latest"
```

## ADK agent config

The agent contour reads deploy-time configuration from environment variables.

Use this block for the agent-specific `.env` template and for local ADK runtime overrides:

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
GEO_SPATIAL_PLANNING_AGENT_DESCRIPTION=Project-bounded spatial planning agent for Queensland chunk grouping and Stage 1 puzzle planning.
GEO_VISION_ANALYSIS_AGENT_NAME=Geo_Vision_Analysis_Agent
GEO_VISION_ANALYSIS_AGENT_MODEL=gemini-2.5-flash
GEO_VISION_ANALYSIS_AGENT_DESCRIPTION=Project-bounded parcel-aware vision screening agent for Queensland imagery.
```

Notes:

- `PUBSUB_PUSH_AUDIENCE` is intentionally omitted on the first deploy if the final URL is not known yet.
- After the first deploy, update the service with the real `PUBSUB_PUSH_AUDIENCE=https://<cloud-run-url>/pubsub`.
- If buildpack-based source deploy is not desired later, replace `--source .` with an image-based deployment flow.

## Post-deploy wiring

### 1. Get the Cloud Run URL

```powershell
gcloud run services describe geoproperty-scout-qld `
  --project geo-project-498406 `
  --region europe-west1 `
  --format "value(status.url)"
```

Expected output:

- `https://<service-id>-<hash>-ew.a.run.app`

### 2. Update `PUBSUB_PUSH_AUDIENCE`

Redeploy or update the service so:

```text
PUBSUB_PUSH_AUDIENCE=https://<cloud-run-url>/pubsub
```

### 3. Point Pub/Sub push delivery to Cloud Run

Set the push endpoint to:

```text
https://<cloud-run-url>/pubsub
```

The authenticated push configuration must use the same audience:

```text
https://<cloud-run-url>/pubsub
```

### 4. Register Telegram webhook

Telegram webhook target:

```text
https://<cloud-run-url>/webhook/telegram
```

Telegram webhook must include:

- secret token = `TELEGRAM_WEBHOOK_SECRET`

Registration can be done with the Bot API `setWebhook` call after deploy.

## Smoke checks after deploy

1. Health check:

```text
GET /healthz
```

2. Status time endpoint with `X-Status-Token`:

```text
GET /timez
```

3. Telegram `/start`.
4. Telegram `/help`.
5. Telegram `/new_task Carrara`.
6. Telegram `/status`.

Expected current behavior:

- `/start` returns the connection message.
- `/help` returns supported commands.
- `/new_task Carrara` creates a Firestore-backed job in `queued` state.
- `/status` returns the latest stored job for the chat.
- `/result` reports that full result export is not ready yet unless the task is completed in a later step.

## Not yet included in this deployment slice

This deployment slice does not yet perform:

- `geo_intake_agent` interpretation.
- official region resolving.
- parcel fetching.
- fragment planning.
- imagery retrieval.
- vision analysis.
- Google Sheets export.
- Google Drive export.

Those steps are implemented after the live control loop is stable.
