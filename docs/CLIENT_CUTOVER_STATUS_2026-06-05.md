# Client Cutover Status - 2026-06-05

## Purpose

This document records the current client handoff state for the GeoProperty Scout QLD project.
It is intended as the operational summary for the next live pipeline run.

## Git State

- Local branch: `main`
- Prepared local commit: `0697acc6`
- Commit message: `Finalize client handoff and deployment wiring`
- Client GitHub remote:
  - `origin = https://github.com/Andrey2026-cmd/Geo_test.git`
- Push to client GitHub is still pending because this machine does not currently have GitHub push access to the client repository.

## Client GCP Project

- Project name: `Geo Project`
- Project id: `geo-project-498406`
- Project number: `143133580351`

## Enabled GCP Services

- Cloud Run
- Secret Manager
- Pub/Sub
- Firestore
- Vertex AI
- Google Sheets API
- Google Drive API
- IAM
- Cloud Build
- Artifact Registry
- Logging

## Runtime Service Account

- Service account:
  - `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`

Granted runtime roles:

- `roles/aiplatform.user`
- `roles/datastore.user`
- `roles/logging.logWriter`
- `roles/pubsub.publisher`
- `roles/pubsub.subscriber`
- `roles/secretmanager.secretAccessor`
- `roles/serviceusage.serviceUsageConsumer`

Additional provisioning-related grant used during setup:

- `admin@aisoulfabrica.com` has `roles/iam.serviceAccountTokenCreator` on the runtime service account

## Firestore

- Database: `(default)`
- Mode: `FIRESTORE_NATIVE`
- Location: `europe-west1`

## Pub/Sub

- Topic:
  - `geo-property-tasks`
- Push subscription:
  - `geo-property-tasks-sub`
- Push endpoint:
  - `https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub`
- Push audience:
  - `https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub`

## Secret Manager

Created secrets:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `STATUS_ENDPOINT_TOKEN`

## Cloud Run

- Service:
  - `geoproperty-scout-qld`
- Region:
  - `europe-west1`
- Active service URL:
  - `https://geoproperty-scout-qld-143133580351.europe-west1.run.app`

Current important runtime environment values:

- `ENVIRONMENT=prod`
- `GCP_PROJECT_ID=geo-project-498406`
- `GOOGLE_CLOUD_PROJECT=geo-project-498406`
- `VERTEX_PROJECT=geo-project-498406`
- `PUBSUB_TOPIC_NAME=geo-property-tasks`
- `PUBSUB_TOPIC_ID=geo-property-tasks`
- `PUBSUB_SUBSCRIPTION_ID=geo-property-tasks-sub`
- `PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`
- `PUBSUB_PUSH_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub`
- `GOOGLE_SHEETS_SPREADSHEET_ID=1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4`
- `GOOGLE_DRIVE_OUTPUT_FOLDER_ID=1nMRwnP1xfE0fiLarMnKO0JWHqo4z7G50`
- `GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=1mYL5YBSSmtloavKfC0fbAV4U57jl9nzR`
- `ADMIN_CHAT_IDS=[]`
- `RATE_LIMIT_BACKEND=firestore`
- `RATE_LIMIT_FAIL_MODE=closed`

## Telegram

- Webhook configured:
  - `https://geoproperty-scout-qld-143133580351.europe-west1.run.app/webhook/telegram`
- Webhook registration was verified successfully.
- Current bot token in Secret Manager is temporary and should be replaced with the final client token before final production use if this token is not meant to remain active.

## Google Drive

Runtime folders already configured in Cloud Run:

- Output folder id:
  - `1nMRwnP1xfE0fiLarMnKO0JWHqo4z7G50`
- Chunk map folder id:
  - `1mYL5YBSSmtloavKfC0fbAV4U57jl9nzR`

The runtime service is already configured to use these folder ids.

## Google Sheets

- Active spreadsheet id:
  - `1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4`
- Spreadsheet URL:
  - `https://docs.google.com/spreadsheets/d/1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4/edit`

The runtime service account can read and write this spreadsheet.

Initialized sheets:

- `ChunkReview`
- `FragmentReview`
- `ParcelReview`
- `Stage1Candidates`
- `Stage2Review`
- `SelectedChunkLotPlans`
- `VisionPromptSystem`
- `VisionFeatureCatalog`
- `VisionRules`
- `ScoringRules`
- `PriorityThresholds`
- `SystemSettings`
- `RunLog`

Note:

- The default `Sheet1` still exists in the spreadsheet.
- It is harmless, but can be removed later manually if desired.

## Smoke Checks Completed

Verified successfully:

- `GET /health`
- `GET /time`
- Telegram webhook signed request accepted
- Pub/Sub push reached `/pubsub` with `200 OK`
- Cloud Run service revision became healthy after final config update

## Important Cleanup Already Done

- Removed the developer Telegram chat id from runtime:
  - `ADMIN_CHAT_IDS=[]`
- Repointed client-facing docs and env templates to client GCP project:
  - `geo-project-498406`
- Rebound runtime to the writable client spreadsheet

## Remaining Work For Next Pipeline Run

1. Run a real Telegram flow from the client bot:
   - `/start`
   - `/help`
   - `/new_task <region>`
   - `/status`
2. Observe end-to-end behavior through:
   - Telegram
   - Pub/Sub
   - Firestore state
   - Drive artifact creation
   - Google Sheets writes
3. If the current Telegram token is temporary, replace `TELEGRAM_BOT_TOKEN` in Secret Manager and keep the same webhook URL.
4. Push local commit `0697acc6` to the client GitHub repository once GitHub access is available on the machine used for push.

## Summary

The client cutover is operationally prepared.
The live backend is deployed on the client GCP project, wired to client Google Drive and client Google Sheets, and the Telegram webhook is active.
The next step is the first real pipeline run from Telegram and observation of the end-to-end export path.
