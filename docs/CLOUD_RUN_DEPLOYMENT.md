# GeoProperty Scout QLD - Cloud Run Deployment Wiring

## Purpose

This document describes the target enterprise deployment topology for the client handoff.

```text
Telegram webhook
-> geoproperty-scout-qld Cloud Run service
-> Pub/Sub geo-property-tasks
-> geoproperty-scout-qld /pubsub
-> backend orchestration + Firestore task state
-> geo-intake-agent Cloud Run service
-> geo-spatial-planning-agent Cloud Run service
-> geo-vision-analysis-agent Cloud Run service
-> Google Sheets / Google Drive
-> Telegram status + result notification
```

The backend is the only orchestration boundary.

Bounded agents do not write to Firestore, Google Sheets, Google Drive, or Telegram.
They only return strict structured output to the backend.

## Services

The runtime now consists of four independently deployable Cloud Run services:

1. `geoproperty-scout-qld`
2. `geo-intake-agent`
3. `geo-spatial-planning-agent`
4. `geo-vision-analysis-agent`

All four services should be deployed to the same GCP project and region unless the client explicitly requests another topology.

## Current prerequisites

Already required:

- GCP project `geo-project-498406`
- Cloud Run region `europe-west1`
- Firestore Native
- Pub/Sub topic `geo-property-tasks`
- Pub/Sub push subscription for backend `/pubsub`
- service accounts with least-privilege IAM
- Secret Manager secrets for Telegram and Google OAuth

Current client runtime service account:

- `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`

This account is currently used by all four services in the live client contour.

## Runtime contract split

### Backend-owned settings

These stay on `geoproperty-scout-qld` only:

- Telegram
- Pub/Sub
- Firestore
- Google Sheets spreadsheet id
- Google Drive folder ids
- Google OAuth refresh token flow
- QLD ArcGIS / imagery config
- result export language
- rate limit / lease / orchestration config
- external agent service URLs and audiences

### Agent-owned settings

These stay on each bounded agent service:

- `LLM_PROVIDER`
- `LLM_GATEWAY_MODE`
- `VERTEX_PROJECT`
- `VERTEX_LOCATION`
- `VERTEX_TEXT_MODEL`
- `VERTEX_VISION_MODEL`
- `GEO_*_AGENT_NAME`
- `GEO_*_AGENT_MODEL`
- `GEO_*_AGENT_DESCRIPTION`
- `AGENT_SERVICE_EXPECTED_AUDIENCE`
- `AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS`

Business prompt/rule tuning remains in Google Sheets and is passed from backend to the agents through strict request payloads where required.

## Backend deploy command shape

Example:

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
  --set-env-vars "PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --set-env-vars "GEO_INTAKE_AGENT_SERVICE_URL=https://geo-intake-agent-REPLACE.run.app/invoke" `
  --set-env-vars "GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL=https://geo-spatial-planning-agent-REPLACE.run.app/invoke" `
  --set-env-vars "GEO_VISION_ANALYSIS_AGENT_SERVICE_URL=https://geo-vision-analysis-agent-REPLACE.run.app/invoke" `
  --set-env-vars "GEO_INTAKE_AGENT_AUDIENCE=https://geo-intake-agent-REPLACE.run.app" `
  --set-env-vars "GEO_SPATIAL_PLANNING_AGENT_AUDIENCE=https://geo-spatial-planning-agent-REPLACE.run.app" `
  --set-env-vars "GEO_VISION_ANALYSIS_AGENT_AUDIENCE=https://geo-vision-analysis-agent-REPLACE.run.app" `
  --set-env-vars "GEO_VISION_CALLBACK_AUDIENCE=https://geoproperty-scout-qld-REPLACE.run.app/agent-callback/vision" `
  --set-env-vars "GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --set-env-vars "GOOGLE_SHEETS_SPREADSHEET_ID=replace-with-client-spreadsheet-id" `
  --set-env-vars "GOOGLE_DRIVE_FOLDER_ID=replace-with-client-drive-folder-id" `
  --set-env-vars "GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=replace-with-client-chunk-map-folder-id" `
  --set-env-vars "QLD_ARCGIS_BASE_URL=https://spatial-gis.information.qld.gov.au/arcgis/rest/services" `
  --set-env-vars "QLD_REGION_LAYER_ID=19" `
  --set-env-vars "QLD_PARCEL_LAYER_ID=4" `
  --set-env-vars "QLD_IMAGERY_EXPORT_URL=https://spatial-img.information.qld.gov.au/arcgis/rest/services/Basemaps/LatestStateProgram_AllUsers/ImageServer/exportImage" `
  --set-secrets "TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest" `
  --set-secrets "TELEGRAM_WEBHOOK_SECRET=TELEGRAM_WEBHOOK_SECRET:latest" `
  --set-secrets "STATUS_ENDPOINT_TOKEN=STATUS_ENDPOINT_TOKEN:latest" `
  --set-secrets "GOOGLE_OAUTH_CLIENT_ID=GOOGLE_OAUTH_CLIENT_ID:latest" `
  --set-secrets "GOOGLE_OAUTH_CLIENT_SECRET=GOOGLE_OAUTH_CLIENT_SECRET:latest" `
  --set-secrets "GOOGLE_OAUTH_REFRESH_TOKEN=GOOGLE_OAUTH_REFRESH_TOKEN:latest"
```

## Agent deploy command shape

Each bounded agent is deployed as its own Cloud Run service.

### `geo-intake-agent`

Entrypoint:

- `src.adk_agents.geo_intake_agent.main:app`

Example:

```powershell
gcloud run deploy geo-intake-agent `
  --project geo-project-498406 `
  --region europe-west1 `
  --platform managed `
  --no-allow-unauthenticated `
  --service-account geo-intake-agent@geo-project-498406.iam.gserviceaccount.com `
  --source . `
  --set-env-vars "ENVIRONMENT=prod" `
  --set-env-vars "LLM_PROVIDER=gemini_structured" `
  --set-env-vars "LLM_GATEWAY_MODE=live" `
  --set-env-vars "VERTEX_PROJECT=geo-project-498406" `
  --set-env-vars "VERTEX_LOCATION=europe-west1" `
  --set-env-vars "VERTEX_TEXT_MODEL=gemini-2.5-flash" `
  --set-env-vars "AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-intake-agent-REPLACE.run.app" `
  --set-env-vars "AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com"
```

### `geo-spatial-planning-agent`

Entrypoint:

- `src.adk_agents.geo_spatial_planning_agent.main:app`

Example:

```powershell
gcloud run deploy geo-spatial-planning-agent `
  --project geo-project-498406 `
  --region europe-west1 `
  --platform managed `
  --no-allow-unauthenticated `
  --service-account geo-spatial-planning-agent@geo-project-498406.iam.gserviceaccount.com `
  --source . `
  --set-env-vars "ENVIRONMENT=prod" `
  --set-env-vars "LLM_PROVIDER=gemini_structured" `
  --set-env-vars "LLM_GATEWAY_MODE=live" `
  --set-env-vars "VERTEX_PROJECT=geo-project-498406" `
  --set-env-vars "VERTEX_LOCATION=europe-west1" `
  --set-env-vars "VERTEX_VISION_MODEL=gemini-2.5-flash" `
  --set-env-vars "AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-spatial-planning-agent-REPLACE.run.app" `
  --set-env-vars "AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com"
```

### `geo-vision-analysis-agent`

Entrypoint:

- `src.adk_agents.geo_vision_analysis_agent.main:app`

Example:

```powershell
gcloud run deploy geo-vision-analysis-agent `
  --project geo-project-498406 `
  --region europe-west1 `
  --platform managed `
  --no-allow-unauthenticated `
  --service-account geo-vision-analysis-agent@geo-project-498406.iam.gserviceaccount.com `
  --source . `
  --set-env-vars "ENVIRONMENT=prod" `
  --set-env-vars "LLM_PROVIDER=gemini_structured" `
  --set-env-vars "LLM_GATEWAY_MODE=live" `
  --set-env-vars "VERTEX_PROJECT=geo-project-498406" `
  --set-env-vars "VERTEX_LOCATION=europe-west1" `
  --set-env-vars "VERTEX_VISION_MODEL=gemini-2.5-flash" `
  --set-env-vars "AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-vision-analysis-agent-REPLACE.run.app" `
  --set-env-vars "AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com"
```

## Pub/Sub and Telegram wiring

Only `geoproperty-scout-qld` receives:

- Telegram webhook
- Pub/Sub push delivery

Bounded agents must not be exposed as public webhook targets and must not receive Pub/Sub directly.

## Callback path

The backend exposes:

- `POST /agent-callback/vision`

This callback is reserved for the future async vision-job pattern.
If enabled later, it must accept only Google-signed identity from the allowed vision agent service account and must validate:

- `GEO_VISION_CALLBACK_AUDIENCE`
- `GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS`

## Smoke checks

### Backend

1. `GET /healthz`
2. `GET /timez` with `X-Status-Token`
3. Telegram `/start`
4. Telegram `/help`
5. Telegram `/new_task Carrara`
6. Telegram `/status`

### Agents

1. `GET /health`
2. authenticated `POST /invoke` with one contract-valid payload per service

## Security rules

- backend may be public only for Telegram webhook ingress and customer-visible status endpoints if explicitly enabled;
- all bounded agents must require authenticated internal invocation;
- backend must call agents with Google-signed OIDC identity;
- bounded agents must whitelist backend service account callers;
- bounded agents must never hold Telegram, Firestore, Google Sheets, or Google Drive credentials.

## Final expected state

Production handoff is correct only when:

1. backend orchestrates all task state and side effects;
2. all three bounded agents are separate Cloud Run services;
3. backend uses only external agent adapters;
4. no embedded `runtime_agents` execution path remains in backend;
5. deployment env wiring matches the four-service topology.
