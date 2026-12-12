# TaskFlow

![CI](https://github.com/davidblane667/Taskflow/actions/workflows/workflow.yml/badge.svg)

REST API менеджера задач на FastAPI: регистрация и вход по JWT с ротацией refresh-токенов, PostgreSQL, rate limiting
входа на Redis и демо-интерфейс на Nuxt. Это учебный проект для портфолио: коммерческого опыта на Python у меня нет,
и здесь я разбирался, как сделать небольшой бэкенд аккуратно — с миграциями, гонками, тестами и CI.

Бэкенд (`backend/`) написан мной. Демо-интерфейс (`frontend/`) сгенерирован с помощью Claude Code по моему ТЗ — он
нужен как витрина API, а не как самостоятельная часть проекта.

## Скриншоты

Список задач демо-пользователя:

![Список задач](docs/screenshots/tasks.png)

Rate limit на входе: после серии неверных паролей сервер отвечает `429`, интерфейс считает время по `Retry-After`:

![Ошибка 429 на входе](docs/screenshots/rate-limit.png)

Swagger со всеми эндпоинтами:

![Swagger](docs/screenshots/swagger.png)

Ещё: [экран входа](docs/screenshots/login.png), [статистика](docs/screenshots/stats.png).

## Стек

**Бэкенд:** Python 3.14, FastAPI 0.162, Pydantic 2.14 + pydantic-settings 2.16, SQLAlchemy 2.1 (async) + asyncpg,
Alembic 1.20, PostgreSQL 18, Redis 8 (клиент redis-py 8.2), PyJWT 2.15, pwdlib 0.4 (Argon2), uvicorn.

**Качество:** pytest 9.2, mypy 2.4 в режиме `strict` с плагином `pydantic.mypy`, ruff 0.17, uv.

**Фронтенд:** Nuxt 4.7, Vue 3.5, TypeScript 6 (`strict`), SPA (`ssr: false`), статика за Caddy 2.

**Инфраструктура:** Docker Compose, GitHub Actions.

## Возможности

- Регистрация и вход по имени и паролю (OAuth2 password flow, форма `application/x-www-form-urlencoded`).
- Задачи: создание, просмотр, изменение (`PATCH`), удаление; фильтр по минимальному приоритету (`min_priority`),
  ограничение выдачи `limit` от 1 до 100 (по умолчанию 10). Приоритет — от 1 до 5, название — уникально у пользователя
  без учёта регистра.
- Статистика: для каждого пользователя сервиса — сколько у него задач всего и сколько открытых.
- Сессия переживает перезагрузку страницы: access-токен живёт только в памяти, а при загрузке фронт получает новый
  через refresh-cookie.
- Выход отзывает refresh-токен и удаляет cookie.

## Инженерные решения

Для каждого пункта: проблема → решение → где в коде → чем покрыто тестами. Пути в коде — от `backend/`.

### Хранение паролей и защита от перебора логинов по времени ответа

- **Проблема.** Если для несуществующего пользователя сразу отвечать `401`, а для существующего сначала считать хеш,
  по времени ответа можно понять, какие логины зарегистрированы.
- **Решение.** Пароли хешируются Argon2 (`PasswordHash.recommended()` из pwdlib). Если пользователь не найден, пароль
  всё равно проверяется против заранее посчитанного фиктивного хеша `DUMMY_HASH`, и ответ одинаковый:
  `Incorrect username or password`.
- **Где.** `src/taskflow/security.py`, `MainService.authenticate` в `src/taskflow/service.py`.
- **Тесты.** `tests/unit/test_security.py` (хеш не равен паролю, соль, проверка),
  `tests/unit/test_service.py::test_authenticate_with_incorrect_args`,
  `tests/api/test_auth.py::test_auth_with_incorrect_form` — одинаковый ответ для неверного логина и неверного пароля.
  Само время ответа тестами не измеряется.

### Access- и refresh-токены

- **Проблема.** Долгоживущий токен в JS-доступном хранилище легко украсть через XSS, а без отзыва украденный токен
  работает до истечения срока.
- **Решение.** Access-токен — JWT HS256 на 15 минут (`APP_ACCESS_TOKEN_EXPIRE_MINUTES`), при декодировании
  обязательны `sub` и `exp`. Refresh-токен — случайная строка (`secrets.token_urlsafe(32)`), в БД хранится только её
  SHA-256 и срок действия (30 дней). Он отдаётся в cookie `HttpOnly; Secure; SameSite=Strict; Path=/api/auth`, то есть
  уходит только на эндпоинты авторизации. При каждом `/api/auth/refresh` старый токен отзывается и выдаётся новый.
  Предъявление уже отозванного токена считается кражей: отзываются все refresh-токены пользователя.
- **Где.** `src/taskflow/security.py`, `src/taskflow/api/auth.py`, `MainService.update_refresh_token` в
  `src/taskflow/service.py`, модель `RefreshToken` в `src/taskflow/models.py`.
- **Тесты.** `tests/api/test_auth.py`: атрибуты cookie (`test_auth`), ротация, отзыв старого токена, отзыв всех
  токенов при повторном использовании, истёкший и мусорный токен, logout; `tests/unit/test_service.py`
  (ротация, отзыв всех); `tests/unit/test_security.py` (чужой секрет, истёкший JWT, JWT без `exp`).

### Гонка при ротации refresh-токена

- **Проблема.** Два параллельных запроса с одним и тем же refresh-токеном оба читали его как неотозванный и оба
  получали новую пару — обнаружение повторного использования обходилось.
- **Решение.** Токен читается с блокировкой строки `SELECT ... FOR UPDATE`: второй запрос ждёт коммита первого, видит
  `revoked = true` и запускает отзыв всех токенов.
- **Где.** `SqlAlchemyRepository.get_token(..., is_for_update=True)` в `src/taskflow/repository.py`.
- **Тесты.** `tests/api/test_auth.py::test_refresh_token_with_race` — две конкурентные сессии на реальном
  PostgreSQL: ровно одна успешна, вторая получает `AuthError`, а выданный первой токен после этого тоже недействителен.

### Уникальность названия задачи без учёта регистра

- **Проблема.** Проверка «такого названия ещё нет» и вставка — две операции; между ними параллельный запрос может
  вставить такую же задачу (check-then-insert).
- **Решение.** Функциональный уникальный индекс PostgreSQL `ix_unique_tasks_user_id_title` по
  `(user_id, lower(title))` — гарантию даёт база. Репозиторий ловит `IntegrityError`, проверяет имя нарушенного
  ограничения и превращает его в доменную `TitleTakenError`, сервис — в `ConflictError`, клиент получает `409`.
  Остальные `IntegrityError` пробрасываются как есть.
- **Где.** Индекс — `src/taskflow/models.py` и миграция `alembic/versions/8f8234ea8a88_add_task_title_index.py`;
  перевод ошибки — `SqlAlchemyRepository._try_flush_to_check_unique_violation` в `src/taskflow/repository.py`.
- **Тесты.** `tests/api/test_tasks.py::test_create_task_with_race` и `::test_patch_task_with_race` — конкурентные
  создание и переименование на реальном PostgreSQL; дубли в разном регистре, одинаковое название у разных
  пользователей, переименование задачи в собственное название; unit-тесты на фейковом репозитории.

### Доступ только к своим задачам (IDOR)

- **Проблема.** Если искать задачу только по `id`, можно читать и менять чужие задачи, перебирая идентификаторы.
- **Решение.** Все запросы к задаче фильтруются по `user_id` текущего пользователя. Чужая задача неотличима от
  несуществующей — `404`, а не `403`, чтобы не раскрывать факт её существования.
- **Где.** `SqlAlchemyRepository.get_task` в `src/taskflow/repository.py`, `MainService.get_task` в
  `src/taskflow/service.py`.
- **Тесты.** `tests/api/test_access.py` (запросы без токена, чтение/изменение/удаление чужой задачи, изоляция списков),
  `tests/unit/test_service.py` (`test_get_alien_task`, `test_update_alien_task`, `test_delete_alien_task`).

### Rate limiting входа

- **Проблема.** Без ограничения `/api/auth/token` позволяет перебирать пароли.
- **Решение.** Скользящее окно в виде журнала попыток на Redis sorted set: в одной транзакции (`MULTI`/`EXEC`)
  добавляется попытка, удаляются записи старше окна, обновляется TTL ключа и считается количество. Если лимит
  превышен, своя запись удаляется (отклонённые попытки не занимают место в окне), а `Retry-After` считается от самой
  старой попытки в окне. Два лимита за 60 секунд: 20 попыток с одного IP и 5 попыток на пару IP + логин (логин
  приводится к нижнему регистру). При превышении любого — `429 Too many requests` с заголовком `Retry-After`.
  Если Redis недоступен (таймауты 0,5 с), лимитер пропускает запрос и пишет предупреждение в лог (fail-open):
  вход важнее защиты от перебора на время сбоя.
- **Где.** `src/taskflow/ratelimit.py` (`RedisRateLimiter` за `Protocol` `RateLimiter`), зависимость
  `check_login_rate_limit` в `src/taskflow/api/deps.py`, лимиты — `src/taskflow/config.py`.
- **Тесты.** `tests/integration/test_rate_limiter.py` — на реальном Redis: `limit + 1` конкурентных попыток дают ровно
  одну отказанную, отклонённая попытка не остаётся в окне, после окна снова можно, у ключа есть TTL, fail-open с
  записью в лог; `tests/api/test_auth.py` — лимит на пару, регистр логина, лимит по IP, другой IP не затронут.
- **Реальный IP за прокси.** Лимит держится на IP клиента. За Caddy его берёт uvicorn из `X-Forwarded-For`
  (`FORWARDED_ALLOW_IPS` в `compose.yaml`); Caddy входящему `X-Forwarded-For` не доверяет и выставляет реальный адрес.
  Сейчас `FORWARDED_ALLOW_IPS="*"`, поэтому это безопасно, только пока порт `api` недоступен снаружи — именно это
  делает `compose.prod.yaml`.

### Request ID, access-лог, CORS

- **Решение.** Middleware принимает входящий `X-Request-ID`, если он подходит под `[A-Za-z0-9-]{1,64}`, иначе
  генерирует новый; возвращает его в ответе и пишет access-лог (метод, путь, статус, длительность, request id).
  CORS разрешает только адреса из `APP_CORS_ORIGINS` (по умолчанию dev-фронт `http://localhost:3000`) и открывает
  фронту заголовок `X-Request-ID`, чтобы показывать его в ошибках.
- **Где.** `src/taskflow/middleware.py`, `src/taskflow/utils.py`, `src/taskflow/app.py`.
- **Тесты.** `tests/api/test_middleware.py`, `tests/unit/test_utils.py`.

### Доменные ошибки и конфигурация

- Сервис не знает про HTTP: он бросает `DomainError` и наследников (`NotFoundError` → 404, `ConflictError` → 409,
  `AuthError` → 401 с `WWW-Authenticate: Bearer`, `RateLimitError` → 429 с `Retry-After`). Статус и заголовки
  описаны в самих классах, в JSON их превращает один обработчик в фабрике приложения (`src/taskflow/errors.py`,
  `src/taskflow/app.py`).
- Конфигурация — pydantic-settings с префиксом `APP_`, секретный ключ — `SecretStr` (`src/taskflow/config.py`).
  Секреты приходят из окружения: `.env` исключён из образа через `.dockerignore`.

## Архитектура

### Слои

```
HTTP-запрос
  └─ роутер (api/*.py): валидация Pydantic-схемами, зависимости FastAPI
       └─ MainService (service.py): бизнес-правила, бросает DomainError
            └─ Repository — Protocol (repository.py)
                 ├─ SqlAlchemyRepository — PostgreSQL, в приложении
                 └─ FakeRepository — словари в памяти, в unit-тестах

DomainError ──► обработчик в create_app() ──► JSON {"detail": ...} + статус + заголовки
```

Сервис зависит от протокола, а не от SQLAlchemy, поэтому бизнес-логика тестируется без базы.

### Код бэкенда

```
backend/src/taskflow/
├── main.py          точка входа uvicorn: app = create_app()
├── app.py           фабрика приложения: роутеры, обработчик DomainError, CORS, middleware
├── config.py        Settings на pydantic-settings (префикс APP_), лимиты и сроки токенов
├── db.py            lifespan: движок SQLAlchemy и клиент Redis, зависимость сессии
├── models.py        ORM-модели User, Task, RefreshToken и уникальный индекс по lower(title)
├── schemas.py       Pydantic-схемы запросов и ответов
├── repository.py    протокол Repository и реализация на SQLAlchemy
├── service.py       MainService: пользователи, задачи, выдача и ротация refresh-токенов
├── security.py      Argon2, JWT, генерация и хеширование refresh-токенов
├── ratelimit.py     скользящее окно на Redis sorted set, fail-open
├── middleware.py    X-Request-ID и access-лог
├── errors.py        иерархия доменных ошибок со статусами и заголовками
├── utils.py         время в UTC, перевод дней в секунды, проверка X-Request-ID
└── api/
    ├── deps.py      зависимости: репозиторий, сервис, текущий пользователь, проверка rate limit
    ├── auth.py      /api/auth/token, /api/auth/refresh, /api/auth/logout
    ├── users.py     /api/users, /api/users/me, /api/users/stats
    └── tasks.py     /api/tasks, /api/tasks/{task_id}
```

### Контейнеры Compose

```
браузер ──► web (Caddy, :8080 локально / 80+443 на VPS)
              ├─ /api/*     → api:8000 (FastAPI, uvicorn)
              └─ остальное → статика Nuxt (SPA fallback на 200.html)

api ──► db (PostgreSQL 18, healthcheck; init-скрипт создаёт базу taskflow_test)
    └─► redis (Redis 8, healthcheck)

migrate — разовый контейнер: alembic upgrade head после того, как db стала healthy;
api стартует только после его успешного завершения.
```

Фронт и API на одном origin, поэтому в Compose-сборке CORS не участвует, а refresh-cookie с `SameSite=Strict`
работает без ухищрений. Образ бэкенда собирается на uv: сначала ставятся зависимости из `uv.lock` отдельным слоем,
потом копируется код, так что правка кода не переустанавливает зависимости.

## Запуск локально

Нужны Docker и Docker Compose.

```bash
cp .env.example .env      # заполнить PG_PASSWORD и SECRET_KEY
docker compose up --build
```

- Фронт: http://localhost:8080
- Swagger: http://localhost:8080/api/docs

Cookie с `Secure` браузеры принимают на `http://localhost`, поэтому вход работает без HTTPS.

Разработка фронта с hot reload: `docker compose up db redis migrate api`, затем в `frontend/` — `npm ci` и
`npm run dev` (http://localhost:3000, `/api` проксируется на `http://localhost:8000`).

## Тесты и проверки

101 тест в трёх уровнях:

- **unit** (`tests/unit/`, 31) — сервис на `FakeRepository` в памяти, безопасность (хеши, JWT), утилиты. Внешние
  сервисы не нужны.
- **API** (`tests/api/`, 65) — приложение целиком через `TestClient` на отдельной базе `taskflow_test` и Redis
  (база 15). Сюда же входят тесты гонок с конкурентными транзакциями на PostgreSQL. Перед и после каждого теста
  таблицы очищаются `TRUNCATE`, а Redis — `FLUSHDB`; фикстуры отказываются чистить что-то кроме `127.0.0.1:5433`
  (база `taskflow_test`) и `127.0.0.1:6380/15`.
- **integration** (`tests/integration/`, 5) — `RedisRateLimiter` на реальном Redis.

### Запуск локально

API-тесты подключаются к `postgresql+asyncpg://taskflow:localdev@127.0.0.1:5433/taskflow_test` — пароль `localdev`
зашит в `tests/api/conftest.py`. Поэтому в корневом `.env` должно быть `PG_PASSWORD=localdev`, причём на момент первого
создания тома `pgdata`: пароль и база `taskflow_test` (скрипт `init/01_taskflow_test.sql`) применяются только при
инициализации пустого тома.

```bash
# из корня репозитория
docker compose up -d db redis

# из backend/: накатить схему на тестовую базу (env.py читает все обязательные настройки)
cd backend
APP_DATABASE_URL="postgresql+asyncpg://taskflow:localdev@127.0.0.1:5433/taskflow_test" \
APP_SECRET_KEY="test" \
APP_REDIS_URL="redis://127.0.0.1:6380/15" \
uv run alembic upgrade head

uv run ruff check
uv run ruff format --check
uv run mypy src tests
uv run pytest
```

### CI

`.github/workflows/workflow.yml` запускается на push в `master` и на pull request. Два параллельных job'а:

- **backend** — service containers PostgreSQL 18 (сразу с базой `taskflow_test`) и Redis 8 с healthcheck на тех же
  портах, что локально (5433 и 6380); `uv sync --locked`, `alembic upgrade head`, затем `ruff check`,
  `ruff format --check`, `mypy src tests`, `pytest`. Проверки идут независимо: падение одной не скрывает остальные.
- **frontend** — Node 24, `npm ci`, `npm run typecheck`, `npm run generate`.

## Деплой

Схема для VPS подготовлена, но публично проект не развёрнут. `compose.prod.yaml` накладывается поверх `compose.yaml`
(`docker compose -f compose.yaml -f compose.prod.yaml up -d --build`): убирает публикацию портов `db`, `redis` и `api`,
оставляет наружу только Caddy на 80/443 и добавляет `restart: unless-stopped`. Caddy при заданном в `.env`
`SITE_ADDRESS` (домене) сам получает сертификат Let's Encrypt. Нужен Docker Compose 2.24+ из-за `!reset`/`!override`.

## Что дальше

- **Конкурентная регистрация.** `create_user` проверяет занятость имени, а потом вставляет пользователя — та же гонка
  check-then-insert, что была с задачами. Уникальность `users.name` гарантирует база, но `IntegrityError` не
  переводится в доменную ошибку, и второй параллельный запрос получает `500` вместо `409`.
- **Деплой.** Развернуть на VPS по готовой схеме и проверить HTTPS, реальный IP в rate limit и перезапуски.
- **Статистика.** `/api/users/stats` отдаёт имена и счётчики всех пользователей любому вошедшему — для демо это
  нормально, для реального сервиса нужно ограничить.
- **Тесты.** Нет измерения покрытия и нагрузочных тестов; для фронтенда есть только проверка типов и сборка, без
  e2e-тестов.
