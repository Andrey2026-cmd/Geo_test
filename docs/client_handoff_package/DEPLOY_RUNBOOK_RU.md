# GeoProperty Scout QLD - Deploy Runbook

## 1. Назначение

Этот документ нужен, чтобы новый разработчик или интегратор мог сам:

- поднять весь contour с нуля;
- обновить любой из 4 Cloud Run services;
- настроить Telegram webhook;
- настроить Pub/Sub push;
- проверить backend и agents без поиска команд по разным документам.

Текущий runtime contour:

1. `geoproperty-scout-qld`
2. `geo-intake-agent`
3. `geo-spatial-planning-agent`
4. `geo-vision-analysis-agent`

## 2. Базовые значения текущего клиента

- GCP project: `geo-project-498406`
- Region: `europe-west1`
- Backend service: `geoproperty-scout-qld`
- Backend URL: `https://geoproperty-scout-qld-143133580351.europe-west1.run.app`
- Intake URL: `https://geo-intake-agent-143133580351.europe-west1.run.app`
- Planning URL: `https://geo-spatial-planning-agent-143133580351.europe-west1.run.app`
- Vision URL: `https://geo-vision-analysis-agent-143133580351.europe-west1.run.app`
- Runtime service account: `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`
- Pub/Sub topic: `geo-property-tasks`
- Pub/Sub subscription: `geo-property-tasks-sub`
- Spreadsheet id: `1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4`
- Main Drive folder id: `1nMRwnP1xfE0fiLarMnKO0JWHqo4z7G50`
- Chunk map Drive folder id: `1mYL5YBSSmtloavKfC0fbAV4U57jl9nzR`

## 2.1 Client-owned access surfaces

- Google account for Sheets and Drive: `geoproperty.qld@gmail.com`
- GitHub repository: `https://github.com/Andrey2026-cmd/Geo_test`

Security rule:

- account passwords must not be written into this runbook, the repository, PDF handoff files, or markdown documentation;
- passwords must be transferred only out-of-band through a protected channel;
- after client acceptance, the password must be rotated immediately.

## 2.2 Access Transfer Checklist

Перед завершением handoff нужно отдельно проверить:

1. У клиента есть полный доступ к GCP project `geo-project-498406`.
2. У клиента есть доступ к Cloud Run services:
   `geoproperty-scout-qld`, `geo-intake-agent`, `geo-spatial-planning-agent`, `geo-vision-analysis-agent`.
3. У клиента есть доступ к Secret Manager secrets проекта.
4. У клиента есть доступ к Firestore и Pub/Sub в этом проекте.
5. У клиента есть доступ к Google Sheets spreadsheet `1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4`.
6. У клиента есть доступ к Google Drive folders проекта.
7. У клиента есть доступ к Google account `geoproperty.qld@gmail.com`.
8. У клиента есть доступ к GitHub repository `https://github.com/Andrey2026-cmd/Geo_test`.
9. Пароль Google account и связанного GitHub access передан только вне репозитория.
10. После приемки клиент сменил пароль и подтвердил смену.
11. При необходимости обновлены recovery options и 2FA на стороне клиента.

## 3. Подготовка локального CLI

```powershell
gcloud auth login
gcloud config set project geo-project-498406
gcloud config set run/region europe-west1
gcloud auth application-default login
```

Проверка:

```powershell
gcloud config get-value project
gcloud config get-value run/region
gcloud auth list
```

## 4. Включить нужные API

```powershell
gcloud services enable run.googleapis.com
gcloud services enable cloudbuild.googleapis.com
gcloud services enable artifactregistry.googleapis.com
gcloud services enable pubsub.googleapis.com
gcloud services enable firestore.googleapis.com
gcloud services enable secretmanager.googleapis.com
gcloud services enable aiplatform.googleapis.com
gcloud services enable iamcredentials.googleapis.com
gcloud services enable drive.googleapis.com
gcloud services enable sheets.googleapis.com
```

## 5. Создать runtime service account при необходимости

Если service account уже есть, этот шаг можно пропустить.

```powershell
gcloud iam service-accounts create geoproperty-runtime `
  --display-name "GeoProperty Runtime"
```

Основные роли, которые должны быть у runtime service account:

- `roles/run.invoker`
- `roles/aiplatform.user`
- `roles/datastore.user`
- `roles/pubsub.publisher`
- `roles/pubsub.subscriber`
- `roles/secretmanager.secretAccessor`
- `roles/logging.logWriter`
- `roles/serviceusage.serviceUsageConsumer`

Пример выдачи ролей:

```powershell
gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/aiplatform.user"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/datastore.user"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/pubsub.publisher"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/pubsub.subscriber"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/logging.logWriter"

gcloud projects add-iam-policy-binding geo-project-498406 `
  --member="serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com" `
  --role="roles/serviceusage.serviceUsageConsumer"
```

## 6. Подготовить Secret Manager

Нужные секреты:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `STATUS_ENDPOINT_TOKEN`
- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_CLIENT_SECRET`
- `GOOGLE_OAUTH_REFRESH_TOKEN`

Создание секрета:

```powershell
@"
PASTE_VALUE_HERE
"@ | gcloud secrets create TELEGRAM_BOT_TOKEN `
  --project geo-project-498406 `
  --data-file=-
```

Если секрет уже существует, нужно не создавать его заново, а добавлять новую версию:

```powershell
@"
PASTE_VALUE_HERE
"@ | gcloud secrets versions add TELEGRAM_BOT_TOKEN `
  --project geo-project-498406 `
  --data-file=-
```

Тот же шаблон используется для остальных секретов.

## 7. Подготовить Pub/Sub

### Создать topic при необходимости

```powershell
gcloud pubsub topics create geo-property-tasks
```

### Создать subscription при необходимости

```powershell
gcloud pubsub subscriptions create geo-property-tasks-sub `
  --topic=geo-property-tasks `
  --push-endpoint=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub `
  --push-auth-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --push-auth-token-audience=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub
```

### Обновить subscription после смены backend revision или URL

```powershell
gcloud pubsub subscriptions update geo-property-tasks-sub `
  --push-endpoint=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub `
  --push-auth-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --push-auth-token-audience=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub
```

## 8. Порядок деплоя

Правильный порядок всегда такой:

1. `geo-intake-agent`
2. `geo-spatial-planning-agent`
3. `geo-vision-analysis-agent`
4. `run.invoker` на agents
5. `geoproperty-scout-qld`
6. Pub/Sub subscription update
7. Telegram webhook update
8. smoke checks

## 9. Деплой agent services

### 9.1 `geo-intake-agent`

```powershell
gcloud run deploy geo-intake-agent `
  --source . `
  --region europe-west1 `
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --no-allow-unauthenticated `
  --command uvicorn `
  --args "src.adk_agents.geo_intake_agent.main:app,--host,0.0.0.0,--port,8080" `
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-intake-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

### 9.2 `geo-spatial-planning-agent`

```powershell
gcloud run deploy geo-spatial-planning-agent `
  --source . `
  --region europe-west1 `
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --no-allow-unauthenticated `
  --command uvicorn `
  --args "src.adk_agents.geo_spatial_planning_agent.main:app,--host,0.0.0.0,--port,8080" `
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

### 9.3 `geo-vision-analysis-agent`

```powershell
gcloud run deploy geo-vision-analysis-agent `
  --source . `
  --region europe-west1 `
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --no-allow-unauthenticated `
  --command uvicorn `
  --args "src.adk_agents.geo_vision_analysis_agent.main:app,--host,0.0.0.0,--port,8080" `
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

## 10. Выдать backend право вызывать agents

```powershell
gcloud run services add-iam-policy-binding geo-intake-agent `
  --region europe-west1 `
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --role=roles/run.invoker

gcloud run services add-iam-policy-binding geo-spatial-planning-agent `
  --region europe-west1 `
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --role=roles/run.invoker

gcloud run services add-iam-policy-binding geo-vision-analysis-agent `
  --region europe-west1 `
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --role=roles/run.invoker
```

## 11. Деплой backend

```powershell
gcloud run deploy geoproperty-scout-qld `
  --source . `
  --region europe-west1 `
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --allow-unauthenticated `
  --set-secrets "TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest" `
  --set-secrets "TELEGRAM_WEBHOOK_SECRET=TELEGRAM_WEBHOOK_SECRET:latest" `
  --set-secrets "STATUS_ENDPOINT_TOKEN=STATUS_ENDPOINT_TOKEN:latest" `
  --set-secrets "GOOGLE_OAUTH_CLIENT_ID=GOOGLE_OAUTH_CLIENT_ID:latest" `
  --set-secrets "GOOGLE_OAUTH_CLIENT_SECRET=GOOGLE_OAUTH_CLIENT_SECRET:latest" `
  --set-secrets "GOOGLE_OAUTH_REFRESH_TOKEN=GOOGLE_OAUTH_REFRESH_TOKEN:latest" `
  --set-env-vars "ENVIRONMENT=prod,GCP_PROJECT_ID=geo-project-498406,GOOGLE_CLOUD_PROJECT=geo-project-498406,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,PUBSUB_TOPIC_NAME=geo-property-tasks,PUBSUB_SUBSCRIPTION_ID=geo-property-tasks-sub,PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,PUBSUB_PUSH_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub,GOOGLE_SHEETS_SPREADSHEET_ID=1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4,GOOGLE_DRIVE_FOLDER_ID=1nMRwnP1xfE0fiLarMnKO0JWHqo4z7G50,GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=1mYL5YBSSmtloavKfC0fbAV4U57jl9nzR,GEO_INTAKE_AGENT_SERVICE_URL=https://geo-intake-agent-143133580351.europe-west1.run.app/invoke,GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app/invoke,GEO_VISION_ANALYSIS_AGENT_SERVICE_URL=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app/invoke,GEO_INTAKE_AGENT_AUDIENCE=https://geo-intake-agent-143133580351.europe-west1.run.app,GEO_SPATIAL_PLANNING_AGENT_AUDIENCE=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app,GEO_VISION_ANALYSIS_AGENT_AUDIENCE=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app,GEO_VISION_CALLBACK_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/agent-callback/vision,GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GEO_AGENT_REQUEST_TIMEOUT_SECONDS=60,GEO_AGENT_MAX_RETRIES=1"
```

## 12. Обновить Telegram webhook

Получить runtime values:

```powershell
$telegramToken = (gcloud secrets versions access latest --secret=TELEGRAM_BOT_TOKEN).Trim()
$telegramSecret = (gcloud secrets versions access latest --secret=TELEGRAM_WEBHOOK_SECRET).Trim()
```

Установить webhook:

```powershell
$body = @{
  url = "https://geoproperty-scout-qld-143133580351.europe-west1.run.app/webhook/telegram"
  secret_token = $telegramSecret
  drop_pending_updates = $true
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri "https://api.telegram.org/bot$telegramToken/setWebhook" `
  -ContentType "application/json" `
  -Body $body
```

Проверить webhook:

```powershell
Invoke-RestMethod `
  -Method Get `
  -Uri "https://api.telegram.org/bot$telegramToken/getWebhookInfo"
```

## 13. Обновить Pub/Sub после деплоя backend

```powershell
gcloud pubsub subscriptions update geo-property-tasks-sub `
  --push-endpoint=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub `
  --push-auth-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --push-auth-token-audience=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub
```

## 14. Проверка backend health

Получить status token:

```powershell
$statusToken = (gcloud secrets versions access latest --secret=STATUS_ENDPOINT_TOKEN).Trim()
```

Проверить `/health`:

```powershell
Invoke-WebRequest `
  -UseBasicParsing `
  -Headers @{ "X-Status-Token" = $statusToken } `
  -Uri "https://geoproperty-scout-qld-143133580351.europe-west1.run.app/health"
```

## 15. Direct smoke для agent services

### 15.1 Intake agent

```powershell
$url = "https://geo-intake-agent-143133580351.europe-west1.run.app"
$token = (gcloud auth print-identity-token `
  --impersonate-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --audiences=$url `
  --include-email).Trim()

$body = @{
  contract_version = "v1"
  correlation_id = "smoke-intake-001"
  payload = @{ raw_text = "Carrara" }
  metadata = @{
    source_service = "smoke-test"
    operation = "geo_intake"
    job_id = "smoke-intake-001"
    trace_id = "smoke-intake-001"
  }
} | ConvertTo-Json -Depth 6

Invoke-RestMethod `
  -Method Post `
  -Uri "$url/invoke" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $body
```

### 15.2 Spatial planning agent

```powershell
$url = "https://geo-spatial-planning-agent-143133580351.europe-west1.run.app"
$token = (gcloud auth print-identity-token `
  --impersonate-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --audiences=$url `
  --include-email).Trim()

$body = @{
  contract_version = "v1"
  correlation_id = "smoke-plan-001"
  payload = @{
    planning_mode = "region_chunk_planning"
    scope_id = "LOC-CARRARA"
    scope_name = "Carrara"
    parcel_catalog = @(
      @{
        parcel_id = "parcel-1"
        centroid = @{ longitude = 153.36; latitude = -28.02 }
        bbox_min = @{ longitude = 153.359; latitude = -28.021 }
        bbox_max = @{ longitude = 153.361; latitude = -28.019 }
        approximate_area_m2 = 800
        simplified_polygon = @()
        lot_plan = "1 RP1"
        address_text = "1 Test St"
      }
    )
    constraints = @{ max_chunk_size = 150 }
    validation_errors = @()
    image_bytes_base64 = ""
    image_mime_type = "image/png"
  }
  metadata = @{
    source_service = "smoke-test"
    operation = "geo_spatial_planning"
    job_id = "smoke-plan-001"
    trace_id = "smoke-plan-001"
  }
} | ConvertTo-Json -Depth 8

Invoke-RestMethod `
  -Method Post `
  -Uri "$url/invoke" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $body
```

### 15.3 Vision analysis agent

```powershell
$url = "https://geo-vision-analysis-agent-143133580351.europe-west1.run.app"
$token = (gcloud auth print-identity-token `
  --impersonate-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com `
  --audiences=$url `
  --include-email).Trim()

$imageBytes = [System.IO.File]::ReadAllBytes("C:\Code\GeoProperty Scout QLD\docs\pdf\previews\CLIENT_PROJECT_DESCRIPTION_RU_page1.png")
$imageBase64 = [System.Convert]::ToBase64String($imageBytes)

$body = @{
  contract_version = "v1"
  correlation_id = "smoke-vision-001"
  payload = @{
    analysis_stage = "stage1_screening"
    fragment_context = @{
      fragment_id = "fragment-1"
      analysis_parcel_ids = @("parcel-1")
      deferred_parcel_ids = @()
      feature_catalog = @(
        @{
          feature_key = "green_pool"
          feature_label = "Green pool"
          category = "pool"
          prompt_description = "Look for green or black pools."
        }
      )
    }
    timeout_s = 60
    image_bytes_base64 = $imageBase64
    image_mime_type = "image/png"
  }
  metadata = @{
    source_service = "smoke-test"
    operation = "geo_vision_analysis"
    job_id = "smoke-vision-001"
    trace_id = "smoke-vision-001"
  }
} | ConvertTo-Json -Depth 8

Invoke-RestMethod `
  -Method Post `
  -Uri "$url/invoke" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" `
  -Body $body
```

## 16. Проверка списка Cloud Run services

```powershell
gcloud run services list --region europe-west1
```

Ожидаемые services:

- `geoproperty-scout-qld`
- `geo-intake-agent`
- `geo-spatial-planning-agent`
- `geo-vision-analysis-agent`

## 17. Live test через Telegram

После всех технических smoke checks нужно сделать живой тест:

1. открыть Telegram bot;
2. отправить `/start`;
3. отправить рабочую команду запуска, например `/new_task Carrara`, если именно такой flow используется у клиента;
4. проверить Cloud Run logs;
5. проверить появление строк в Google Sheets;
6. проверить появление артефактов в Google Drive.

## 18. Проверка логов

### Backend logs

```powershell
gcloud run services logs read geoproperty-scout-qld --region europe-west1 --limit 200
```

### Intake logs

```powershell
gcloud run services logs read geo-intake-agent --region europe-west1 --limit 100
```

### Planning logs

```powershell
gcloud run services logs read geo-spatial-planning-agent --region europe-west1 --limit 100
```

### Vision logs

```powershell
gcloud run services logs read geo-vision-analysis-agent --region europe-west1 --limit 100
```

## 19. Что считать успешным итогом

Контур считается правильно развернутым, если одновременно выполняется следующее:

1. backend `/health` отвечает `200`;
2. все 3 agents отвечают на authenticated direct invoke;
3. Pub/Sub subscription смотрит в актуальный backend `/pubsub`;
4. Telegram webhook указывает на актуальный backend `/webhook/telegram`;
5. live Telegram run доходит до Google Sheets и Google Drive;
6. backend не пытается исполнять agents внутри себя;
7. все AI calls идут только через отдельные Cloud Run agent services.
