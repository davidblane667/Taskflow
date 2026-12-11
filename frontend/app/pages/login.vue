<script setup lang="ts">
import { ApiError, toApiError } from '~/utils/api-error'

useHead({ title: 'Вход — TaskFlow' })

const { login } = useApi()

const name = ref('')
const password = ref('')
const pending = ref(false)
const error = ref<ApiError | null>(null)

// Обратный отсчёт по Retry-After после 429. Считаем от дедлайна, а не декрементом:
// браузер троттлит таймеры фоновых вкладок, и счётчик «по тикам» отставал бы.
const retryLeft = ref(0)
let timer: ReturnType<typeof setInterval> | undefined

function startCountdown(seconds: number) {
  clearInterval(timer)
  const deadline = Date.now() + seconds * 1000
  retryLeft.value = seconds
  timer = setInterval(() => {
    retryLeft.value = Math.max(0, Math.ceil((deadline - Date.now()) / 1000))
    if (retryLeft.value <= 0) {
      clearInterval(timer)
      retryLeft.value = 0
      if (error.value?.status === 429) error.value = null
    }
  }, 1000)
}

onBeforeUnmount(() => clearInterval(timer))

const errorMessage = computed(() => {
  switch (error.value?.status) {
    case 401:
      return 'Неверное имя или пароль'
    case 429:
      return 'Слишком много попыток'
    default:
      return undefined
  }
})

const canSubmit = computed(() => !pending.value && retryLeft.value === 0 && name.value !== '' && password.value !== '')

async function onSubmit() {
  if (!canSubmit.value) return
  pending.value = true
  error.value = null
  try {
    await login(name.value, password.value)
    await navigateTo('/')
  } catch (e) {
    const err = toApiError(e)
    error.value = err
    if (err.status === 429) startCountdown(err.retryAfter ?? 60)
  } finally {
    pending.value = false
  }
}
</script>

<template>
  <div class="auth stack">
    <section class="card about">
      <h2>TaskFlow — демо API</h2>
      <p>
        Учебный бэкенд менеджера задач: FastAPI, PostgreSQL, Redis, JWT с ротацией refresh-токенов и rate limiting.
        Этот интерфейс — витрина API: здесь можно зарегистрироваться, завести задачи и посмотреть, как сервер отдаёт ошибки.
      </p>
      <p><a href="/api/docs" target="_blank" rel="noopener">Документация API (Swagger) →</a></p>
    </section>

    <form class="card stack" novalidate @submit.prevent="onSubmit">
      <h1>Вход</h1>
      <div>
        <label for="login-name">Имя</label>
        <input id="login-name" v-model="name" type="text" autocomplete="username" required>
      </div>
      <div>
        <label for="login-password">Пароль</label>
        <input id="login-password" v-model="password" type="password" autocomplete="current-password" required>
      </div>

      <ErrorBox :error="error" :message="errorMessage">
        <p v-if="error?.status === 429 && retryLeft > 0" class="countdown">
          Повторите через {{ retryLeft }} с
        </p>
      </ErrorBox>

      <button class="btn btn-primary submit" type="submit" :disabled="!canSubmit">
        <template v-if="retryLeft > 0">Вход доступен через {{ retryLeft }} с</template>
        <template v-else-if="pending">Входим…</template>
        <template v-else>Войти</template>
      </button>

      <p class="muted small hint">Вход ограничен: 5 попыток в минуту на логин</p>
      <p class="small">Нет аккаунта? <NuxtLink to="/register">Зарегистрироваться</NuxtLink></p>
    </form>
  </div>
</template>

<style scoped>
.auth {
  max-width: 420px;
  margin: 1.5rem auto;
}

.about h2 {
  font-size: 1.05rem;
  margin: 0 0 0.4rem;
}

.about p {
  margin: 0.4rem 0 0;
  font-size: 0.92rem;
}

.submit {
  width: 100%;
}

.countdown {
  margin: 0.25rem 0 0;
  font-variant-numeric: tabular-nums;
}

.hint,
form p.small {
  margin-top: 0.5rem;
}
</style>
