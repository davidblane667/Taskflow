# Демо-фронт TaskFlow: задание для Claude Code

Этот файл — техническое задание. Прочитай его целиком перед началом работы.

## 0. Цель и рамки

Нужен лёгкий демо-интерфейс к API TaskFlow, чтобы рекрутер или интервьюер мог открыть сайт и «потыкать»: зарегистрироваться, войти, создать и отредактировать задачи, увидеть, как API отдаёт ошибки (включая rate limit на логине).

- Это витрина бэкенда, а не самостоятельный продукт. Минимум экранов, никакой лишней функциональности.
- Используй **только** API, описанный в разделе 3. Он сверен с кодом `backend/src/taskflow/`. Не придумывай эндпоинты, поля и форматы. Если чего-то не хватает — остановись и спроси, не обходи на фронте.
- **Не меняй ничего в `backend/`.** Это учебный код автора, правки бэкенда (раздел 6) он делает сам. Перед началом проверь, что они уже сделаны (раздел 6, «Как проверить»). Если нет — сообщи и не начинай.
- Не коммить. Автор посмотрит diff сам.

## 1. Архитектура: монолит на одном origin

```
браузер ──► Caddy (сервис web в compose)
              ├─ /api/*  → reverse_proxy api:8000   (FastAPI)
              └─ всё остальное → статика Nuxt из /srv (SPA fallback на 200.html)
api ──► db (postgres), redis
```

- Nuxt собирается статикой (`ssr: false` + `nuxt generate`), результат копируется в образ Caddy.
- Фронт и API отдаются с **одного origin**, поэтому CORS не участвует, а refresh-cookie (`SameSite=Strict`, `HttpOnly`, `Secure`) работает без ухищрений.
- В dev-режиме тот же принцип: dev-сервер Nuxt проксирует `/api` на `http://localhost:8000`, фронт ходит на относительные пути `/api/...`.

**Почему Caddy, а не `StaticFiles` в FastAPI.** На VPS нужен HTTPS: refresh-cookie выставляется с `Secure`, браузер не примет её по голому HTTP на домене. Caddy сам получает и продлевает сертификат Let's Encrypt по одному имени домена в конфиге. Кроме того, раздача статики и SPA-fallback остаются вне Python-кода, бэкенд не обрастает фронтовой логикой. Цена — один дополнительный контейнер.

## 2. Стек

- Nuxt 4 (актуальная стабильная 4.x), TypeScript, `ssr: false`, структура каталогов Nuxt 4 (`app/pages`, `app/components`, `app/composables`, `app/plugins`).
- Node 24 LTS. Менеджер пакетов — npm (`package-lock.json` в репозитории).
- HTTP — встроенный `$fetch` (ofetch). Без axios.
- Состояние — `useState`/композаблы. Без Pinia, если не понадобится явно.
- Стили — свой небольшой CSS (CSS-переменные, scoped-стили в компонентах). Без UI-китов (Vuetify, PrimeVue, Element, Nuxt UI) и без Tailwind.
- Никаких сторонних модулей Nuxt без необходимости.

Перед тем как писать конфиг, сверь с текущей документацией Nuxt: `ssr: false`, `nuxt generate` (результат в `.output/public`, файлы `index.html` и `200.html`), `nitro.devProxy`. Если API конфигурации изменился — используй актуальный способ и напиши об этом в отчёте.

## 3. Контракт API (после правок бэкенда из раздела 6)

Все пути начинаются с `/api`. Фронт использует только относительные URL.

### Типы (точное отражение Pydantic-схем)

```ts
// schemas.Token
interface Token { access_token: string; token_type: 'bearer' }

// schemas.UserIn — тело регистрации
interface UserIn { name: string /* min 2 */; password: string /* min 8 */ }

// schemas.UserOut
interface UserOut { id: number; name: string }

// schemas.UserStats
interface UserStats { name: string; total: number; open: number }

// schemas.TaskIn — тело создания
interface TaskIn { title: string /* min 3 */; priority?: number /* 1..5, default 3 */; description?: string | null }

// schemas.TaskPatch — частичное обновление
// Передавай только изменённые поля. null запрещён (сервер вернёт 422).
interface TaskPatch { title?: string /* min 3 */; priority?: number /* 1..5 */; done?: boolean }

// schemas.TaskOut — ВНИМАНИЕ: description в ответе нет
interface TaskOut { id: number; title: string; priority: number; done: boolean; user_id: number }
```

### Эндпоинты

| Метод и путь | Авторизация | Тело / параметры | Успех |
|---|---|---|---|
| `POST /api/users` | нет | JSON `UserIn` | 201 `UserOut` |
| `POST /api/auth/token` | нет | **form-urlencoded** `username`, `password` (OAuth2 password flow) | 200 `Token` + Set-Cookie `refresh_token` |
| `POST /api/auth/refresh` | cookie `refresh_token` | без тела | 200 `Token` + новая cookie (ротация) |
| `POST /api/auth/logout` | cookie (необязательна) | без тела | 204, cookie удалена |
| `GET /api/users/me` | Bearer | — | 200 `UserOut` |
| `GET /api/users/stats` | Bearer | — | 200 `UserStats[]` (все пользователи, по имени) |
| `POST /api/tasks` | Bearer | JSON `TaskIn` | 201 `TaskOut` |
| `GET /api/tasks` | Bearer | query `min_priority` (int, default 1), `limit` (1..100, default 10) | 200 `TaskOut[]`, сортировка по `id` |
| `GET /api/tasks/{id}` | Bearer | — | 200 `TaskOut` |
| `PATCH /api/tasks/{id}` | Bearer | JSON `TaskPatch` | 200 `TaskOut` |
| `DELETE /api/tasks/{id}` | Bearer | — | 204 |

Пагинации (offset/cursor) нет. Список запрашивай с `limit=100`, фильтр по приоритету — через `min_priority`. Задачи видны только их владельцу: чужая задача даёт 404.

### Авторизация

- Access-токен — JWT, живёт 15 минут, передаётся в заголовке `Authorization: Bearer <token>`.
- Refresh-токен — только в `HttpOnly` cookie с `Path=/api/auth`, `SameSite=Strict`, `Secure`, живёт 30 дней. JS его не видит и не должен трогать.
- При каждом `/api/auth/refresh` старый refresh-токен отзывается и выдаётся новый. **Повторное использование отозванного токена сервер считает кражей и отзывает все refresh-токены пользователя** (reuse detection). Отсюда требования к фронту в разделе 4.

### Формат ошибок

| Статус | Когда | Тело |
|---|---|---|
| 401 | нет/битый/просроченный access-токен | `{"detail": "Not authenticated"}` или `{"detail": "Could not validate credentials"}` |
| 401 | неверный логин/пароль на `/auth/token` | `{"detail": "Incorrect username or password"}` |
| 401 | нет/невалидный refresh | `{"detail": "Refresh token is invalid"}` |
| 404 | задача не найдена или чужая | `{"detail": "task 5 not found"}` |
| 409 | имя пользователя занято | `{"detail": "user 'bob' already exists"}` |
| 409 | у пользователя уже есть задача с таким названием (без учёта регистра) | `{"detail": "task with title 'X' already exists"}` |
| 422 | ошибка валидации (стандарт FastAPI) | `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}` |
| 429 | rate limit на `/auth/token`: 20 попыток в минуту с IP, 5 в минуту на пару IP + логин | `{"detail": "Too many requests"}` + заголовок `Retry-After: <секунды>` |

Обрати внимание: `detail` бывает строкой (доменные ошибки) или массивом (422). Обработчик ошибок должен уметь оба варианта.

Каждый ответ содержит заголовок `X-Request-ID`. Показывай его мелким шрифтом в блоке ошибки — это полезно для демонстрации логирования.

## 4. Требования к клиенту

1. **Один API-клиент** (`app/composables/useApi.ts` или аналог) поверх `$fetch`: базовый путь `/api`, подстановка Bearer, разбор ошибок в единый тип:
   ```ts
   interface ApiError { status: number; message: string; fieldErrors?: Record<string, string>; retryAfter?: number; requestId?: string }
   ```
   Для 422 собирай `fieldErrors` по последнему элементу `loc`, чтобы подсветить поле формы.
2. **Access-токен хранится только в памяти** (`useState`). Не в `localStorage`, не в cookie из JS.
3. **Восстановление сессии при загрузке:** клиентский плагин вызывает `POST /api/auth/refresh`. 200 — сохранить токен и загрузить `/api/users/me`. 401 — пользователь не вошёл, это нормальное состояние, не ошибка.
4. **Автообновление токена:** на 401 от защищённого эндпоинта один раз вызвать refresh и повторить исходный запрос. Если refresh вернул 401 — очистить состояние и отправить на `/login`. Не зацикливаться: refresh не ретраится, повтор запроса — максимум один.
5. **Single-flight refresh.** Из-за reuse detection два параллельных refresh с одной cookie разлогинят пользователя.
   - Внутри вкладки: все ожидающие запросы ждут один общий промис refresh.
   - Между вкладками: оборачивай вызов refresh в `navigator.locks.request('taskflow-refresh', ...)` (Web Locks API). Вторая вкладка дождётся первой и отправит уже обновлённую cookie.
6. **Логин** отправляет `application/x-www-form-urlencoded` (`URLSearchParams`), а не JSON. Иначе будет 422.
7. **Выход:** `POST /api/auth/logout`, затем очистить состояние в памяти и перейти на `/login`.
8. Route middleware: страницы задач доступны только вошедшим, `/login` и `/register` — только гостям.

## 5. Экраны

Все тексты интерфейса на русском.

- **`/register`** — имя и пароль, клиентская валидация по тем же правилам, что в схеме (имя ≥ 2, пароль ≥ 8). После 201 сразу выполнить вход теми же данными и перейти к задачам. 409 показать у поля имени.
- **`/login`** — имя и пароль. Ошибки:
  - 401 — «Неверное имя или пароль».
  - 429 — сообщение «Слишком много попыток» и **живой обратный отсчёт** из `Retry-After`; кнопка входа заблокирована до конца отсчёта.
  - Мелкая подсказка под формой: «Вход ограничен: 5 попыток в минуту на логин» (так интервьюер поймёт, что rate limit можно увидеть).
- **`/` (задачи)** — главная для вошедшего:
  - Шапка: имя пользователя из `/users/me`, кнопка «Выйти».
  - Форма создания: название, приоритет (1–5, по умолчанию 3). Поле `description` не добавлять: сервер его принимает, но не возвращает и не даёт редактировать, показать его негде.
  - Фильтр «приоритет от» (1–5) → `min_priority`.
  - Список: чекбокс `done` (PATCH `{done}`), название, приоритет. Редактирование названия и приоритета inline (PATCH только изменённых полей). Удаление с подтверждением в UI (не `window.confirm`).
  - 409 при создании или переименовании показать у поля названия.
  - Пустое состояние, состояние загрузки.
- **`/stats`** (необязательный, маленький) — таблица `UserStats`: имя, всего, открытых. Ссылка в шапке.
- **Плашка «О проекте»** на странице входа: 2–3 строки о том, что это демо API TaskFlow (FastAPI, PostgreSQL, Redis, JWT + refresh rotation, rate limiting), и ссылка на `/api/docs` (Swagger).

Дизайн: аккуратный, нейтральный, адаптивный до ширины телефона. Один компонент показа ошибки, переиспользуемый везде.

## 6. Правки бэкенда (делает автор, не Claude Code)

Без этих правок схема из раздела 1 не заработает. Claude Code только проверяет, что они сделаны.

1. **Префикс `/api` для всех роутеров.** В `create_app` подключать роутеры с `prefix="/api"` (или через общий `APIRouter(prefix="/api")`). Тесты в `backend/tests/api/` нужно обновить под новые пути.
2. **Путь refresh-cookie.** В `api/auth.py` `REFRESH_TOKEN_PATH = "/auth"` → `"/api/auth"`. Иначе браузер не отправит cookie на `/api/auth/refresh`.
3. **`tokenUrl` в `api/deps.py`.** `OAuth2PasswordBearer(tokenUrl="/auth/token")` → `"/api/auth/token"`, чтобы кнопка Authorize в Swagger работала.
4. **Swagger под `/api`.** `FastAPI(..., docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)`, чтобы документация проходила через тот же прокси.
5. **Реальный IP клиента за прокси.** Rate limiter берёт `request.client.host`. За Caddy это будет IP контейнера Caddy, и лимит «20 попыток с IP» станет общим на всех посетителей. Нужно, чтобы uvicorn доверял `X-Forwarded-For` от прокси: в сервисе `api` задать переменную окружения `FORWARDED_ALLOW_IPS: "*"` (или флаг `--forwarded-allow-ips "*"` в `CMD`). Это безопасно, только если порт `api` недоступен снаружи (см. раздел 7). Caddy по умолчанию не доверяет входящему `X-Forwarded-For` от клиента и сам выставляет реальный IP.
6. **CORS** при одном origin не нужен. `CORSMiddleware` можно оставить (не мешает) или убрать — на усмотрение автора.
7. *(Необязательно)* Если в UI нужно описание задачи — добавить `description` в `TaskOut` и `TaskPatch`. Пока его нет, фронт поле не показывает.

**Как проверить** (бэкенд запущен через compose):

```bash
curl -i -X POST http://localhost:8000/api/auth/token -d "username=x&password=y"   # 401 или 429, не 404
curl -s http://localhost:8000/api/openapi.json | head -c 200                       # JSON, не 404
grep -n "REFRESH_TOKEN_PATH" backend/src/taskflow/api/auth.py                       # "/api/auth"
```

## 7. Docker и деплой

### Файлы, которые создаёт Claude Code

- `frontend/` — Nuxt-проект.
- `frontend/Dockerfile` — multi-stage: стадия `node:24-alpine` (`npm ci` → `npm run generate`), финальная стадия `caddy:2-alpine`, в неё копируются `.output/public` → `/srv` и `Caddyfile` → `/etc/caddy/Caddyfile`.
- `frontend/.dockerignore` — `node_modules`, `.nuxt`, `.output`.
- `frontend/Caddyfile`, примерно:
  ```
  {$SITE_ADDRESS::80} {
      encode zstd gzip

      handle /api/* {
          reverse_proxy api:8000
      }

      handle {
          root * /srv
          try_files {path} {path}/ /200.html
          file_server
      }
  }
  ```
  Сверь синтаксис с документацией Caddy (`handle`, `try_files`, плейсхолдер `{$VAR:default}`). Для `/_nuxt/*` можно добавить `Cache-Control: public, max-age=31536000, immutable`.
- Сервис `web` в корневом `compose.yaml` (это единственная правка compose, которую делает Claude Code; остальные сервисы не трогать):
  ```yaml
  web:
    build: ./frontend
    environment:
      SITE_ADDRESS: ${SITE_ADDRESS:-:80}
    ports:
      - "8080:80"
    volumes:
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - api
  ```
  и тома `caddy_data`, `caddy_config` в секции `volumes`.
- `compose.prod.yaml` — override для VPS:
  ```yaml
  services:
    db:    { ports: !reset [] }
    redis: { ports: !reset [] }
    api:   { ports: !reset [] }
    web:
      ports: !override
        - "80:80"
        - "443:443"
        - "443:443/udp"
      restart: unless-stopped
  ```
  Остальным сервисам тоже стоит добавить `restart: unless-stopped`. `!reset`/`!override` требуют Docker Compose 2.24+. Порты убираются потому, что Docker публикует порты в обход ufw: без этого Postgres, Redis и API без прокси будут доступны из интернета, а API к тому же доверяет `X-Forwarded-For` от кого угодно.

### Локальный запуск

- Dev: `docker compose up db redis migrate api`, затем в `frontend/` — `npm run dev` (http://localhost:3000, `/api` проксируется на :8000).
- Монолит целиком: `docker compose up --build`, открыть http://localhost:8080. Cookie с `Secure` браузеры принимают на `http://localhost`, поэтому вход работает и без HTTPS.

### Деплой на VPS (коротко, в README)

1. VPS с Docker и Compose v2. Открыть в firewall только 22, 80, 443.
2. Домен (или поддомен) с A-записью на IP сервера — нужен Caddy для сертификата.
3. Код на сервер: у репозитория пока нет remote, поэтому либо приватный репозиторий на GitHub и `git clone`, либо `rsync`.
4. На сервере `.env` в корне: `PG_PASSWORD`, `SECRET_KEY` (длинный случайный), `SITE_ADDRESS=taskflow.example.com`.
5. `docker compose -f compose.yaml -f compose.prod.yaml up -d --build`.
6. Проверить: `https://<домен>/` открывает фронт, `https://<домен>/api/docs` — Swagger.

## 8. Порядок работы и критерии готовности

1. Проверить правки бэкенда (раздел 6). Нет — остановиться и сообщить.
2. Создать Nuxt-проект в `frontend/`, настроить `ssr: false`, dev-прокси, API-клиент, авторизацию.
3. Экраны из раздела 5.
4. Dockerfile, Caddyfile, сервис `web`, `compose.prod.yaml`.
5. Раздел «Демо-фронт и деплой» в корневом `README.md` (запуск локально, деплой по разделу 7).
6. `frontend/CLAUDE.md` — коротко: стек, структура, правило «только API из docs/demo-frontend.md», команды.

Готово, когда:

- `npx nuxi typecheck` проходит без ошибок, `npm run generate` собирает `.output/public` с `200.html`.
- `docker compose up --build` поднимает всё, и на http://localhost:8080 вручную проходят сценарии:
  - регистрация нового пользователя → автоматический вход → пустой список;
  - создание задачи; повторное создание с тем же названием в другом регистре → 409 у поля;
  - отметка `done`, переименование, смена приоритета, удаление;
  - фильтр по приоритету;
  - перезагрузка страницы → пользователь остаётся залогиненным (refresh по cookie);
  - две вкладки, перезагрузка обеих → обе остаются залогиненными;
  - 6 неверных попыток входа подряд → 429 с обратным отсчётом, по окончании вход снова доступен;
  - выход → `/login`, перезагрузка не возвращает сессию.
- В отчёте перечислено, какие сценарии проверены реально, а какие нет.
