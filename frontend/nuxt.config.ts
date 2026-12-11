// https://nuxt.com/docs/api/nuxt-config
export default defineNuxtConfig({
  compatibilityDate: '2026-12-01',
  // Чистый SPA: `nuxt generate` кладёт статику в .output/public (index.html + 200.html для SPA fallback).
  ssr: false,
  devtools: { enabled: false },
  css: ['~/assets/css/main.css'],
  app: {
    head: {
      title: 'TaskFlow — демо API',
      htmlAttrs: { lang: 'ru' },
      meta: [
        { name: 'viewport', content: 'width=device-width, initial-scale=1' },
        { name: 'description', content: 'Демо-интерфейс к API TaskFlow' },
      ],
    },
  },
  nitro: {
    // Только для `nuxt dev`: фронт ходит на относительные /api/..., как за Caddy в проде.
    devProxy: {
      '/api': { target: 'http://localhost:8000/api', changeOrigin: true },
    },
  },
  typescript: { strict: true },
})
