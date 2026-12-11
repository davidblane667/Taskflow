/** Единый тип ошибки API (docs/demo-frontend.md, раздел 4). */
export class ApiError extends Error {
  status: number
  fieldErrors?: Record<string, string>
  retryAfter?: number
  requestId?: string

  constructor(init: { status: number; message: string; fieldErrors?: Record<string, string>; retryAfter?: number; requestId?: string }) {
    super(init.message)
    this.name = 'ApiError'
    this.status = init.status
    this.fieldErrors = init.fieldErrors
    this.retryAfter = init.retryAfter
    this.requestId = init.requestId
  }
}

interface ValidationItem {
  loc: (string | number)[]
  msg: string
  type: string
  ctx?: Record<string, unknown>
}

interface FetchLikeError {
  response?: Response & { _data?: unknown }
  data?: unknown
}

function translateValidation(item: ValidationItem): string {
  const ctx = item.ctx ?? {}
  switch (item.type) {
    case 'missing':
      return 'Обязательное поле'
    case 'string_too_short':
      return `Минимум ${ctx.min_length} символов`
    case 'greater_than_equal':
      return `Значение должно быть не меньше ${ctx.ge}`
    case 'less_than_equal':
      return `Значение должно быть не больше ${ctx.le}`
    default:
      return item.msg
  }
}

/** Приводит ошибку $fetch (или любую другую) к ApiError. detail бывает строкой или массивом (422). */
export function toApiError(e: unknown): ApiError {
  if (e instanceof ApiError) return e

  const fe = e as FetchLikeError
  const response = fe?.response
  if (!response) {
    return new ApiError({ status: 0, message: 'Сервер недоступен. Проверьте, что API запущен.' })
  }

  const status = response.status
  const requestId = response.headers.get('X-Request-ID') ?? undefined
  const retryHeader = response.headers.get('Retry-After')
  const retryAfter = retryHeader ? Number.parseInt(retryHeader, 10) || undefined : undefined

  const body = (fe.data ?? response._data) as { detail?: unknown } | undefined
  const detail = body?.detail

  if (Array.isArray(detail)) {
    const fieldErrors: Record<string, string> = {}
    for (const item of detail as ValidationItem[]) {
      const field = String(item.loc?.at(-1) ?? '')
      if (field && !fieldErrors[field]) fieldErrors[field] = translateValidation(item)
    }
    return new ApiError({ status, message: 'Проверьте поля формы', fieldErrors, retryAfter, requestId })
  }

  const message = typeof detail === 'string' ? detail : `Ошибка ${status}`
  return new ApiError({ status, message, retryAfter, requestId })
}
