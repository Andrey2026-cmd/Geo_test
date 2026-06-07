# GeoProperty Scout QLD — передача проекта Клиенту

## 1. Назначение проекта

GeoProperty Scout QLD — это система для поиска потенциально проблемных объектов недвижимости в Queensland по aerial и satellite imagery.

Клиенту передается рабочий инструмент, который:

- принимает запрос через Telegram;
- находит нужный район или участок;
- анализирует изображения;
- выделяет подозрительные объекты;
- сохраняет результаты в Google Sheets;
- сохраняет изображения и артефакты в Google Drive.

Главная цель проекта — не просматривать большие территории вручную, а быстро получать shortlist участков, которые стоит проверить человеку.

## 2. Какую задачу решает система

Без этой системы оператору пришлось бы:

- вручную искать нужный район;
- вручную просматривать большое количество изображений;
- сопоставлять изображение с участками;
- отдельно хранить промежуточные картинки;
- вручную собирать список подозрительных объектов.

GeoProperty Scout QLD превращает это в единый управляемый pipeline.

## 3. Как работает система на практике

Базовый рабочий сценарий:

1. Клиент открывает Telegram bot;
2. Клиент задает район или конкретный запрос;
3. система определяет официальный spatial context;
4. система строит chunk map;
5. Клиент выбирает нужный chunk или parcel review mode;
6. система запускает анализ;
7. система сохраняет результаты;
8. Клиент получает итог через Telegram, Google Sheets и Google Drive.

Итогом является не абстрактная картинка, а конкретный parcel, который можно проверить дальше вручную.

## 4. Как устроен текущий production contour

Проект работает не как один backend с вшитыми агентами, а как отдельный backend и отдельные AI services.

Текущая схема:

```text
Telegram
-> backend service
-> separate AI agent services
-> backend scoring and export
-> Google Sheets / Google Drive / Telegram
```

В GCP-контуре Клиента используются 4 отдельных Cloud Run services:

- `geoproperty-scout-qld`
- `geo-intake-agent`
- `geo-spatial-planning-agent`
- `geo-vision-analysis-agent`

Это означает:

- backend управляет системой;
- AI services вызываются отдельно;
- архитектура готова к дальнейшему масштабированию;
- новые bounded agents можно добавлять без переписывания backend в монолит.

## 5. Почему это важно для Клиента

Такой подход дает:

- лучшую масштабируемость;
- более чистую архитектуру;
- более безопасное разделение ответственности;
- более простую передачу проекта следующему подрядчику или внутренней технической команде Клиента;
- понятный deployment contour на стороне Клиента.

Backend не смешивает orchestration и AI execution в одном процессе.

## 6. Что делает backend

Backend отвечает за:

- прием Telegram webhook;
- orchestration;
- task state;
- parcel processing flow;
- scoring;
- annotation;
- export в Google Sheets;
- upload в Google Drive;
- notifications в Telegram.

Backend является единственным источником истины по state и side effects.

## 7. Что делают AI services

### `geo-intake-agent`

Понимает текст пользователя и возвращает structured interpretation.

### `geo-spatial-planning-agent`

Помогает со spatial grouping и fragment planning.

### `geo-vision-analysis-agent`

Анализирует imagery и возвращает structured parcel findings.

Важно:

- AI services не пишут в Google Sheets;
- AI services не пишут в Google Drive;
- AI services не отправляют Telegram messages;
- AI services не управляют task state.

Все это делает backend.

## 8. Где Клиент получает результаты

### Telegram

Используется как рабочий интерфейс запуска и получения статусов.

### Google Sheets

Используется как рабочая таблица результатов и бизнес-настроек Клиента.

### Google Drive

Используется как хранилище chunk maps, imagery и annotated artifacts.

## 9. Что передается Клиенту

Клиенту передается не только исходный код, но и весь рабочий operational contour:

- репозиторий проекта;
- backend;
- отдельные AI agent services;
- Cloud Run deployment contour;
- Telegram integration;
- Google Sheets integration;
- Google Drive integration;
- комплект проектной и эксплуатационной документации;
- deployment commands;
- operational knowledge для следующего подрядчика или внутренней технической команды Клиента.

## 10. На чьей инфраструктуре работает проект

Проект уже работает в GCP-инфраструктуре Клиента.

Текущий контур:

- GCP project: `geo-project-498406`
- Region: `europe-west1`
- Backend URL: `https://geoproperty-scout-qld-143133580351.europe-west1.run.app`

Отдельные AI services:

- `https://geo-intake-agent-143133580351.europe-west1.run.app`
- `https://geo-spatial-planning-agent-143133580351.europe-west1.run.app`
- `https://geo-vision-analysis-agent-143133580351.europe-west1.run.app`

Это означает, что production-контур проекта уже размещен на инфраструктуре Клиента и не зависит от личной инфраструктуры разработчика.

## 11. Что контролирует Клиент

После передачи проекта Клиент контролирует:

- свой GCP project;
- свои Cloud Run services;
- свои Google Sheets;
- свои Google Drive folders;
- свои secrets;
- свой Telegram bot;
- дальнейший lifecycle проекта.

Это и есть практический смысл передачи проекта: инфраструктура и рабочий contour принадлежат Клиенту.

## 12. Как Клиент использует систему

Базовый сценарий:

1. открыть Telegram bot;
2. задать район;
3. дождаться chunk map;
4. выбрать chunk или parcel mode;
5. запустить проверку;
6. дождаться статуса;
7. открыть результаты в Google Sheets;
8. при необходимости открыть артефакты в Google Drive.

Для ежедневного использования системы Клиенту не требуется доступ к коду.

## 13. Что важно понимать следующему подрядчику или внутренней технической команде Клиента

Следующий подрядчик или внутренняя техническая команда Клиента должны сразу понимать:

1. это backend-first система;
2. Telegram — только control channel;
3. Firestore — source of truth для state;
4. Google Sheets — это export/config surface;
5. Google Drive — storage surface;
6. AI agents живут отдельно от backend;
7. backend только вызывает agents, но не исполняет их внутри себя;
8. проект уже подготовлен к масштабированию через новые отдельные bounded services.

## 14. Что уже подготовлено к передаче

На текущем этапе уже подготовлено:

- рабочий backend;
- отдельные AI agent services;
- Cloud Run runtime contour;
- Google Sheets export;
- Google Drive storage;
- Telegram control flow;
- deployment documentation;
- технический пакет документации для эксплуатации и сопровождения.

Это уже не концепт и не прототип, а рабочий contour, который передается Клиенту.

## 15. Подтвержденный operational результат

К моменту передачи проекта уже подтверждено:

1. выполнен живой end-to-end run через Telegram;
2. результаты корректно записываются в Google Sheets;
3. артефакты корректно сохраняются в Google Drive;
4. operational runbook подготовлен и входит в комплект документации, передаваемый Клиенту.

## 16. Итог

GeoProperty Scout QLD — это Geo-AI screening project, который передается Клиенту как готовый operational contour, развернутый и работающий на Google Cloud инфраструктуре Клиента:

- один backend orchestrator;
- три отдельных AI agent services;
- результаты в Google Sheets;
- артефакты в Google Drive;
- управление через Telegram;
- комплект рабочей документации для эксплуатации и сопровождения.
