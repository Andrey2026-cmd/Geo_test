# ТЗ: Skeleton Baseline для клиентских AI Assistant проектов

## 1. Назначение документа

Этот документ фиксирует полное техническое задание на создание чистого `skeleton baseline` репозитория, который используется как стартовая основа для новых клиентских AI-проектов.

Цель skeleton baseline:

- быть полностью deployable в день `0`;
- иметь уже рабочий end-to-end runtime contour;
- не содержать привязки к конкретному прошлому клиенту;
- не требовать очистки legacy после копирования;
- требовать только добавления client-specific логики, полей, интеграций и каналов.

Это не shared multi-tenant платформа и не единый runtime для нескольких клиентов.

Модель работы:

1. существует один чистый `skeleton` репозиторий;
2. для нового клиента делается копия skeleton;
3. копия получает имя клиента, отдельный GitHub, отдельный GCP project, отдельные secrets и отдельный deploy;
4. в день запуска уже работает минимальный production contour;
5. далее проект клиента развивается только вперед, без вычищения старых сущностей.

---

## 2. Главная архитектурная цель

Нужно получить минимальный, но production-ready backend skeleton, в котором уже существуют:

- входящий канал сообщений;
- event transport;
- backend orchestration;
- Firestore persistence;
- базовые агенты;
- memory pipeline;
- минимальный CRM contour;
- deploy/runtime configuration;
- observability и health checks;
- smoke-tested end-to-end путь.

После копирования skeleton под клиента должно быть возможно в течение одного рабочего дня:

- создать клиентский репозиторий;
- создать клиентский GCP project;
- задать env/secrets;
- развернуть backend и связанные runtime resources;
- подключить минимальный Telegram ingress;
- получить корректный вход сообщения, обработку агентом, запись в Firestore и отправку ответа обратно;
- включить HubSpot по минимальному контракту или оставить его отключенным без поломки runtime.

---

## 3. Принципы skeleton baseline

### 3.1. Что skeleton обязан обеспечивать

- end-to-end работоспособность без дополнительной чистки;
- нейтральность по отношению к клиентскому домену;
- строгую backend-first архитектуру;
- pluggable adapters;
- независимость клиентских копий друг от друга;
- отсутствие общих production-данных, общих secrets и общих runtime resources между клиентами.

### 3.2. Что skeleton не должен содержать

- старые client-specific prompts;
- старые названия компаний, менеджеров, отделов, воронок и бизнес-сущностей;
- старые resource ids;
- старые Firestore collection names, если они отражают конкретный бизнес;
- жесткую привязку domain layer к одному CRM;
- жесткую привязку под один единственный канал, если это ломает расширяемость;
- обязательную логику, которую потом придется вырезать в каждой клиентской копии.

### 3.3. Главный критерий правильного skeleton

После копирования нового проекта не должно возникать вопроса:

`что здесь нужно удалить?`

Должен возникать только вопрос:

`что сюда нужно добавить для этого клиента?`

---

## 4. Целевая модель использования

### 4.1. Базовый процесс

1. создать и стабилизировать один `skeleton baseline` репозиторий;
2. поддерживать его чистым и нейтральным;
3. при новом клиенте копировать только этот skeleton;
4. сразу переименовывать проект и настраивать отдельный GitHub/GCP contour;
5. выполнять bootstrap;
6. после bootstrap только добавлять клиентскую логику, поля, интеграции, агентов и каналы.

### 4.2. Что должно происходить в день `0`

В день первичного запуска у клиента должно быть готово следующее:

- рабочий webhook или другой минимальный ingress;
- рабочий Pub/Sub pipeline;
- развернутый FastAPI backend;
- рабочее подключение к Firestore;
- развернутые агенты и runtime references;
- рабочая отправка и получение сообщений;
- базовая запись событий и conversation artifacts в Firestore;
- минимальные health/status endpoints;
- успешный smoke test по end-to-end сценарию.

---

## 5. Обязательные слои skeleton

Skeleton должен быть организован по слоям.

### 5.1. `src/entrypoints/`

Слой transport ingress и HTTP routes.

Должен содержать:

- webhook routes;
- Pub/Sub push routes;
- internal task routes;
- status routes;
- request DTO validation;
- auth/policy checks;
- runtime dependency wiring.

Не должен содержать:

- бизнес-логику клиента;
- CRM-specific mapping;
- orchestration logic сложнее вызова use case;
- прямую работу с Firestore, кроме dependency composition.

### 5.2. `src/use_cases/`

Слой application/use cases.

Должен содержать:

- обработку входящего сообщения;
- генерацию ответа;
- persistence orchestration;
- CRM sync trigger policy;
- отправку ответа;
- orchestration вызовов memory-пайплайна.

Не должен содержать:

- привязку к конкретному клиентскому бизнес-процессу;
- прямой код внешних API;
- код SDK провайдера.

### 5.3. `src/domain/`

Слой чистых доменных моделей, контрактов и правил.

Должен содержать:

- нормализованные типы событий;
- contract-модели reply/system payload;
- memory contracts;
- channel-agnostic primitives;
- validation rules нейтрального уровня;
- минимальные domain policies.

Не должен содержать:

- HubSpot-only сущности как единственный вариант CRM-модели;
- client-specific стадии воронки;
- client-specific Firestore document shapes.

### 5.4. `src/adapters/`

Слой интеграций и внешнего мира.

Должен содержать:

- Firestore adapters;
- messaging adapters;
- CRM adapters;
- external API adapters;
- provider factories.

Не должен содержать:

- бизнес-решения, какие side effects нужны клиенту;
- orchestration между агентами;
- бизнес-логику домена.

### 5.5. `src/runtime_agents/`

Слой runtime transport и mapping между backend и агентами.

Должен содержать:

- request factory;
- response parser;
- response mapper;
- runtime schemas;
- semantic validators.

Не должен содержать:

- persistence decisions;
- cross-agent orchestration;
- client-specific branching logic.

### 5.6. `src/adk_agents/`

Слой определений независимых агентов.

Должен содержать:

- отдельные папки агентов;
- отдельные prompts;
- отдельные contracts;
- отдельные deploy configs;
- отдельные `agent.py`.

---

## 6. Обязательный набор агентов

Skeleton baseline должен включать три независимых агента.

### 6.1. Основной агент

Рекомендуемое нейтральное название:

- `primary_agent`

Допустимое временное название, если переименование пока не выполнено:

- `sales_agent`

Но целевое состояние skeleton должно быть нейтральным, без привязки к продажам в названии базового агента.

Задача основного агента:

- анализировать входящее сообщение;
- генерировать безопасный структурированный ответ;
- возвращать только LLM-result и намерения backend;
- не принимать решений о persistence;
- не вызывать CRM;
- не вызывать каналы;
- не вызывать другие агенты.

### 6.2. `daily_memory_agent`

Независимый агент для daily memory цикла.

Должен:

- анализировать завершенное local-day окно;
- генерировать `daily_summary`;
- опционально генерировать `active_window_update`;
- опционально генерировать `conversation_state_update`.

Не должен:

- генерировать `rolling_update`;
- знать про rolling merge;
- вызывать rolling agent;
- принимать persistence decisions;
- собирать общий memory payload.

### 6.3. `rolling_memory_agent`

Независимый агент для rolling memory цикла.

Должен:

- принимать `prior_rolling_memory`;
- принимать новый `daily_summary`;
- генерировать `rolling_update`.

Не должен:

- генерировать `daily_summary`;
- возвращать `active_window_update`;
- возвращать `conversation_state_update`;
- знать про scheduler;
- вызывать daily agent;
- принимать persistence decisions;
- собирать общий memory payload.

### 6.4. Жесткие правила по агентам

- каждый агент имеет отдельную папку;
- каждый агент имеет отдельный prompt;
- каждый агент имеет отдельные contracts;
- каждый агент имеет отдельный deploy config;
- каждый агент имеет отдельный runtime reference;
- агенты не оркестрируют друг друга;
- backend является единственным orchestrator.

---

## 7. Runtime contour skeleton

### 7.1. Обязательный day-0 runtime path

Минимально skeleton должен обеспечивать путь:

`Telegram -> Webhook -> Pub/Sub -> Backend -> Primary Agent -> Firestore -> Reply -> Telegram`

### 7.2. Обязательный memory runtime path

Минимально skeleton должен обеспечивать путь:

`Scheduler/Internal Task -> Backend closes active window -> Daily Memory Agent -> Daily validation -> Daily persistence -> Rolling Memory Agent -> Rolling validation -> Rolling persistence`

### 7.3. Что считается обязательным runtime success

- ingress принимает валидное событие;
- событие нормализуется;
- событие публикуется или принимается через Pub/Sub contour;
- backend вызывает основной агент;
- агент возвращает strict structured output;
- backend валидирует output;
- backend записывает артефакты в Firestore;
- backend отправляет reply через messaging adapter;
- memory cycle может быть запущен отдельным runtime path;
- результаты memory cycle пишутся раздельно по daily/rolling.

---

## 8. Интеграции skeleton

### 8.1. Telegram

Telegram должен входить в skeleton как default channel.

Причина:

- это быстрый day-0 канал;
- он позволяет быстро показать рабочий runtime клиенту;
- он уже соответствует текущей транспортной модели проекта.

Требования:

- webhook endpoint;
- secret validation;
- update normalization;
- отправка ответа через отдельный adapter/client;
- строгая изоляция транспортного слоя от доменной логики.

### 8.2. Pub/Sub

Pub/Sub является обязательной частью skeleton.

Требования:

- отдельный topic для runtime событий;
- Pub/Sub push ingress с OIDC validation;
- retry/idempotency-safe processing;
- отсутствие бизнес-логики в transport handlers.

### 8.3. Firestore

Firestore является обязательной day-0 БД skeleton.

Причина:

- быстрый старт;
- минимальный operational overhead;
- достаточно для bootstrap-контура;
- подходит для хранения runtime events, messages, summaries и operational metadata.

Требования:

- strict repository boundaries;
- no silent failures;
- logging ошибок;
- коллекции только нейтрального назначения;
- persistence layer отделен от use cases.

### 8.4. HubSpot

HubSpot допускается и рекомендуется оставить в skeleton как `default optional CRM adapter`.

Но он не должен быть обязательной осью всей архитектуры.

Требования:

- skeleton должен работать без HubSpot;
- если `crm_provider=hubspot`, включается минимальный HubSpot adapter;
- если HubSpot отключен, runtime не ломается;
- если позже добавляется Bitrix или другой CRM, новый adapter подключается без переписывания domain слоя.

Минимальный day-0 HubSpot contour:

- минимальный adapter;
- минимальный client;
- sync включается только по policy/config;
- отсутствие hard dependency на HubSpot в domain models.

### 8.5. Другие каналы и CRM

Не обязательны в skeleton day-0.

Добавляются позже как client-specific expansion:

- WhatsApp;
- Web chat;
- Bitrix;
- amoCRM;
- Google Calendar и другие адаптеры.

---

## 9. Firestore skeleton data model

Firestore schema skeleton должна быть минимальной, нейтральной и расширяемой.

### 9.1. Обязательные минимальные сущности

Skeleton должен поддерживать как минимум:

- `conversations`
- `messages`
- `runtime_events`
- `daily_memory_artifacts`
- `rolling_memory_artifacts`
- `processing_ledger`
- `channel_identity_bindings`

Допускаются другие технические коллекции, если они нейтральны и нужны для runtime.

### 9.2. Требования к данным

- коллекции не должны быть названы под конкретного клиента;
- документные поля не должны содержать client-specific semantics в baseline;
- записи должны быть достаточны для дебага, повторной обработки и memory цикла;
- daily и rolling memory хранятся раздельно;
- нельзя хранить общий aggregated memory object как обязательный runtime result.

### 9.3. Минимум, который должен писаться в день `0`

- факт получения входящего события;
- нормализованное входящее сообщение;
- состояние conversation/session;
- ответ агента;
- базовый system payload;
- daily artifacts;
- rolling artifacts;
- processing status/idempotency metadata.

---

## 10. Contracts и strict typing

### 10.1. Общие требования

- все Pydantic contracts должны быть strict;
- `extra="forbid"` обязателен там, где применимо;
- использование `Any` запрещено;
- все DTO, domain models и adapter payloads должны иметь type hints;
- все публичные функции и классы должны иметь docstrings.

### 10.2. Контракты основного агента

Основной агент должен возвращать строго структурированный ответ, содержащий:

- `reply_text`
- `system_payload`

`system_payload` может содержать только backend-intent поля, которые нужны для orchestration.

Запрещено:

- прямое выполнение side effects агентом;
- скрытая команда на самовольный вызов других агентов;
- свободная невалидируемая JSON-структура.

### 10.3. Daily contract

Daily output может содержать только:

- `daily_summary`
- `active_window_update`
- `conversation_state_update`

Запрещено:

- `rolling_update`
- wrapper под общий memory result;
- `meta_trace`
- `is_root_final`
- любые extra fields.

### 10.4. Rolling contract

Rolling output может содержать только:

- `rolling_update`

Запрещено:

- `daily_summary`
- `active_window_update`
- `conversation_state_update`
- wrapper под общий memory result;
- `meta_trace`
- `is_root_final`
- любые extra fields.

---

## 11. Конфигурация и env

Skeleton baseline должен быть полностью параметризуемым через config/env/secrets.

### 11.1. Что обязательно вынести в env

- имя проекта;
- окружение;
- GCP project id;
- Pub/Sub topic/subscription identifiers;
- Telegram token/webhook secret;
- Vertex project/location/resources;
- Firestore-related identifiers, если используются нестандартные names;
- CRM provider;
- CRM tokens;
- feature flags;
- status/auth settings.

### 11.2. Запрещено

- hardcode project ids;
- hardcode client names;
- hardcode webhook urls;
- hardcode secrets;
- hardcode HubSpot identifiers конкретного клиента;
- hardcode collection prefixes конкретного клиента.

### 11.3. Обязательные env группы

- runtime core;
- transport/channel config;
- LLM config;
- agent resource config;
- Firestore config;
- CRM config;
- feature flags;
- observability/status config.

---

## 12. Deploy baseline

Skeleton должен поддерживать deploy в отдельный клиентский contour без ручной переделки кода.

### 12.1. Обязательные deploy артефакты

- backend deploy config;
- agent deploy configs;
- `.env.example`;
- README по bootstrap;
- health/status endpoints;
- минимальная инструкция запуска;
- smoke test сценарий.

### 12.2. Что должно быть возможно после копии

- быстро создать новый GitHub repo клиента;
- быстро создать новый GCP project клиента;
- создать secrets;
- задеплоить backend;
- привязать Telegram webhook;
- задать Vertex runtime references;
- включить Firestore;
- включить Pub/Sub;
- выполнить smoke test;
- показать клиенту рабочий skeleton contour.

---

## 13. Что является core, optional, client-specific

### 13.1. Core

Обязательная часть skeleton:

- FastAPI backend;
- Telegram ingress;
- Pub/Sub pipeline;
- Firestore persistence;
- `primary_agent` или нейтрализованный основной агент;
- `daily_memory_agent`;
- `rolling_memory_agent`;
- strict contracts;
- runtime logging;
- health/status;
- idempotency/processing ledger;
- smoke tests.

### 13.2. Optional-by-default

Может входить в skeleton, но не должен быть hard dependency:

- HubSpot;
- Google Maps timezone resolver;
- rate limiting extensions;
- дополнительные internal task handlers;
- дополнительные runtime policies.

### 13.3. Client-specific

Не входит в skeleton baseline:

- бизнес-воронки клиента;
- поля CRM клиента;
- расширенные Firestore поля клиента;
- client prompts;
- client-specific reply behavior;
- дополнительные каналы;
- дополнительные агенты;
- client-specific analytics;
- client-specific dashboards;
- client-specific status logic.

---

## 14. Что нужно сделать в рамках реализации ТЗ

Ниже зафиксирован полный объем работ по созданию skeleton baseline.

### 14.1. Очистка baseline от старой клиентской привязки

Нужно:

- удалить или переименовать client-specific naming;
- убрать client-specific prompts;
- убрать client-specific env references;
- убрать client-specific README fragments;
- убрать client-specific Firestore semantics из baseline;
- убрать обязательность sales-only логики, если она встроена в core.

### 14.2. Нейтрализация основного агента

Нужно:

- привести основной агент к нейтральной роли;
- при необходимости переименовать `sales_agent` в `primary_agent` или эквивалент;
- сохранить отдельные contracts, prompts и deploy config;
- оставить базовую dialog/reply capability без клиентской специализации.

### 14.3. Финализация memory split

Нужно:

- сохранить полную независимость `daily_memory_agent` и `rolling_memory_agent`;
- сохранить backend orchestration Daily -> Rolling;
- не допустить возврата общей memory-модели;
- сохранить раздельные contracts, runtime paths и persistence paths.

### 14.4. Минимальный Firestore baseline

Нужно:

- оставить только нейтральные day-0 коллекции и записи;
- проверить naming и document semantics;
- исключить старую клиентскую предметную модель из baseline;
- обеспечить достаточность данных для debug и runtime processing.

### 14.5. CRM contour

Нужно:

- оставить HubSpot как optional adapter;
- проверить, что skeleton может работать без HubSpot;
- сохранить расширяемость под Bitrix и другие CRM;
- исключить HubSpot-only assumptions из domain.

### 14.6. Bootstrap-ready configuration

Нужно:

- привести `.env.example` к skeleton-модели;
- зафиксировать обязательные env variables;
- убрать старые конкретные ids и names;
- сделать конфиг готовым к быстрой подстановке клиентских значений.

### 14.7. Docs

Нужно создать или обновить:

- skeleton README;
- bootstrap checklist;
- env setup guide;
- deploy guide;
- day-0 smoke test guide;
- описание core/optional/client-specific boundaries.

### 14.8. Tests

Нужно:

- оставить архитектурные guardrail tests;
- оставить contract tests;
- оставить runtime smoke tests;
- убрать тесты, удерживающие baseline в конкретном клиентском домене;
- проверить, что skeleton test suite подтверждает именно baseline, а не старый клиентский проект.

---

## 15. Definition of Done

Skeleton baseline считается готовым только если одновременно выполнено все ниже.

### 15.1. Архитектура

- проект нейтрален по отношению к прошлому клиенту;
- все слои изолированы;
- backend orchestrates all side effects;
- agent layer compute-only;
- memory split сохранен;
- нет скрытой общей memory-model.

### 15.2. Runtime

- Telegram ingress работает;
- Pub/Sub path работает;
- backend обрабатывает входящее сообщение;
- основной агент отвечает;
- запись в Firestore проходит;
- reply отправляется обратно;
- daily/rolling memory path работает раздельно;
- HubSpot optional path не ломает runtime.

### 15.3. Configuration

- нет hardcoded client values;
- `.env.example` пригоден для новой клиентской копии;
- env/secrets разделены корректно;
- новый клиент может быть развернут без чистки baseline.

### 15.4. Tests и проверки

- проходят unit tests;
- проходят architecture guardrails;
- проходит type checking;
- проходит линтер;
- проходит compile/validation шаг;
- выполнен `codex /review` для самопроверки изменений.

### 15.5. Product outcome

После копии skeleton должно быть возможно:

1. переименовать проект под клиента;
2. настроить GitHub клиента;
3. настроить GCP клиента;
4. задать env/secrets;
5. задеплоить skeleton;
6. получить рабочий end-to-end contour в тот же день;
7. дальше только добавлять client-specific логику.

---

## 16. Что запрещено в конечном состоянии

Запрещено считать skeleton готовым, если:

- после копии нужно удалять старую бизнес-логику;
- baseline все еще содержит прошлый клиентский branding;
- основной агент по сути жестко является sales-only агентом;
- HubSpot невозможно отключить без поломки runtime;
- domain слой зашит под один CRM;
- Firestore schema несет прошлую клиентскую семантику;
- daily и rolling снова склеиваются в общий payload;
- есть hardcoded client ids, tokens, urls или resource names;
- новый клиент требует сначала “чистки проекта”, а не только добавления новых модулей.

---

## 17. Итоговая формула skeleton baseline

Правильный skeleton baseline:

- чистый;
- runnable;
- deployable;
- нейтральный;
- production-ready;
- клиентски независимый;
- расширяемый только вперед.

Финальная цель:

`copy -> rename -> configure -> deploy -> smoke test -> add client logic`

А не:

`copy -> clean old project -> remove legacy -> rename business semantics -> rewire runtime -> only then start client work`

