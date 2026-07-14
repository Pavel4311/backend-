# approval-service

Сервис согласования контента перед публикацией: backend на FastAPI + SQLite, фронтенд на React (Vite), всё запускается локально или в Docker.

## Структура репозитория

```
.
├── backend/                 # FastAPI-приложение
│   ├── app/
│   │   ├── api/             # HTTP-роутеры
│   │   ├── core/            # auth, sanitization, db, config, migrator
│   │   ├── migrations/      # SQL-миграции (применяются на старте)
│   │   ├── models/          # SQLAlchemy-модели
│   │   ├── schemas/         # Pydantic-схемы запроса/ответа
│   │   ├── services/        # бизнес-логика, outbox-события
│   │   └── main.py          # FastAPI-app
│   ├── tests/               # pytest
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/                # React + Vite
│   ├── src/
│   ├── package.json
│   ├── vite.config.js
│   └── Dockerfile
├── docker-compose.yml       # backend + frontend
├── DESIGN.md
└── README.md
```

## Требования

* Python 3.11+ (для запуска вне Docker; тесты проверялись на 3.9+)
* Node.js 18+
* Docker + docker-compose (опционально)

## Запуск локально (без Docker)

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

При первом запуске `app/main.py` применяет все SQL-миграции из `app/migrations/*.sql`. БД создаётся в `backend/approval.db` (SQLite). Можно переопределить `DATABASE_URL=sqlite:///путь/к/файлу.db`.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite поднимется на `http://localhost:5173` и будет проксировать `/api`, `/health`, `/ready` на backend. Если backend запущен на другом хосте/порту, задайте переменную окружения `VITE_BACKEND_URL=http://localhost:8000` (или иной URL).

### Быстрая проверка

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

## Запуск через Docker Compose

```bash
docker compose up --build
```

* Backend: http://localhost:8000
* Frontend: http://localhost:5173

## Запуск тестов

```bash
cd backend
pip install -r requirements.txt
pytest -q
```

Тесты используют временный SQLite-файл, после прогона он удаляется.

## Auth (заглушка)

HTTP-запросы должны передавать три заголовка:

| Заголовок         | Описание                                                          |
|-------------------|-------------------------------------------------------------------|
| `X-Auth-Workspace`| Идентификатор workspace (например, `ws_alpha`). Должен совпадать с path. |
| `X-Auth-User`     | Идентификатор пользователя (например, `usr_creator`).             |
| `X-Auth-Actions`  | Список разрешённых действий через запятую.                         |

Допустимые действия:

* `approval:read`   — чтение заявок;
* `approval:create` — создание заявки;
* `approval:decide` — approve / reject;
* `approval:cancel` — cancel.

Пример:

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_alpha/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-Auth-Workspace: ws_alpha" \
  -H "X-Auth-User: usr_creator" \
  -H "X-Auth-Actions: approval:create,approval:read" \
  -H "Idempotency-Key: $(uuidgen)" \
  -d '{
    "sourceType": "publication",
    "sourceId": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewerUserIds": ["usr_reviewer"]
  }'
```

> Заголовок `Idempotency-Key` обязателен для создания. Повтор того же ключа вернёт ту же заявку (а не дубль).

## REST API

| Метод | Путь                                                          | Действие            | Описание                       |
|-------|---------------------------------------------------------------|---------------------|--------------------------------|
| GET   | `/health`                                                     | —                   | Liveness                       |
| GET   | `/ready`                                                      | —                   | Проверяет доступность БД       |
| POST  | `/api/v1/workspaces/{ws}/approval-requests`                   | `approval:create`   | Создать заявку                 |
| GET   | `/api/v1/workspaces/{ws}/approval-requests?status=&page=&limit=` | `approval:read`     | Список заявок workspace'а      |
| GET   | `/api/v1/workspaces/{ws}/approval-requests/{id}`              | `approval:read`     | Одна заявка                    |
| POST  | `/api/v1/workspaces/{ws}/approval-requests/{id}/approve`      | `approval:decide`   | Approve                        |
| POST  | `/api/v1/workspaces/{ws}/approval-requests/{id}/reject`       | `approval:decide`   | Reject                         |
| POST  | `/api/v1/workspaces/{ws}/approval-requests/{id}/cancel`       | `approval:cancel`   | Cancel (только creator)        |

Создание заявки:

```jsonc
{
  "sourceType": "publication",       // publication | scenario | edit | external
  "sourceId": "pub_123",
  "title": "Instagram reel draft",
  "description": "Needs final approval",
  "reviewerUserIds": ["usr_reviewer"]
}
```

Решения:

```jsonc
{ "comment": "Approved" }    // approve
{ "reason": "Brand tone is wrong" }   // reject
{ "reason": "Draft was removed" }     // cancel
```

## Frontend

После входа (`/`) можно:

* видеть список заявок в workspace с фильтром по статусу;
* открыть заявку и увидеть детали + список ревьюеров;
* создать новую (нужно действие `approval:create`);
* approve / reject (любой ревьюер, нужен `approval:decide`);
* cancel (только создатель, нужен `approval:cancel`).

«Вход» — стабовая форма: workspace, user, набор действий. Сохраняется в localStorage.

## Что внутри (ключевые решения)

* **Изоляция workspace**: каждый запрос содержит `workspace_id` в URL; middleware сверяет его с `X-Auth-Workspace`. Данные других workspace не возвращаются (404 / 403, не 200).
* **Идемпотентность**: обязательный `Idempotency-Key` для `POST` создания заявки. Ключ хранится в таблице `idempotency_keys` с уникальностью `(workspace_id, user_id, key)`. На повторе возвращается тот же `request_id` и тело исходного ответа. В случае гонки между запросами ловится `IntegrityError` и выполняется второй `SELECT` по ключу.
* **Финализация**: `approved` / `rejected` / `cancelled` — терминальные. После перехода все три перехода возвращают 409.
* **Audit**: каждое изменение (`created`, `approved`, `rejected`, `cancelled`) пишет запись в `audit_log` с actor и action.
* **События для интеграций**: изменения пишутся в таблицу `outbox_events` (`approval.request.created`, `approval.request.approved`, и т.п.). Дальше dispatcher сможет публиковать их во внешний брокер (Kafka, RabbitMQ, SNS). В текущей сборке outbox остаётся в БД.
* **Sensitive data**: schema не принимает email/token/секреты, sanitize-фильтр дополнительно маскирует их в логах и payload'ах событий.

## Тесты

Покрывают:

* `health` / `ready`
* 401 без auth / 403 при несовпадении workspace
* обязательность `Idempotency-Key`
* идемпотентность create
* полный сценарий approve
* запрет non-reviewer на reject
* cancel только creator + идемпотентность финализации (409)
* изоляцию workspace (запрос по другому ws → 403)
* наличие записей в `audit_log`
* запись события в `outbox_events`

## Лицензия / тестовое задание

Этот репозиторий создан как тестовое задание. Внешние сервисы, реальные ключи и провайдеры не подключаются.
