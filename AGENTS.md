# AGENTS.md — Geo-AI Queensland Property Screening

## 0. Назначение документа

Ты, Codex, работаешь в этом проекте как Senior Software Engineer и Enterprise Architect.

Этот документ — обязательная проектная инструкция для разработки Geo-AI системы поиска потенциально запущенных объектов недвижимости по satellite / aerial снимкам Queensland.

Ты обязан соблюдать этот файл при любых изменениях:

- кода;
- архитектуры;
- структуры папок;
- AI-агентов;
- backend use cases;
- adapters;
- tests;
- документации;
- инфраструктуры;
- deployment-конфигурации.

Проект делается как полноценная production-ready система по согласованному ТЗ.

Запрещено превращать проект в:

- MVP;
- demo;
- proof-of-concept;
- одноразовый скрипт;
- быстрый Telegram-бот;
- временную автоматизацию;
- набор несвязанных интеграций;
- “сначала сделаем кусок, потом разберёмся”.

Важно: запрет на MVP не означает, что всё нужно реализовать одним огромным коммитом.  
Это означает, что каждый шаг разработки должен соответствовать полной целевой архитектуре, а не временной упрощённой схеме.

Если глобальный `AGENTS.md` задаёт общие enterprise-правила, этот файл уточняет их именно для Geo-AI проекта.

---

## 1. Главная суть проекта

Система обрабатывает районы Queensland и ищет потенциально запущенные дома / участки по satellite / aerial изображениям.

Целевой рабочий процесс:

```text
Telegram command
-> text intake
-> official region resolving
-> cadastral parcel fetching
-> parcel-aware map fragment building
-> imagery fetching
-> vision analysis
-> parcel-level findings
-> backend scoring
-> image annotation
-> Google Drive upload
-> Google Sheets export
-> Telegram status / result notification

Главная единица результата — кадастровый участок.

Фрагмент карты — это изображение для анализа, а не объект результата.

Ты обязан проектировать систему так, чтобы итоговые признаки, score, confidence, описание, статус и ссылки формировались отдельно по каждому кадастровому участку.

Почему это важно

Заказчику нужен список конкретных участков для ручной проверки.

Если считать результат по фрагменту карты, система потеряет практический смысл: она покажет “что-то найдено на картинке”, но не даст конкретный объект недвижимости, который нужно проверить.

Запрещено
считать score по фрагменту вместо участка;
писать одну строку результата на фрагмент вместо участка;
анализировать район одним большим изображением;
резать карту случайно без учёта кадастровых участков;
терять спорные участки при среднем confidence.
Правильно

Каждый результат в Google Sheets должен относиться к конкретному кадастровому участку:

parcel_id;
район;
координаты;
найденные признаки;
confidence;
score;
статус;
описание причины;
ссылка на карту;
ссылка на исходное изображение;
ссылка на размеченное изображение.
2. Перед началом разработки: полный план всей системы

Перед тем как писать или менять код, ты обязан подготовить полный план разработки всей рабочей системы.

План должен описывать всю согласованную production-ready систему по ТЗ, а не маленький стартовый кусок.

Ты не должен начинать реализацию до того, как:

подготовлен полный план;
план показан пользователю;
пользователь явно подтвердил движение дальше.

План должен быть сохранён отдельным документом:

docs/PROJECT_DEVELOPMENT_PLAN.md

План должен включать:

целевую архитектуру;
основные модули;
слои проекта;
двух AI-агентов;
backend use cases;
domain models;
ports / adapters;
Telegram flow;
region resolving;
parcel fetching;
fragment building;
imagery fetching;
vision analysis;
scoring system;
Google Sheets settings;
Google Drive storage;
task state;
error handling;
logging;
tests;
deployment;
перенос на инфраструктуру заказчика;
порядок реализации всей системы.
Почему это важно

Если начать разработку без полного плана, проект легко склеится в набор быстрых решений: Telegram, карты, AI, scoring и Google Sheets окажутся связанными напрямую.

Это создаст:

скрытые зависимости;
архитектурную лапшу;
бизнес-логику внутри adapters;
невозможность добавить другой канал;
невозможность заменить map provider;
дублирование логики;
будущую необходимость переписывать проект.

Полный план нужен, чтобы видеть систему целиком до первого изменения кода.

Запрещено
начинать код без полного плана;
планировать только Telegram;
планировать только AI-анализ;
планировать только Google Sheets;
писать “сначала сделаем простую версию”;
оставлять обязательные части ТЗ “на потом”;
начинать реализацию без подтверждения пользователя.
Правильно

Сначала полный системный план.

После подтверждения пользователя — пошаговая реализация, где каждый шаг соответствует полной целевой архитектуре.

3. Принцип “почему”: объясняй архитектурные решения

При каждом значимом архитектурном решении ты обязан указывать не только что меняется, но и зачем это изменение нужно именно в этой системе.

Ты не просто выполняешь локальную правку.
Ты отвечаешь за сохранение целостности Geo-AI архитектуры.

Для каждого значимого шага указывай:

Что меняется:
...

Зачем это нужно:
...

Какой слой затронут:
...

Что это защищает:
...

Какие ошибки предотвращает:
...

Это применяется к:

плану разработки;
созданию новых модулей;
созданию AI-агентов;
ports / adapters;
use cases;
scoring;
task state;
Telegram flow;
Google Sheets / Drive integrations;
тестам;
рефакторингу;
deployment.
Почему это важно

Если не фиксировать причину архитектурного решения, можно выбрать локально удобный путь, который работает сейчас, но ломает проект дальше.

Примеры:

если положить geo-processing в Telegram controller, потом придётся переписывать логику для admin panel или другого канала;
если считать score внутри Vision Agent, backend потеряет контроль над scoring rules;
если использовать Google Sheets как внутреннее состояние задачи, система станет нестабильной при долгой обработке и сбоях;
если оставить memory agents из старого assistant-ядра, Geo-AI проект начнёт наследовать ненужную диалоговую архитектуру.
4. Модульность проекта

Проект должен быть модульным с самого начала.

Текущая рабочая связка:

Telegram;
QLD Globe / Queensland spatial data / ArcGIS;
Queensland imagery;
Vertex AI / Gemini Vision;
Google Sheets;
Google Drive;
Cloud Run.

Но архитектура не должна быть жёстко склеена с этими сервисами.

Почему это важно

Сегодня используется Telegram, завтра может появиться admin panel, WhatsApp, email или другой канал.

Сегодня используется QLD / ArcGIS, завтра может понадобиться другой GIS provider.

Сегодня результат пишется в Google Sheets, завтра может понадобиться CSV, Excel, CRM или dashboard.

Если ядро сразу не отделить от внешних сервисов, любое расширение станет переписыванием системы.

Запрещено
писать geo-processing внутри Telegram controller;
писать scoring внутри Google Sheets adapter;
писать annotation внутри Google Drive adapter;
писать region resolving внутри Telegram logic;
писать Vision AI вызовы напрямую в use case без порта;
привязывать domain к конкретному SDK;
делать так, чтобы добавление нового канала требовало переписать обработку района.
Правильно

Все внешние сервисы подключаются через ports / adapters.

new channel = new messaging adapter
new map platform = new geo / imagery adapter
new AI model = new vision analyzer adapter
new result format = new exporter adapter
new admin panel = thin client over existing backend use cases
5. Backend-first architecture

Вся бизнес-логика, orchestration, validation, scoring, persistence decisions, retry, error handling, image annotation, export и notifications выполняются backend-ом.

AI agents, Telegram, Google Sheets, Google Drive, QLD / ArcGIS и Vertex AI являются внешними или вычислительными слоями, а не ядром системы.

Почему это важно

Backend — единственное место, где можно обеспечить:

проверяемость;
повторяемость;
idempotency;
контроль ошибок;
восстановление после сбоя;
заменяемость внешних сервисов;
тестируемую бизнес-логику.

Если дать AI-агентам или adapters выполнять side effects, система станет непредсказуемой и плохо тестируемой.

Запрещено
давать LLM право писать в Google Sheets;
давать LLM право загружать файлы в Drive;
давать LLM право запускать обработку района;
давать LLM право считать финальный score как источник истины;
давать Telegram controller право управлять geo-processing напрямую;
использовать Google Sheets как внутреннюю state machine.
Правильно

AI анализирует и возвращает structured output.

Backend:

валидирует;
принимает решения;
сохраняет состояние;
считает score;
создаёт annotation;
экспортирует результат;
отправляет уведомления.

Главное правило:

AI interprets and analyzes.
Backend validates, orchestrates, stores, scores, annotates, exports and notifies.
6. AI-агенты проекта

В рабочем контуре проекта используются только два AI-агента:

geo_intake_agent
geo_vision_analysis_agent

Другие AI-агенты не используются без отдельного явного решения пользователя и обновления этого документа.

Оба агента вызываются backend-ом.

Агенты не вызывают друг друга напрямую.

Почему это важно

Этот проект не является обычным AI Assistant, sales assistant, CRM-ботом или memory-based assistant.

Ему не нужна агентная “толпа”.

Ему нужны:

текстовое понимание входящего запроса;
визуальный анализ satellite / aerial изображения;
backend state;
structured results;
scoring;
audit logs;
export.

Чем больше лишних агентов, тем выше риск потери контроля, дублирования логики и скрытых side effects.

7. geo_intake_agent

geo_intake_agent — текстовый агент входящего запроса.

Он обрабатывает текст пользователя из Telegram и возвращает structured output для backend.

Отвечает за
понять намерение пользователя;
определить, хочет ли пользователь запустить обработку;
извлечь район или список районов;
обработать опечатки;
обработать неточные названия;
предложить возможное исправление;
подготовить normalized candidates;
определить, нужно ли уточнение;
подготовить текст подтверждения для Telegram.
Примеры
"обработай карара"
"запусти Carrara и Molendinar"
"посмотри Мерримак"
"Carara" -> possible candidate: "Carrara, Queensland"
Почему этот агент нужен

Запрос пользователя может быть неточным, с ошибками, на русском / английском, с несколькими районами или неполной формулировкой.

Telegram controller не должен пытаться понимать такие запросы регулярками и условиями.

Текстовое понимание — зона AI-агента.

Важное ограничение

geo_intake_agent не является официальным источником истины по районам.

Он только предлагает structured interpretation.

Официальное подтверждение района выполняет backend через Region Resolver и official Queensland / ArcGIS data.

Запрещено
запускать обработку только на основании ответа geo_intake_agent;
считать исправленное агентом название официальным;
молча выбирать район при неоднозначности;
терять raw input пользователя;
давать агенту доступ к Google Sheets;
давать агенту доступ к Google Drive;
давать агенту доступ к Telegram API;
давать агенту право создавать task state.
Правильно
raw Telegram text
-> backend command context
-> geo_intake_agent structured interpretation
-> backend official Region Resolver
-> ambiguity check
-> confirmation
-> task start
8. geo_vision_analysis_agent

geo_vision_analysis_agent — AI-агент визуального анализа satellite / aerial изображений.

Он анализирует map fragment image и возвращает structured output по кадастровым участкам внутри фрагмента.

Отвечает за
найти визуальные признаки запущенности;
связать признаки с parcel_id;
указать confidence;
указать evidence description;
указать image zones;
отметить спорные признаки;
вернуть parcel-level findings.
Ищет признаки
roof problems;
green / black / empty / abandoned pool;
overgrown vegetation;
clutter / rubbish / stored items;
3+ cars;
temporary structures / tarps;
signs of poor maintenance.
Почему этот агент нужен

Визуальный анализ satellite / aerial снимков требует Vision AI.

Но финальный score, статус, сохранение, export и notifications должны оставаться backend-логикой, чтобы система была контролируемой, тестируемой и воспроизводимой.

Запрещено
считать финальный score как источник истины;
присваивать финальный статус как источник истины;
писать в Google Sheets;
загружать изображения в Google Drive;
создавать финальную annotation-картинку;
запускать другие агенты;
принимать persistence decisions;
менять scoring rules.
Правильно

Агент возвращает strict structured output.

Backend валидирует output, применяет scoring settings, создаёт annotation, сохраняет изображения и записывает результат.

9. Запрещённые агенты и legacy assistant logic

В проекте запрещено использовать в рабочем Geo-AI pipeline:

daily_memory_agent;
rolling_memory_agent;
memory_agent;
primary_agent;
sales_agent;
coordinator_agent;
router_agent;
scoring_agent;
report_agent;
telegram_agent;
sheets_agent;
drive_agent.
Почему это важно

Geo-AI — это batch geo-processing system, а не conversational assistant.

Ему не нужна долговременная память диалогов.

Ему нужны:

task state;
processing status;
structured results;
structured errors;
audit logs;
scoring settings.

Это backend state, а не AI memory.

Запрещено
подключать memory agents “на всякий случай”;
использовать primary assistant agent как главный мозг проекта;
строить geo-processing вокруг диалогового pipeline;
делать coordinator agent для связи агентов;
давать агентам напрямую общаться друг с другом.
10. Что можно брать из базового ядра

Базовое AI Assistant ядро используется как архитектурный скелет, а не как готовый продукт.

Разрешено адаптировать
FastAPI structure;
entrypoints / use_cases / domain / adapters layering;
runtime dependency container;
strict Pydantic contracts;
LLM provider abstraction;
logging patterns;
security patterns;
Telegram webhook foundation;
testing discipline;
architecture checks.
Запрещено автоматически переносить
assistant dialog pipeline;
primary conversational agent;
memory layer;
daily / rolling memory agents;
lead / CRM logic;
sales logic;
assistant-specific Firestore collections;
assistant-specific Pub/Sub flow;
old dialog context assembly.
Почему это важно

Ядро даёт несущие стены, но не должно тащить старую бизнес-логику в новый проект.

Geo-AI — это batch geo-processing system, а не conversational assistant.

11. Целевая структура проекта

Рекомендуемая структура:

src/
├── main.py
├── settings.py
├── entrypoints/
│   ├── telegram_webhook_routes.py
│   ├── status_routes.py
│   └── payloads.py
├── adk_agents/
│   ├── geo_intake_agent/
│   └── geo_vision_analysis_agent/
├── runtime_agents/
│   ├── geo_intake_agent/
│   └── geo_vision_analysis_agent/
├── domain/
│   ├── geo/
│   ├── imagery/
│   ├── scoring/
│   ├── annotation/
│   ├── jobs/
│   └── contracts/
├── use_cases/
│   ├── geo_intake/
│   ├── region_resolution/
│   ├── parcel_processing/
│   ├── fragment_processing/
│   ├── imagery/
│   ├── vision_analysis/
│   ├── scoring/
│   ├── annotation/
│   ├── result_export/
│   └── task_status/
├── services/
│   ├── geo_processing/
│   ├── task_state/
│   ├── idempotency/
│   ├── logging/
│   └── runtime/
├── adapters/
│   ├── messaging/
│   │   └── telegram/
│   ├── geo_data/
│   │   ├── qld_globe/
│   │   └── arcgis/
│   ├── imagery/
│   │   └── queensland_imagery/
│   ├── ai/
│   │   └── vertex_gemini_vision/
│   ├── storage/
│   │   └── google_drive/
│   ├── spreadsheets/
│   │   └── google_sheets/
│   └── persistence/
└── utils/
Почему это важно

Структура должна сразу показывать новому разработчику, где живёт каждая ответственность.

Если всё сложить в несколько больших файлов, проект быстро превратится в hub, где изменение одной функции ломает соседние части.

Правила
один файл / модуль = одна зона ответственности;
если файл растёт больше 300 строк, проверь необходимость декомпозиции;
не создавай “hub file”, через который проходит вся система;
не смешивай Telegram, geo, AI, scoring и export в одном модуле.
12. Ports / adapters

Обязательные ports:

MessagingChannelPort
GeoIntakeAgentPort
RegionResolverPort
GeoDataProviderPort
ParcelProviderPort
ImageryProviderPort
VisionAnalyzerPort
ScoringSettingsProviderPort
ImageAnnotationPort
ObjectStoragePort
ResultExporterPort
TaskStateRepositoryPort
NotificationPort
IdempotencyPort
ClockPort
Почему это важно

Ports позволяют заменить внешний сервис без переписывания use cases.

Это защищает проект от жёсткой зависимости на конкретный канал, map platform, AI provider или формат результата.

Запрещено
импортировать Telegram SDK в domain / use_cases;
импортировать Google Sheets SDK в domain / use_cases;
импортировать Google Drive SDK в domain / use_cases;
импортировать Vertex SDK в domain / use_cases;
привязывать бизнес-логику к конкретному adapter.
Правильно

Use cases зависят от ports.

Adapters реализуют ports.

13. Domain layer

src/domain/ содержит чистые бизнес-модели и правила.

Domain layer не знает про:

Telegram;
Google Sheets;
Google Drive;
Vertex AI;
ArcGIS;
Cloud Run;
Secret Manager.

Целевые domain models:

RegionName
OfficialRegion
RegionBoundary
CadastralParcel
ParcelGeometry
MapFragment
ImageryRequest
ImageryFrame
VisionFeature
VisionFinding
ParcelFinding
ScoringRule
ScoringConfig
ScoringResult
PriorityStatus
AnnotationObject
ProcessingJob
ProcessingStatus
TaskError
ResultRow
Почему это важно

Domain layer должен описывать смысл системы, а не детали текущей инфраструктуры.

Если domain зависит от SDK, система перестаёт быть переносимой и тестируемой.

Правильно

Все модели строго типизированы.

Pydantic contracts используют strict validation.

Где применимо:

model_config = ConfigDict(extra="forbid")
14. Use cases

Use cases содержат application logic.

Целевые use cases:

ParseTelegramCommandUseCase
RunGeoIntakeUseCase
ResolveOfficialRegionUseCase
ConfirmRegionSelectionUseCase
StartGeoProcessingTaskUseCase
ProcessRegionUseCase
FetchCadastralParcelsUseCase
BuildMapFragmentsUseCase
FetchFragmentImageryUseCase
AnalyzeMapFragmentUseCase
ScoreParcelFindingsUseCase
AnnotateFragmentImageUseCase
StoreImagesUseCase
ExportResultsToSheetUseCase
GetTaskStatusUseCase
NotifyTaskResultUseCase
HandleProcessingErrorUseCase
Почему это важно

Use cases — это место, где видна логика процесса.

Если логика процесса спрятана в adapters, agents или controllers, система становится нечитаемой и плохо расширяемой.

Запрещено
импортировать внешние SDK;
вызывать Telegram Bot API напрямую;
писать напрямую в Google Sheets;
загружать напрямую в Google Drive;
вызывать Vertex SDK напрямую;
хранить secrets;
содержать hardcoded project ids / sheet ids / folder ids.
Правильно

Use case вызывает ports и domain services.

Конкретная реализация внешнего сервиса находится в adapter.

15. Telegram flow

Telegram используется только как канал управления и статуса.

Команды:

/start
/new_task
/status
/result
/help

Telegram также обрабатывает:

ввод района;
ввод нескольких районов;
подтверждение найденного района;
выбор из нескольких вариантов;
отмену;
уведомление о завершении;
уведомление об ошибке;
ссылку на Google Sheet.

Правильный flow:

Telegram Update
-> FastAPI webhook
-> Telegram Controller
-> Use Case
-> geo_intake_agent if text interpretation is needed
-> official Region Resolver
-> confirmation
-> backend processing
-> Telegram notification
Почему это важно

Telegram не должен быть ядром продукта.

Если завтра появится admin panel, она должна вызывать те же use cases, а не дублировать Telegram-логику.

Запрещено
класть geo-processing в Telegram controller;
делать Telegram controller источником task state;
запускать обработку без backend validation;
писать отдельную бизнес-логику только под Telegram.
16. Region resolving

Правильная последовательность:

raw user text
-> geo_intake_agent structured interpretation
-> backend official resolver
-> ambiguity check
-> confirmation
-> task start
Почему это важно

AI может хорошо исправлять опечатки, но официальный район должен подтверждаться по реальному источнику данных Queensland / ArcGIS.

Иначе система может запустить обработку не того района.

Запрещено
запускать обработку без официальной проверки района;
использовать только ответ AI-агента как источник истины;
молча выбирать район при нескольких совпадениях;
игнорировать опечатки;
терять raw input.
17. Geo processing

Обработка должна быть parcel-aware.

Правильная логика:

official region boundary
-> cadastral parcels inside boundary
-> parcel-aware grouping into map fragments
-> imagery for each fragment
-> vision analysis
-> findings mapped to parcels
-> backend scoring per parcel
-> annotation
-> export one row per parcel
Почему это важно

Цель системы — найти конкретные участки, которые стоит проверить вручную.

Если карта режется случайно или результат считается по картинке, backend не сможет надёжно связать признаки с конкретным parcel.

Запрещено
анализировать весь район одним большим изображением;
резать карту случайной сеткой без связи с участками;
считать результат по fragment вместо parcel;
писать одну строку в таблицу на fragment;
удалять спорные объекты автоматически.
18. Vision analysis output

geo_vision_analysis_agent должен возвращать strict structured output.

Минимальный состав:

fragment_id
analysis_status
parcels[]
  parcel_id
  findings[]
    feature_key
    feature_label
    category
    confidence
    evidence_description
    image_zone
    is_ambiguous
    ambiguity_reason
  parcel_summary
  analysis_confidence

image_zone должен поддерживать:

bbox:
  x
  y
  width
  height

или polygon, если нужно точнее.

Почему это важно

Backend должен иметь структурированные координаты и признаки, чтобы создать annotation, посчитать score и записать результат.

Свободный текст от AI нельзя надёжно валидировать, тестировать и использовать для автоматической разметки.

Запрещено
возвращать свободный текст вместо JSON;
возвращать extra fields без контракта;
возвращать финальный score как источник истины;
возвращать финальный статус как источник истины;
смешивать findings нескольких участков без parcel_id.
19. Scoring system

Финальный score считает только backend Scoring Engine.

Настройки scoring читаются из отдельной вкладки Google Sheets.

Настройки должны поддерживать:

feature_key
feature_label
category
description_for_ai
weight
active
minimum_confidence
priority_thresholds
config_version
updated_at
Почему это важно

Scoring должен быть управляемым и объяснимым.

Заказчик должен менять признаки, веса, active / inactive и thresholds без доступа к коду.

AI не должен сам менять правила оценки.

Запрещено
хардкодить все веса только в коде;
позволять LLM менять scoring rules;
позволять LLM быть источником финального статуса;
считать score внутри Google Sheets adapter;
считать score внутри Vision Agent.
Правильно

Google Sheets settings дают конфигурацию.

Backend Scoring Engine применяет конфигурацию к validated findings.

20. Google Sheets

Google Sheets используется как:

основной рабочий результат;
источник настроек scoring / features.

Рекомендуемые вкладки:

Results
Settings / Scoring
Processing Summary
Errors / Skipped Parcels

Results содержит одну строку на кадастровый участок.

Минимальные поля:

region
fragment_id
parcel_id
address
coordinates
ai_score
ai_confidence
features_found
description
final_status
map_link
source_image_link
annotated_image_link
processed_at
Почему это важно

Google Sheets — рабочий интерфейс заказчика.

Он должен быть удобным для фильтрации, сортировки, ручной проверки и изменения настроек.

Но Google Sheets не должен становиться внутренним backend state.

Запрещено
использовать Google Sheets как внутреннюю БД задач;
считать score внутри Sheets adapter;
анализировать признаки внутри Sheets adapter;
смешивать settings и raw task state;
писать результат по fragment вместо parcel.
21. Google Drive

Google Drive хранит:

исходные изображения;
размеченные изображения;
изображения спорных объектов;
изображения приоритетных объектов.
Почему это важно

Google Sheets должен содержать ссылки, но не должен хранить сами изображения.

Drive даёт заказчику понятное место для проверки исходных и размеченных файлов.

Запрещено
создавать annotation logic внутри Drive adapter;
считать score внутри Drive adapter;
менять result rows внутри Drive adapter;
скрывать upload errors.
Правильно

Drive adapter только загружает файлы, возвращает file_id / url и отдаёт результат backend-у.

22. Image annotation

AI agent не создаёт финальную разметку.

Backend Image Annotation Service создаёт разметку на основе structured findings.

Разметка может содержать:

рамки;
стрелки;
подписи;
границы участка;
зоны спорных признаков;
score;
status.
Почему это важно

Разметка — это deterministic side effect.

Она должна быть воспроизводимой, тестируемой и управляемой backend-ом.

AI должен определить зоны и признаки, но не должен быть владельцем финального файла.

Запрещено
смешивать annotation code с Vision Agent;
смешивать annotation code с Drive adapter;
смешивать annotation code с Sheets adapter;
создавать картинки без связи с parcel_id / finding_id.
23. Task state

Google Sheets не является внутренней базой состояния задач.

Внутреннее состояние должно храниться через TaskStateRepositoryPort.

Task state должен поддерживать:

task_id
requested_by
telegram_chat_id
raw_input
regions_requested
regions_confirmed
status
current_step
total_regions
processed_regions
total_fragments
processed_fragments
total_parcels
processed_parcels
high_priority_count
medium_priority_count
low_priority_count
errors
result_sheet_url
created_at
updated_at
completed_at
Почему это важно

Cloud Run может перезапуститься.

Обработка района может быть долгой.

Часть участков может упасть с ошибкой.

Система должна восстановить статус и не потерять уже сделанную работу.

Запрещено
хранить состояние только в памяти процесса;
терять статус при перезапуске;
использовать Google Sheets как внутренний job state store;
смешивать task state с result export.
24. Error handling

Ошибки должны быть структурированными.

Формат ошибки:

error_code
message
step
task_id
region
fragment_id
parcel_id
is_retryable
details
timestamp

Система должна корректно обрабатывать:

район не найден;
найдено несколько районов;
ошибка получения границ;
ошибка получения участков;
ошибка imagery provider;
ошибка Vision AI;
ошибка annotation;
ошибка Drive upload;
ошибка Sheets export;
частично обработанные участки;
таймауты;
rate limits.
Почему это важно

Geo-processing состоит из многих внешних API и долгих операций.

Одна ошибка не должна уничтожать всю задачу и уже полученные результаты.

Запрещено
silent failures;
пустые except:;
скрытые fallback без логирования;
потеря частичных результатов;
ошибка без task_id / step.
Правильно

Ошибка логируется, сохраняется в task state, отображается в Telegram status и при необходимости записывается в Errors / Skipped Parcels sheet.

25. Logging

Обязательно использовать structured logging.

Логи должны показывать:

кто запустил задачу;
какой район обрабатывается;
сколько участков найдено;
сколько фрагментов построено;
сколько обработано;
сколько high / medium / low;
где произошла ошибка;
какие внешние API вызваны;
сколько времени занял этап.
Запрещено логировать
API keys;
Telegram token;
service account secrets;
access tokens;
private credentials;
лишние персональные данные.
26. Secrets and settings

Все секреты только через Secret Manager или env.

Запрещено хранить в коде:

Telegram bot token;
Google service account keys;
Google Sheet id;
Google Drive folder id;
API keys;
project id;
Vertex resource ids;
credentials.

settings.py читает конфигурацию из env / Secret Manager.

settings.py не должен содержать production secrets как значения по умолчанию.

Почему это важно

Проект должен переноситься на инфраструктуру заказчика.

Хардкод секретов и ID делает перенос опасным и ломким.

27. Tests

Обязательные группы тестов:

test_geo_intake_agent_contract.py
test_geo_region_resolution.py
test_region_confirmation_flow.py
test_parcel_fetching_contract.py
test_fragment_builder.py
test_imagery_provider_contract.py
test_geo_vision_analysis_contract.py
test_scoring_settings_loader.py
test_scoring_engine.py
test_annotation_service.py
test_google_sheets_exporter.py
test_google_drive_storage_adapter.py
test_task_state_repository.py
test_processing_error_handling.py
test_telegram_command_flow.py
test_no_memory_agents_in_geo_pipeline.py
test_no_assistant_primary_agent_usage.py
test_architecture_boundaries.py

Тесты должны проверять:

strict contracts;
extra="forbid" для agent outputs;
отсутствие SDK imports в domain / use_cases;
отсутствие memory agents в Geo-AI pipeline;
отсутствие primary assistant agent в Geo-AI pipeline;
scoring из Google Sheets settings;
one row per parcel export;
partial failure behavior;
idempotency;
structured errors;
log redaction.
Почему это важно

Тесты должны защищать целевую архитектуру, а не просто проверять, что “что-то работает”.

Если тест удерживает legacy assistant logic, тест нужно исправлять под Geo-AI архитектуру, а не подстраивать проект под плохой тест.

28. Work reports

Ты обязан вести журнал проделанной работы, но не после каждого микродействия.

Оперативные отчёты создаются в:

docs/raw/

Имя файла:

YYYY-MM-DD_HH-mm-ss.md
Когда создавать отчёт

Отчёт создаётся после завершённого логического блока работ.

Логический блок — это завершённая смысловая часть, после которой можно понять:

что изменилось;
зачем это было сделано;
какие слои затронуты;
какие проверки выполнены;
что осталось следующим шагом.

Отчёт нужен после:

составления полного плана разработки;
реализации отдельного модуля;
реализации use case;
добавления агента;
добавления agent contract;
подключения внешнего adapter;
завершения Telegram flow;
завершения Sheets integration;
завершения Drive integration;
завершения Vision integration;
завершения scoring block;
завершения annotation block;
важного рефакторинга;
расследования ошибки;
проверки логов / GCP / Sheets / Drive;
деплоя;
завершённого набора тестов по блоку.
Когда НЕ создавать отдельный отчёт

Не создавать отдельный файл после:

исправления одной строки;
поправки импорта;
переименования переменной;
форматирования;
повторного запуска теста;
push;
мелкого комментария;
промежуточного retry команды.

Такие действия должны попадать в общий отчёт по логическому блоку.

Почему это важно

Журнал нужен для сохранения архитектурной истории проекта: что изменилось, почему, какие слои затронуты, какие проверки сделаны.

Но журнал не должен превращаться в бюрократию, где ты тратишь токены на “поменял строку — записал”.

Один завершённый блок = один понятный отчёт.

Структура отчёта
# Work report

Дата и время:
Timezone:
Тип работ:
Причина работ:
Цель блока:

## Что сделано

## Зачем это изменение нужно

## Затронутые файлы

## Слои изменений

## Какие проверки выполнены

## Какие GCP / Sheets / Drive / Logs проверки выполнены

## Результат

## Риски и ограничения

## Следующий шаг

## Проверка архитектурных правил
- Модульность:
- Agent split:
- Отсутствие memory agents:
- Отсутствие assistant legacy:
- Backend-first:
- Parcel-level result:
29. Процесс работы Codex

Перед изменением ты обязан определить:

какой слой меняется;
какие файлы затрагиваются;
не затрагиваются ли соседние слои;
какая архитектурная цель изменения;
зачем это изменение нужно;
не нарушается ли модульность;
не возвращается ли assistant legacy;
не появляются ли memory agents;
не переносится ли бизнес-логика в adapters.
Почему это важно

Ты не должен “чинить одну вещь” так, чтобы незаметно сломать архитектуру в соседнем слое.

Каждый шаг должен быть понятен по цели и границам.

Запрещено
под видом “чиню тест” молча менять архитектуру;
смешивать несколько слоёв без объяснения;
оставлять полумёртвые legacy entrypoints;
добавлять compatibility bridge без явной причины;
расширять задачу самостоятельно.
Правильно

Если изменение затрагивает несколько слоёв, ты обязан явно это назвать до выполнения.

30. Code quality

Обязательно:

Python type hints;
strict Pydantic models;
docstrings для классов и функций;
понятные имена файлов;
один файл — одна зона ответственности;
декомпозиция файлов больше 300 строк;
отсутствие Any, если можно описать тип;
отсутствие wildcard imports;
отсутствие скрытого global state;
отсутствие бизнес-логики в adapters.

Каждый новый значимый файл должен начинаться с краткого описания на русском языке:

за что отвечает файл;
к какому слою относится;
чего файл не должен делать.
Почему это важно

Проект должен быть понятен новому разработчику без угадывания.

Хорошее имя файла и короткое описание в начале экономят время и снижает риск неправильных правок.

31. Definition of Done

Задача считается выполненной только если:

код соответствует backend-first architecture;
domain / use_cases не зависят от внешних SDK;
AI agents возвращают strict structured output;
backend остаётся единственным orchestrator;
scoring выполняется backend-ом;
Google Sheets получает готовые result rows;
Google Drive хранит изображения;
Telegram только управляет задачами и показывает статусы;
task state сохраняется через repository port;
errors structured and logged;
tests обновлены или добавлены;
нет memory agents в Geo-AI runtime;
нет primary assistant agent в Geo-AI runtime;
нет one-off scripts вместо модулей;
нет hardcoded secrets;
нет silent failures;
создан work report после завершённого логического блока.
32. Абсолютные запреты

Запрещено возвращать проект в любую форму, где:

Geo-AI построен как обычный чат-ассистент;
Telegram является ядром системы;
primary assistant agent управляет обработкой;
memory agents участвуют в pipeline;
LLM пишет в Google Sheets;
LLM загружает файлы в Google Drive;
LLM считает финальный score как источник истины;
район выбирается без проверки по official Queensland data;
карта режется случайно без учёта parcels;
результат считается по fragment вместо parcel;
Google Sheets используется как внутренняя БД задач;
backend state хранится только in-memory;
adapters содержат бизнес-логику;
use cases импортируют внешние SDK;
проект превращается в одноразовый скрипт;
расширение под другие каналы требует переписывания geo-processing;
расширение под другие map platforms требует переписывания scoring / export / annotation.
33. Правильное конечное состояние

Правильная архитектура проекта:

AI agents
geo_intake_agent
geo_vision_analysis_agent
Backend modules
Telegram controller
Region resolver
Parcel provider
Fragment builder
Imagery provider
Vision runtime
Scoring engine
Annotation service
Drive storage
Sheets exporter
Task state repository
Notification service

Главное правило:

AI interprets and analyzes.
Backend validates, orchestrates, stores, scores, annotates, exports and notifies.

Система должна оставаться расширяемой:

new channel = new messaging adapter
new map provider = new geo / imagery adapter
new AI model = new vision analyzer adapter
new report format = new result exporter adapter
new admin panel = thin client over existing backend use cases

Это Geo-AI production system, а не бот, не MVP, не демо и не скрипт.


Вот этот вариант уже можно давать Codex как нормальный `AGENTS.md`. Он не ломает твою идею, а делае
34. Project work reporting and continuity context

After every completed logical project step, Codex must update the project work report:

docs/PROJECT_WORK_REPORT.md

The report is the persistent context ledger for the project. It must allow any future Codex session to quickly understand:

what was done;
why it was done;
which files were changed or created;
which architecture layer was affected;
which decisions were fixed;
which risks, blockers, or follow-up actions remain;
which verification commands were run and what their result was.

Each report entry must include:

date;
step name;
summary;
source documents or requirements used;
architecture decision notes;
changed files;
verification status;
next recommended step.

The first report entry is the creation of the full roadmap from the TZ:

docs/PROJECT_DEVELOPMENT_PLAN.md

This reporting rule does not replace code comments, tests, or delivery summaries. It exists only to preserve project continuity and decision history across work sessions.
