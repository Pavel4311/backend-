# DESIGN.md

## 1. Модель данных

SQLite (для локального запуска; схема переносима на PostgreSQL — все типы стандартные).

| Таблица                          | Назначение                                                                                                          |
|----------------------------------|----------------------------------------------------------------------------------------------------------------------|
| `approval_requests`              | Заявка: `id (uuid)`, `workspace_id`, `source_type`, `source_id`, `title`, `description`, `created_by_user_id`, `status` (pending/approved/rejected/cancelled), `decided_by_user_id`, `decision_comment`, `reject_reason`, `cancel_reason`, `version`, `created_at`, `updated_at`. |
| `approval_request_reviewers`     | Связь многие-ко-многим (заявка ↔ ревьюер): `request_id`, `reviewer_user_id`. Уникальность `(request_id, reviewer_user_id)`. |
| `audit_log`                      | Audit-trail: `request_id`, `workspace_id`, `actor_user_id`, `action`, `payload (json)`, `created_at`. |
| `idempotency_keys`               | Для дедупликации create: `(workspace_id, user_id, key) → request_id + status + body`. Уникальный композитный ключ. |
| `outbox_events`                  | Событие для последующей интеграции: `event_type`, `aggregate_id (request_id)`, `workspace_id`, `actor_user_id`, `payload (json)`, `dispatched_at (null пока не отправлено)`. |
| `schema_migrations`              | Версии применённых миграций.                                                                                          |

`version` — оптимистичная блокировка для отслеживания факта изменения, в одном transactional-флоу (create → approve и т.п.) инкрементируется с каждым бизнес-событием.

`source_type` ограничен CHECK-constraint'ом на уровне SQL: `('publication','scenario','edit','external')`. Это и есть внешние «сущности», ссылки только по id — отдельной таблицы для них нет.

### Переходы состояний

```
                        ┌────────────────────┐
                        │      pending       │
                        └──────────┬─────────┘
              reviewer approves ───┼─── creator cancels
                                  │
              reviewer rejects ───┘
```

* `pending → approved` — любой ревьюер одобрил (`approve`) и ни один до этого не отклонил.
* `pending → rejected` — любой ревьюер отклонил (`reject`).
* `pending → cancelled` — только создатель (`cancel`).

`approved`, `rejected`, `cancelled` — терминальные; все действия над ними возвращают 409.

## 2. Границы сервиса

Сервис отвечает только за approval-домен:

* Внешние сущности (`publication`, `scenario`, `edit`, `external`) — это просто внешние id, без хранения тел. В схеме нет foreign key на эти сущности.
* Workspace — единственная логическая граница видимости. Все эндпоинты скоупированы по `workspace_id` в URL.
* Реальная авторизация не входит в scope; auth реализован как stub на заголовках (`X-Auth-*`).
* Email-ы, storage keys, signed URLs и прочее не принимаются как поля API; их попадание в payload'ы маскируется sanitize-фильтром.

## 3. Обработка повторов

Идемпотентность обязательна только для `POST /approval-requests`. Клиент передаёт `Idempotency-Key: <uuid>`.

Алгоритм:

1. На входе проверяем `(workspace_id, user_id, key)` в `idempotency_keys`. Если запись есть — отдаём сохранённые status/body.
2. Если нет — пишем заявку + audit + outbox. Перед коммитом вставляем запись в `idempotency_keys` с тем же `request_id`.
3. На возможной гонке (две одинаковые ключи пришли параллельно) одна из транзакций получит `IntegrityError` по уникальному constraint'у. Тогда делаем повторный SELECT по ключу и возвращаем результат победившей транзакции.

Следствие: повтор того же клиентского запроса не плодит дубли — клиент видит один и тот же `id` заявки.

Действия approve/reject/cancel намеренно не защищены идемпотентностью через ключ — они идемпотентны «по смыслу» (повторное approve уже approved → 409). Это согласуется с требованием «после финального решения заявка не должна переходить в другое финальное состояние».

## 4. События / интеграция

Реализован outbox-паттерн:

* В одной транзакции с изменением бизнес-данных пишется строка в `outbox_events`.
* События: `approval.request.created`, `approval.request.approved`, `approval.request.rejected`, `approval.request.cancelled`.
* Payload компактный: `id`, `workspaceId`, `sourceType`, `sourceId`, `status`, `actorUserId`, плюс минимальный контекст решения (comment/reason).
* Dispatcher (вне скоупа MVP) сможет забирать строки с `dispatched_at IS NULL` и публиковать их в Kafka/RabbitMQ/SNS; после успешной публикации — `UPDATE … SET dispatched_at = now()`.

Sanitize-фильтр (`app/core/sanitize.py`) автоматически маскирует в payload'ах:

* email-адреса (`@host.tld`);
* любые `http(s)://...` URLs;
* пары `Bearer/Token/Secret = …`;

и вырезает поля с именами `password`, `token`, `secret`, `storage_key`, `signed_url`, `provider_*`, `credential`, `email` и т.п. Это соответствует требованию «секреты, токены, email, storage keys, signed URLs, provider URLs или сырые provider payloads не должны попадать в публичные ответы, логи и события».

## 5. Auth-stub

Заголовки:

* `X-Auth-Workspace: <workspace_id>`
* `X-Auth-User: <user_id>`
* `X-Auth-Actions: approval:read,approval:create,approval:decide,approval:cancel`

Dependency `get_auth_context` строит объект `AuthContext{workspace_id, user_id, actions}`. Дополнительно: path-параметр `workspace_id` сверяется с `X-Auth-Workspace` (это и есть первая линия защиты от cross-tenant запросов). Для каждого эндпоинта задано `require_action(…)`. Формат выбран минимальный, легко заменяется на JWT при подключении реального auth.

## 6. Известные компромиссы

* **SQLite вместо PostgreSQL** — компромисс ради простоты локального запуска. Миграции написаны в стандартном SQL (`CREATE TABLE IF NOT EXISTS`), переезд на Postgres потребует замены `AUTOINCREMENT` на `SERIAL/IDENTITY` и авто-обновления `CURRENT_TIMESTAMP`.
* **Audit-log хранится в той же БД** — для production-готовности стоит вынести в append-only хранилище (или Kafka) с WORM-семантикой.
* **Outbox dispatcher не реализован** — это «горячее» место для следующего шага. Поля и индексы под dispatcher подготовлены.
* **Идемпотентность только для create** — остальные действия защищены «по смыслу» (финальное состояние → 409). Если в будущем потребуется ключ-идемпотентность для cancel/approve — расширяется точечно.
* **Optimistic locking через `version`** — `version` инкрементируется, но в одном transactional пути мы полагаемся на блокировки SQLite/БД; для нагруженных систем имеет смысл добавить явный `WHERE version = ?`.
* **Decide rules** — выбрано «любой один reviewer может approve/reject». Это упрощённая интерпретация ТЗ; альтернатива «кворум всех ревьюеров» потребует лишь расширения логики и таблицы `approval_decisions` per-reviewer.
* **CORS** — список origins открыт (`http://localhost:5173`, `http://localhost:3000`, `http://localhost`) для удобства dev. В проде должен быть сжат до своих origins.
* **Sanitize не серебряная пуля** — фильтрует известные паттерны; правильная защита — не принимать такие поля вообще (что и делается через схему).
* **Тесты с временным SQLite-файлом** — для CI рекомендую явно поднимать Postgres и прогонять в нём.
