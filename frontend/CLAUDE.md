# TaskFlow — демо-фронт

Лёгкий SPA-интерфейс к API TaskFlow. Витрина бэкенда, а не продукт: минимум экранов, без лишней функциональности.

## Главное правило

Используй **только** API, который реально есть в бэкенде: источник правды — код `../backend/src/taskflow/api/` и `../backend/src/taskflow/schemas.py`, а также Swagger `/api/docs`.
Не придумывай эндпоинты, поля и форматы. Если чего-то не хватает — остановись и спроси, не обходи на фронте.
Ничего не меняй в `../backend/`.

## Стек

- Nuxt 4, TypeScript (strict), `ssr: false`, статическая сборка `nuxt generate` → `.output/public` (`200.html` — SPA fallback).
- HTTP — встроенный `$fetch`. Состояние — `useState`. Без Pinia, axios, UI-китов и Tailwind.
- Стили — свой CSS: переменные и базовые классы в `app/assets/css/main.css`, остальное — scoped в компонентах.
- Прод: Caddy (`Caddyfile`) отдаёт статику и проксирует `/api/*` на `api:8000`; образ собирает `Dockerfile`.

## Структура

- `app/utils/api-types.ts` — типы, точно отражающие Pydantic-схемы, и ограничения полей.
- `app/utils/api-error.ts` — `ApiError` и `toApiError`: `detail` строкой или массивом (422 → `fieldErrors` по последнему `loc`), `Retry-After`, `X-Request-ID`.
- `app/composables/useApi.ts` — единственный API-клиент: Bearer, refresh на 401 (один раз, один повтор),
  single-flight refresh (общий промис + `navigator.locks` между вкладками), login/logout/restoreSession.
- `app/plugins/auth.client.ts` — восстановление сессии по refresh-cookie до первой навигации.
- `app/middleware/auth.global.ts` — `/login`, `/register` только для гостей, остальное — только для вошедших.
- `app/pages/` — `index` (задачи), `login`, `register`, `stats`. `app/components/` — `AppHeader`, `TaskItem`, `ErrorBox` (единый показ ошибок).

## Инварианты авторизации

- Access-токен только в памяти (`useState`), не в `localStorage` и не в cookie.
- Refresh-токен — `HttpOnly` cookie, JS её не трогает. Сервер отзывает все refresh-токены при повторном
  использовании старого, поэтому refresh вызывается только через `refresh()` в `useApi` (single-flight).
- Логин — `application/x-www-form-urlencoded` (`URLSearchParams`), не JSON.

## Команды

```bash
npm ci
npm run dev           # http://localhost:3000, /api → http://localhost:8000 (nitro.devProxy)
npx nuxi typecheck    # проверка типов
npm run generate      # статика в .output/public
```

Монолит целиком (из корня репозитория): `docker compose up --build` → http://localhost:8080.
Все тексты интерфейса — на русском.
