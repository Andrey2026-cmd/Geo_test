# Техническая документация проекта GeoProperty Scout QLD

## 1. Назначение документа

Этот документ нужен для технической передачи проекта новому разработчику, интегратору или внутренней команде клиента.

Документ фиксирует:

- актуальную архитектуру проекта;
- текущий production contour на клиентском GCP;
- структуру runtime;
- состав отдельных AI agent services;
- правила деплоя backend и каждого агента;
- рабочие интеграции с Telegram, Pub/Sub, Firestore, Google Sheets и Google Drive.

Это описание уже не старого монолитного контура, где агенты исполнялись внутри backend. Текущая production-архитектура построена как отдельный backend orchestration service и отдельные bounded AI agent services.

## 2. Что делает система

GeoProperty Scout QLD — это backend-first Geo-AI система для поиска потенциально проблемных объектов недвижимости в Queensland по aerial / satellite imagery.

Цель системы:

- принять запрос пользователя через Telegram;
- определить официальный spatial context;
- получить cadastral parcels;
- построить chunk map;
- запустить parcel-aware imagery analysis;
- получить structured findings от bounded AI agents;
- выполнить backend scoring;
- сохранить артефакты в Google Drive;
- записать результаты в Google Sheets;
- вернуть статус и результат пользователю.

Главная единица результата — parcel, а не изображение.

## 3. Актуальная архитектура

Текущий рабочий contour:

```text
Telegram
-> geoproperty-scout-qld /webhook/telegram
-> Pub/Sub topic
-> geoproperty-scout-qld /pubsub
-> backend orchestration
-> geo-intake-agent
-> geo-spatial-planning-agent
-> geo-vision-analysis-agent
-> backend scoring / export / notifications
-> Google Sheets / Google Drive / Telegram
```

Ключевой принцип:

- backend — единственный orchestrator;
- backend — единственный owner task state;
- backend — единственный слой side effects;
- agents только интерпретируют и возвращают strict structured output.

## 4. Runtime topology

Сейчас production contour состоит из 4 отдельных Cloud Run services:

1. `geoproperty-scout-qld`
2. `geo-intake-agent`
3. `geo-spatial-planning-agent`
4. `geo-vision-analysis-agent`

Это важно, потому что старый embedded contour удален. Backend больше не исполняет agents внутри своего процесса.

## 5. Роли сервисов

### 5.1 `geoproperty-scout-qld`

Ответственность:

- Telegram webhook ingress;
- Pub/Sub processing;
- region resolving;
- parcel fetching;
- chunk map orchestration;
- imagery flow orchestration;
- вызов bounded agents;
- scoring;
- annotation;
- Google Drive upload;
- Google Sheets export;
- Telegram notifications;
- Firestore task state.

Backend не должен:

- хранить prompt logic внутри entrypoints;
- выполнять ADK root agents локально;
- смешивать orchestration и agent execution в одном контуре.

### 5.2 `geo-intake-agent`

Ответственность:

- понять текст пользователя;
- определить intent;
- предложить normalized region candidates;
- вернуть structured output для backend.

Не должен:

- запускать processing task;
- писать в Sheets или Drive;
- общаться с Telegram напрямую;
- хранить state.

### 5.3 `geo-spatial-planning-agent`

Ответственность:

- выполнить bounded spatial planning для выбранного scope;
- вернуть structured chunk/fragment grouping output.

Не должен:

- владеть общим region pipeline;
- записывать state;
- менять scoring;
- выполнять side effects.

### 5.4 `geo-vision-analysis-agent`

Ответственность:

- анализировать imagery;
- вернуть parcel-aware structured findings;
- вернуть evidence zones и confidence.

Не должен:

- считать final score как source of truth;
- писать в Sheets;
- писать в Drive;
- отправлять Telegram messages;
- принимать persistence decisions.

## 6. Репозиторная структура

Ключевые каталоги:

- `src/entrypoints/` — HTTP routes, webhook ingress, Pub/Sub ingress, callback routes;
- `src/services/` — orchestration и runtime coordination;
- `src/use_cases/` — application logic;
- `src/domain/` — typed domain models и contracts;
- `src/adapters/` — внешние integration adapters;
- `src/adk_agents/` — source of truth для отдельных bounded agent services;
- `tests/` — unit, contract, integration-like и architecture tests;
- `docs/` — handoff и operational documentation.

Важно:

- `src/runtime_agents/` больше не используется и удален;
- legacy `src/llm/` embedded contour удален;
- backend вызывает только внешние agent services через HTTP adapters.

## 7. Ключевые backend integration points

### Telegram

- ingress endpoint: `POST /webhook/telegram`
- сервис: `geoproperty-scout-qld`

### Pub/Sub

- ingress endpoint: `POST /pubsub`
- сервис: `geoproperty-scout-qld`

### Vision callback

- endpoint: `POST /agent-callback/vision`
- сервис: `geoproperty-scout-qld`

На текущем этапе основной path использует backend -> agent service invocation. Callback surface подготовлен для дальнейшего async extension.

## 8. GCP инфраструктура клиента

### Проект

- Project name: `Geo Project`
- Project id: `geo-project-498406`
- Project number: `143133580351`

### Region

- Cloud Run region: `europe-west1`

### Cloud Run services

- `geoproperty-scout-qld`
- `geo-intake-agent`
- `geo-spatial-planning-agent`
- `geo-vision-analysis-agent`

### Firestore

- Database: `(default)`
- Mode: `FIRESTORE_NATIVE`
- Region: `europe-west1`

### Pub/Sub

- Topic: `geo-property-tasks`
- Subscription: `geo-property-tasks-sub`

### Secret Manager

Используемые секреты:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_WEBHOOK_SECRET`
- `STATUS_ENDPOINT_TOKEN`
- `GOOGLE_OAUTH_CLIENT_ID`
- `GOOGLE_OAUTH_CLIENT_SECRET`
- `GOOGLE_OAUTH_REFRESH_TOKEN`

### Access handoff

Связанные client-owned access surfaces:

- Google account for Sheets and Drive: `geoproperty.qld@gmail.com`
- GitHub repository: `https://github.com/Andrey2026-cmd/Geo_test`

Правило handoff:

- логины можно фиксировать в документации;
- пароли нельзя хранить в репозитории, markdown-файлах, PDF и handoff package;
- пароль должен передаваться только отдельным защищенным каналом вне репозитория;
- после приема проекта клиент должен немедленно сменить пароль Google account и GitHub account.

Access transfer checklist:

1. Клиент подтверждает доступ к GCP project `geo-project-498406`.
2. Клиент подтверждает доступ к Cloud Run services проекта.
3. Клиент подтверждает доступ к Secret Manager.
4. Клиент подтверждает доступ к Firestore и Pub/Sub.
5. Клиент подтверждает доступ к Google Sheets и Google Drive проекта.
6. Клиент подтверждает доступ к Google account `geoproperty.qld@gmail.com`.
7. Клиент подтверждает доступ к GitHub repository `https://github.com/Andrey2026-cmd/Geo_test`.
8. Пароль передан только out-of-band и не хранится в проектных артефактах.
9. После handoff пароль должен быть немедленно сменен клиентом.

### Runtime service account

Текущий live contour использует:

- `geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`

Примечание:

в текущем клиентском проекте все 4 Cloud Run services работают под одним service account. Для enterprise handoff это допустимо как текущая production конфигурация. При дальнейшем ужесточении security можно разделить service accounts по сервисам без изменения domain architecture.

## 9. Текущие production URLs

- Backend: `https://geoproperty-scout-qld-143133580351.europe-west1.run.app`
- Intake agent: `https://geo-intake-agent-143133580351.europe-west1.run.app`
- Spatial planning agent: `https://geo-spatial-planning-agent-143133580351.europe-west1.run.app`
- Vision analysis agent: `https://geo-vision-analysis-agent-143133580351.europe-west1.run.app`

## 10. Runtime configuration surface

### Backend env

Ключевые backend values:

- `ENVIRONMENT=prod`
- `GCP_PROJECT_ID=geo-project-498406`
- `GOOGLE_CLOUD_PROJECT=geo-project-498406`
- `VERTEX_PROJECT=geo-project-498406`
- `PUBSUB_TOPIC_NAME=geo-property-tasks`
- `PUBSUB_SUBSCRIPTION_ID=geo-property-tasks-sub`
- `PUBSUB_PUSH_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub`
- `GEO_INTAKE_AGENT_SERVICE_URL=https://geo-intake-agent-143133580351.europe-west1.run.app/invoke`
- `GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app/invoke`
- `GEO_VISION_ANALYSIS_AGENT_SERVICE_URL=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app/invoke`
- `GEO_INTAKE_AGENT_AUDIENCE=https://geo-intake-agent-143133580351.europe-west1.run.app`
- `GEO_SPATIAL_PLANNING_AGENT_AUDIENCE=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app`
- `GEO_VISION_ANALYSIS_AGENT_AUDIENCE=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app`
- `GEO_VISION_CALLBACK_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/agent-callback/vision`
- `GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`
- `GEO_AGENT_REQUEST_TIMEOUT_SECONDS=60`
- `GEO_AGENT_MAX_RETRIES=1`

### Agent env

Каждый agent service использует:

- `ENVIRONMENT=prod`
- `LLM_PROVIDER=gemini_structured`
- `LLM_GATEWAY_MODE=live`
- `VERTEX_PROJECT=geo-project-498406`
- `VERTEX_LOCATION=global`
- `VERTEX_TEXT_MODEL=gemini-2.5-flash`
- `VERTEX_VISION_MODEL=gemini-2.5-flash`
- `GOOGLE_GENAI_USE_VERTEXAI=true`
- `GOOGLE_CLOUD_PROJECT=geo-project-498406`
- `GOOGLE_CLOUD_LOCATION=global`
- `AGENT_SERVICE_EXPECTED_AUDIENCE=<service-url>`
- `AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com`

## 11. Deployment порядок

Правильный порядок деплоя:

1. задеплоить `geo-intake-agent`;
2. задеплоить `geo-spatial-planning-agent`;
3. задеплоить `geo-vision-analysis-agent`;
4. выдать backend runtime service account роль `run.invoker` на каждый agent service;
5. задеплоить или обновить `geoproperty-scout-qld` с URL и audience этих agent services;
6. проверить `/health` backend;
7. выполнить direct smoke по agent services;
8. выполнить end-to-end test через Telegram.

## 12. Команды деплоя

Ниже приведены рабочие команды под текущий клиентский contour.

Перед деплоем:

```bash
gcloud auth login
gcloud config set project geo-project-498406
gcloud config set run/region europe-west1
```

### 12.1 Деплой `geo-intake-agent`

```bash
gcloud run deploy geo-intake-agent \
  --source . \
  --region europe-west1 \
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --no-allow-unauthenticated \
  --command uvicorn \
  --args "src.adk_agents.geo_intake_agent.main:app,--host,0.0.0.0,--port,8080" \
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-intake-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

### 12.2 Деплой `geo-spatial-planning-agent`

```bash
gcloud run deploy geo-spatial-planning-agent \
  --source . \
  --region europe-west1 \
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --no-allow-unauthenticated \
  --command uvicorn \
  --args "src.adk_agents.geo_spatial_planning_agent.main:app,--host,0.0.0.0,--port,8080" \
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

### 12.3 Деплой `geo-vision-analysis-agent`

```bash
gcloud run deploy geo-vision-analysis-agent \
  --source . \
  --region europe-west1 \
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --no-allow-unauthenticated \
  --command uvicorn \
  --args "src.adk_agents.geo_vision_analysis_agent.main:app,--host,0.0.0.0,--port,8080" \
  --set-env-vars "ENVIRONMENT=prod,LLM_PROVIDER=gemini_structured,LLM_GATEWAY_MODE=live,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,VERTEX_TEXT_MODEL=gemini-2.5-flash,VERTEX_VISION_MODEL=gemini-2.5-flash,AGENT_SERVICE_EXPECTED_AUDIENCE=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app,AGENT_ALLOWED_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GOOGLE_GENAI_USE_VERTEXAI=true,GOOGLE_CLOUD_PROJECT=geo-project-498406,GOOGLE_CLOUD_LOCATION=global"
```

### 12.4 Выдать backend runtime право вызывать agents

```bash
gcloud run services add-iam-policy-binding geo-intake-agent \
  --region europe-west1 \
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --role=roles/run.invoker

gcloud run services add-iam-policy-binding geo-spatial-planning-agent \
  --region europe-west1 \
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --role=roles/run.invoker

gcloud run services add-iam-policy-binding geo-vision-analysis-agent \
  --region europe-west1 \
  --member=serviceAccount:geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --role=roles/run.invoker
```

### 12.5 Деплой `geoproperty-scout-qld`

```bash
gcloud run deploy geoproperty-scout-qld \
  --source . \
  --region europe-west1 \
  --service-account geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --allow-unauthenticated \
  --set-secrets "TELEGRAM_BOT_TOKEN=TELEGRAM_BOT_TOKEN:latest" \
  --set-secrets "TELEGRAM_WEBHOOK_SECRET=TELEGRAM_WEBHOOK_SECRET:latest" \
  --set-secrets "STATUS_ENDPOINT_TOKEN=STATUS_ENDPOINT_TOKEN:latest" \
  --set-secrets "GOOGLE_OAUTH_CLIENT_ID=GOOGLE_OAUTH_CLIENT_ID:latest" \
  --set-secrets "GOOGLE_OAUTH_CLIENT_SECRET=GOOGLE_OAUTH_CLIENT_SECRET:latest" \
  --set-secrets "GOOGLE_OAUTH_REFRESH_TOKEN=GOOGLE_OAUTH_REFRESH_TOKEN:latest" \
  --set-env-vars "ENVIRONMENT=prod,GCP_PROJECT_ID=geo-project-498406,GOOGLE_CLOUD_PROJECT=geo-project-498406,VERTEX_PROJECT=geo-project-498406,VERTEX_LOCATION=global,PUBSUB_TOPIC_NAME=geo-property-tasks,PUBSUB_SUBSCRIPTION_ID=geo-property-tasks-sub,PUBSUB_PUSH_SERVICE_ACCOUNT_EMAIL=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,PUBSUB_PUSH_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/pubsub,GOOGLE_SHEETS_SPREADSHEET_ID=1BrIjEZVJ7E41lFbND-qvo3B0WtrrARiKraZJpHBLvd4,GOOGLE_DRIVE_FOLDER_ID=1nMRwnP1xfE0fiLarMnKO0JWHqo4z7G50,GOOGLE_DRIVE_CHUNK_MAP_FOLDER_ID=1mYL5YBSSmtloavKfC0fbAV4U57jl9nzR,GEO_INTAKE_AGENT_SERVICE_URL=https://geo-intake-agent-143133580351.europe-west1.run.app/invoke,GEO_SPATIAL_PLANNING_AGENT_SERVICE_URL=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app/invoke,GEO_VISION_ANALYSIS_AGENT_SERVICE_URL=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app/invoke,GEO_INTAKE_AGENT_AUDIENCE=https://geo-intake-agent-143133580351.europe-west1.run.app,GEO_SPATIAL_PLANNING_AGENT_AUDIENCE=https://geo-spatial-planning-agent-143133580351.europe-west1.run.app,GEO_VISION_ANALYSIS_AGENT_AUDIENCE=https://geo-vision-analysis-agent-143133580351.europe-west1.run.app,GEO_VISION_CALLBACK_AUDIENCE=https://geoproperty-scout-qld-143133580351.europe-west1.run.app/agent-callback/vision,GEO_VISION_AGENT_CALLER_SERVICE_ACCOUNTS=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com,GEO_AGENT_REQUEST_TIMEOUT_SECONDS=60,GEO_AGENT_MAX_RETRIES=1"
```

## 13. Post-deploy smoke checks

### Backend health

```bash
curl -H "X-Status-Token: <STATUS_ENDPOINT_TOKEN>" \
  https://geoproperty-scout-qld-143133580351.europe-west1.run.app/health
```

### Проверка Cloud Run services

```bash
gcloud run services list --region europe-west1
```

### Проверка direct invoke agent service

Используется service account impersonation и Google OIDC:

```bash
gcloud auth print-identity-token \
  --impersonate-service-account=geoproperty-runtime@geo-project-498406.iam.gserviceaccount.com \
  --audiences=https://geo-intake-agent-143133580351.europe-west1.run.app \
  --include-email
```

После этого можно выполнить `POST /invoke` на нужный agent service.

## 14. Что уже проверено по новому contour

Подтверждено:

- backend отвечает на `/health` с runtime token;
- `geo-intake-agent` отвечает на direct invoke;
- `geo-spatial-planning-agent` отвечает на direct invoke;
- `geo-vision-analysis-agent` отвечает на direct invoke;
- backend переключен на external agent URLs;
- agents работают как отдельные Cloud Run services, а не как embedded runtime внутри backend.

## 15. Что должен знать новый разработчик

1. Backend больше не содержит embedded agent execution path.
2. Все bounded agents деплоятся отдельно.
3. Backend вызывает agents по internal authenticated HTTP.
4. Firestore остается source of truth для task state.
5. Google Sheets — это export/config surface, а не state engine.
6. Google Drive — это storage surface для artifacts.
7. AI agents не должны получать side effects.
8. Любое масштабирование должно идти через новый отдельный bounded agent service, а не через возврат к embedded backend contour.

## 16. Связанные документы

- `docs/CLOUD_RUN_DEPLOYMENT.md`
- `docs/CLIENT_PROJECT_DESCRIPTION_RU.md`
- `docs/GOOGLE_SHEETS_CONFIGURATION.md`
- `docs/GOOGLE_DRIVE_OAUTH_SETUP.md`
- `docs/PROJECT_SOURCE_REFERENCE.md`
- `docs/TESTS_REFERENCE.md`

## 17. Итог

GeoProperty Scout QLD сейчас передается как enterprise-ready 4-service Cloud Run contour:

- один backend orchestrator;
- три отдельных bounded AI agent services;
- client-owned GCP infrastructure;
- client-owned Google Sheets и Google Drive surfaces;
- clear deployment commands и handoff knowledge для дальнейшего сопровождения.
