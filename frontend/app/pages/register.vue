<script setup lang="ts">
import { ApiError, toApiError } from '~/utils/api-error'
import { NAME_MIN, PASSWORD_MIN, type UserIn, type UserOut } from '~/utils/api-types'

useHead({ title: 'Регистрация — TaskFlow' })

const { request, login } = useApi()

const name = ref('')
const password = ref('')
const pending = ref(false)
const submitted = ref(false)
const error = ref<ApiError | null>(null)
const serverFieldErrors = ref<Record<string, string>>({})

// Клиентская валидация по правилам схемы UserIn.
const clientErrors = computed(() => {
  const errs: Record<string, string> = {}
  if (name.value.length < NAME_MIN) errs.name = `Минимум ${NAME_MIN} символа`
  if (password.value.length < PASSWORD_MIN) errs.password = `Минимум ${PASSWORD_MIN} символов`
  return errs
})

const fieldError = (field: string) =>
  serverFieldErrors.value[field] ?? (submitted.value ? clientErrors.value[field] : undefined)

watch(name, () => {
  delete serverFieldErrors.value.name
})
watch(password, () => {
  delete serverFieldErrors.value.password
})

async function onSubmit() {
  submitted.value = true
  if (Object.keys(clientErrors.value).length > 0) return

  pending.value = true
  error.value = null
  serverFieldErrors.value = {}
  try {
    const body: UserIn = { name: name.value, password: password.value }
    await request<UserOut>('/users', { method: 'POST', body, auth: false })
  } catch (e) {
    const err = toApiError(e)
    if (err.status === 409) serverFieldErrors.value = { name: err.message }
    else if (err.fieldErrors) serverFieldErrors.value = err.fieldErrors
    error.value = err
    pending.value = false
    return
  }

  // Пользователь создан — сразу входим теми же данными.
  try {
    await login(name.value, password.value)
    await navigateTo('/')
  } catch (e) {
    error.value = toApiError(e)
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="auth">
    <form class="card stack" novalidate @submit.prevent="onSubmit">
      <h1>Регистрация</h1>
      <div>
        <label for="reg-name">Имя</label>
        <input
          id="reg-name"
          v-model="name"
          type="text"
          autocomplete="username"
          :class="{ invalid: fieldError('name') }"
          :aria-invalid="Boolean(fieldError('name'))"
        >
        <p v-if="fieldError('name')" class="field-error">{{ fieldError('name') }}</p>
      </div>
      <div>
        <label for="reg-password">Пароль</label>
        <input
          id="reg-password"
          v-model="password"
          type="password"
          autocomplete="new-password"
          :class="{ invalid: fieldError('password') }"
          :aria-invalid="Boolean(fieldError('password'))"
        >
        <p v-if="fieldError('password')" class="field-error">{{ fieldError('password') }}</p>
        <p v-else class="muted small hint">Не короче {{ PASSWORD_MIN }} символов</p>
      </div>

      <ErrorBox :error="error" />

      <button class="btn btn-primary submit" type="submit" :disabled="pending">
        {{ pending ? 'Создаём…' : 'Зарегистрироваться' }}
      </button>
      <p class="small">Уже есть аккаунт? <NuxtLink to="/login">Войти</NuxtLink></p>
    </form>
  </div>
</template>

<style scoped>
.auth {
  max-width: 420px;
  margin: 1.5rem auto;
}

.submit {
  width: 100%;
}

.hint {
  margin: 0.25rem 0 0;
}
</style>
