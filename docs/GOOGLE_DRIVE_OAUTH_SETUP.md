# Google Drive OAuth Setup

## Purpose

This runbook prepares Google Drive upload for a client who uses a personal Google account.

Final runtime model:

- Cloud Run still uses the runtime service account for GCP infrastructure access.
- Google Drive upload does **not** use the service account.
- Google Drive upload uses the client's Google OAuth 2.0 refresh token.
- Files are created in the client's Drive on behalf of the client.

## Required secrets

The runtime now expects these values:

- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_CLIENT_SECRET`
- `GOOGLE_OAUTH_REFRESH_TOKEN`
- `GOOGLE_DRIVE_FOLDER_ID`
- `GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID`

Notes:

- `GOOGLE_DRIVE_FOLDER_ID` is the main output folder.
- `GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID` is optional if you want chunk maps in a separate folder.
- If you do not need separation, you may use the same folder id in both variables.

## 1. Create OAuth client

Create a Google OAuth client in the same GCP project:

- project: `geo-project-498406`
- API: Google Drive API must stay enabled
- OAuth client type:
  - `Desktop app` is the fastest option for bootstrap

Keep:

- client id
- client secret

## 2. Generate consent URL

Run:

```powershell
python scripts/google_drive_oauth_bootstrap.py print-auth-url `
  --client-id "REPLACE_WITH_CLIENT_ID"
```

The script prints JSON with:

- `auth_url`
- `state`

Open `auth_url` in the browser while logged in as the client Google account.

## 3. Approve Google Drive access

During consent:

- approve access to Google Drive
- continue until Google shows the authorization code

Copy the returned code.

## 4. Exchange code for refresh token

Run:

```powershell
python scripts/google_drive_oauth_bootstrap.py exchange-code `
  --client-id "REPLACE_WITH_CLIENT_ID" `
  --client-secret "REPLACE_WITH_CLIENT_SECRET" `
  --code "PASTE_AUTH_CODE_HERE"
```

The script prints JSON containing:

- `refresh_token`
- `access_token`
- `expires_in`

Keep the `refresh_token`.

## 5. Create or update Secret Manager entries

Create the OAuth secrets:

```powershell
@"
REPLACE_WITH_CLIENT_ID
"@ | gcloud secrets create GOOGLE_OAUTH_CLIENT_ID `
  --project geo-project-498406 `
  --data-file=-
```

```powershell
@"
REPLACE_WITH_CLIENT_SECRET
"@ | gcloud secrets create GOOGLE_OAUTH_CLIENT_SECRET `
  --project geo-project-498406 `
  --data-file=-
```

```powershell
@"
REPLACE_WITH_REFRESH_TOKEN
"@ | gcloud secrets create GOOGLE_OAUTH_REFRESH_TOKEN `
  --project geo-project-498406 `
  --data-file=-
```

If a secret already exists, add a new version instead:

```powershell
@"
REPLACE_WITH_REFRESH_TOKEN
"@ | gcloud secrets versions add GOOGLE_OAUTH_REFRESH_TOKEN `
  --project geo-project-498406 `
  --data-file=-
```

## 6. Update Cloud Run

Set env + secret wiring on the service:

```powershell
gcloud run services update geoproperty-scout-qld `
  --project geo-project-498406 `
  --region europe-west1 `
  --set-env-vars "GOOGLE_DRIVE_FOLDER_ID=REPLACE_WITH_MAIN_FOLDER_ID" `
  --set-env-vars "GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=REPLACE_WITH_CHUNK_MAP_FOLDER_ID" `
  --update-secrets "GOOGLE_OAUTH_CLIENT_ID=GOOGLE_OAUTH_CLIENT_ID:latest" `
  --update-secrets "GOOGLE_OAUTH_CLIENT_SECRET=GOOGLE_OAUTH_CLIENT_SECRET:latest" `
  --update-secrets "GOOGLE_OAUTH_REFRESH_TOKEN=GOOGLE_OAUTH_REFRESH_TOKEN:latest"
```

If you want one folder only:

```powershell
gcloud run services update geoproperty-scout-qld `
  --project geo-project-498406 `
  --region europe-west1 `
  --set-env-vars "GOOGLE_DRIVE_FOLDER_ID=REPLACE_WITH_MAIN_FOLDER_ID" `
  --set-env-vars "GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=REPLACE_WITH_MAIN_FOLDER_ID" `
  --update-secrets "GOOGLE_OAUTH_CLIENT_ID=GOOGLE_OAUTH_CLIENT_ID:latest" `
  --update-secrets "GOOGLE_OAUTH_CLIENT_SECRET=GOOGLE_OAUTH_CLIENT_SECRET:latest" `
  --update-secrets "GOOGLE_OAUTH_REFRESH_TOKEN=GOOGLE_OAUTH_REFRESH_TOKEN:latest"
```

## 7. Live verification

After deploy, verify:

1. selected chunk preview uploads into the client Drive folder
2. source / annotated images upload successfully
3. Google Sheets rows receive Drive links
4. `GEO_PIPELINE_FAILED` no longer reports `403 Forbidden` for Drive upload

## Expected success signal

The next live whole-chunk run should pass the earlier failure point:

- `REGION_CHUNK_PLANNING_DONE`
- followed by successful artifact upload
- no `403 Forbidden` from `upload/drive/v3/files`
