import type { Token, UserOut } from '~/utils/api-types'
import { ApiError, toApiError } from '~/utils/api-error'

type Method = 'GET' | 'POST' | 'PATCH' | 'DELETE'

export interface RequestOptions {
  method?: Method
  body?: object | URLSearchParams
  query?: Record<string, string | number | boolean | undefined>
  /** false — публичный эндпоинт: без Bearer и без попытки refresh на 401. */
  auth?: boolean
}

/** Access-токен живёт только в памяти вкладки. */
export const useAccessToken = () => useState<string | null>('access-token', () => null)
export const useCurrentUser = () => useState<UserOut | null>('current-user', () => null)

/**
 * Общий для вкладки промис refresh (single-flight).
 * Сервер отзывает все refresh-токены при повторном использовании старого,
 * поэтому два параллельных refresh с одной cookie разлогинили бы пользователя.
 */
let refreshInFlight: Promise<string | null> | null = null

async function callRefresh(): Promise<string | null> {
  try {
    const t = await $fetch<Token>('/api/auth/refresh', { method: 'POST' })
    return t.access_token
  } catch (e) {
    const err = toApiError(e)
    if (err.status === 401) return null
    throw err
  }
}

/** Между вкладками refresh сериализуется через Web Locks: вторая вкладка отправит уже обновлённую cookie. */
function refreshAcrossTabs(): Promise<string | null> {
  if (typeof navigator !== 'undefined' && navigator.locks) {
    return navigator.locks.request('taskflow-refresh', callRefresh)
  }
  return callRefresh()
}

export function useApi() {
  // Всё, что требует контекста Nuxt, берём синхронно при вызове композабла.
  const token = useAccessToken()
  const user = useCurrentUser()
  const router = useRouter()

  function clearSession() {
    token.value = null
    user.value = null
  }

  /** true — получен новый access-токен; false — refresh-cookie нет или она невалидна. Сам refresh не ретраится. */
  async function refresh(): Promise<boolean> {
    refreshInFlight ??= refreshAcrossTabs().finally(() => {
      refreshInFlight = null
    })
    const newToken = await refreshInFlight
    token.value = newToken
    if (newToken === null) user.value = null
    return newToken !== null
  }

  function send<T>(path: string, opts: RequestOptions, accessToken: string | null): Promise<T> {
    const useBearer = (opts.auth ?? true) && accessToken
    return $fetch<T>(`/api${path}`, {
      method: opts.method ?? 'GET',
      body: opts.body as Record<string, unknown> | URLSearchParams | undefined,
      query: opts.query,
      headers: useBearer ? { Authorization: `Bearer ${accessToken}` } : undefined,
    })
  }

  /** Запрос к API. Ошибки всегда приходят как ApiError. На 401 — один refresh и максимум один повтор. */
  async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
    const usedToken = token.value
    try {
      return await send<T>(path, opts, usedToken)
    } catch (e) {
      const err = toApiError(e)
      if (opts.auth === false || err.status !== 401) throw err

      // Пока шёл запрос, токен мог уже обновить параллельный запрос — тогда refresh не нужен.
      const tokenChanged = token.value !== null && token.value !== usedToken
      const ok = tokenChanged || (await refresh())
      if (!ok) {
        clearSession()
        await router.push('/login')
        throw err
      }
      try {
        return await send<T>(path, opts, token.value)
      } catch (e2) {
        throw toApiError(e2)
      }
    }
  }

  async function loadMe(): Promise<UserOut> {
    const me = await request<UserOut>('/users/me')
    user.value = me
    return me
  }

  /** OAuth2 password flow: тело строго form-urlencoded, иначе сервер вернёт 422. */
  async function login(name: string, password: string): Promise<void> {
    const t = await request<Token>('/auth/token', {
      method: 'POST',
      body: new URLSearchParams({ username: name, password }),
      auth: false,
    })
    token.value = t.access_token
    await loadMe()
  }

  async function logout(): Promise<void> {
    try {
      await request<void>('/auth/logout', { method: 'POST', auth: false })
    } catch {
      // Сессию в памяти чистим в любом случае.
    }
    clearSession()
    await router.push('/login')
  }

  /** Восстановление сессии по refresh-cookie при загрузке. 401 — просто гость, не ошибка. */
  async function restoreSession(): Promise<void> {
    try {
      if (await refresh()) await loadMe()
    } catch (e) {
      clearSession()
      if (!(e instanceof ApiError && e.status === 401)) console.warn('Не удалось восстановить сессию', e)
    }
  }

  return { request, login, logout, loadMe, restoreSession, token, user }
}
