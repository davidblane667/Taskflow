const GUEST_ONLY = new Set(['/login', '/register'])

export default defineNuxtRouteMiddleware((to) => {
  const loggedIn = Boolean(useAccessToken().value)
  const path = to.path.replace(/\/+$/, '') || '/'
  if (GUEST_ONLY.has(path)) {
    if (loggedIn) return navigateTo('/')
  } else if (!loggedIn) {
    return navigateTo('/login')
  }
})
