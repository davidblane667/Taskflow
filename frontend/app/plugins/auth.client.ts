// Восстанавливает сессию по refresh-cookie до первой навигации, чтобы middleware уже знал, вошёл ли пользователь.
export default defineNuxtPlugin({
  name: 'auth-restore',
  async setup() {
    await useApi().restoreSession()
  },
})
