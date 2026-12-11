// Точное отражение Pydantic-схем backend/src/taskflow/schemas.py.
// Контракт описан в docs/demo-frontend.md, раздел 3.

export interface Token {
  access_token: string
  token_type: 'bearer'
}

/** Тело регистрации. name ≥ 2, password ≥ 8. */
export interface UserIn {
  name: string
  password: string
}

export interface UserOut {
  id: number
  name: string
}

export interface UserStats {
  name: string
  total: number
  open: number
}

/** Тело создания. title ≥ 3, priority 1..5 (по умолчанию 3). */
export interface TaskIn {
  title: string
  priority?: number
  description?: string | null
}

/** Частичное обновление: только изменённые поля. null запрещён для title/priority/done, для description разрешён. */
export interface TaskPatch {
  title?: string
  priority?: number
  done?: boolean
  description?: string | null
}

export interface TaskOut {
  id: number
  title: string
  priority: number
  done: boolean
  description: string | null
  user_id: number
}

export const NAME_MIN = 2
export const PASSWORD_MIN = 8
export const TITLE_MIN = 3
export const PRIORITIES = [1, 2, 3, 4, 5] as const
