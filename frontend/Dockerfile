# --- сборка статики Nuxt ---
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json nuxt.config.ts tsconfig.json ./
RUN npm ci
COPY . .
RUN npm run generate

# --- Caddy: статика + reverse proxy на API ---
FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/.output/public /srv
