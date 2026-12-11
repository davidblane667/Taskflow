# TaskFlow

## Демо-фронт и деплой

Демо-интерфейс к API (`frontend/`, Nuxt 4, SPA) — витрина бэкенда: регистрация, вход, задачи, ошибки API
(включая rate limit на логине). Техническое задание и контракт API — [docs/demo-frontend.md](docs/demo-frontend.md).

Схема — монолит на одном origin:

```
браузер ──► Caddy (сервис web)
              ├─ /api/*  → api:8000 (FastAPI)
              └─ остальное → статика Nuxt (/srv, SPA fallback на 200.html)
```

Фронт и API на одном origin, поэтому CORS не участвует, а refresh-cookie (`HttpOnly`, `Secure`, `SameSite=Strict`,
`Path=/api/auth`) работает без ухищрений.

### Локальный запуск

В корне нужен `.env` с `PG_PASSWORD` и `SECRET_KEY` (см. `.env.example`).

**Монолит целиком:**

```bash
docker compose up --build
```

Открыть http://localhost:8080, Swagger — http://localhost:8080/api/docs. Cookie с `Secure` браузеры принимают на
`http://localhost`, поэтому вход работает и без HTTPS.

**Разработка фронта** (hot reload):

```bash
docker compose up db redis migrate api
cd frontend
npm ci
npm run dev        # http://localhost:3000, /api проксируется на http://localhost:8000
```

Проверки фронта: `npx nuxi typecheck`, `npm run generate` (статика в `frontend/.output/public`).

### Деплой на VPS

1. VPS с Docker и Docker Compose v2.24+ (нужны `!reset`/`!override` в `compose.prod.yaml`).
   В firewall открыть только 22, 80, 443.
2. Домен или поддомен с A-записью на IP сервера — по нему Caddy получит сертификат Let's Encrypt.
3. Код на сервер: приватный репозиторий на GitHub и `git clone`, либо `rsync`.
4. На сервере в корне проекта `.env`:
   ```dotenv
   PG_PASSWORD=...
   SECRET_KEY=...          # длинная случайная строка, например: openssl rand -hex 32
   SITE_ADDRESS=taskflow.example.com
   ```
5. Запуск:
   ```bash
   docker compose -f compose.yaml -f compose.prod.yaml up -d --build
   ```
6. Проверить: `https://<домен>/` открывает фронт, `https://<домен>/api/docs` — Swagger.

`compose.prod.yaml` убирает публикацию портов `db`, `redis` и `api` и оставляет наружу только Caddy (80/443).
Это важно: Docker публикует порты в обход ufw, а `api` доверяет `X-Forwarded-For` (`FORWARDED_ALLOW_IPS="*"`),
что безопасно только когда до него можно достучаться исключительно через Caddy. Caddy входящему
`X-Forwarded-For` от клиента не доверяет и сам выставляет реальный IP — на нём держится rate limit логина.
