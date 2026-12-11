<script setup lang="ts">
import { ApiError, toApiError } from '~/utils/api-error'
import { PRIORITIES, TITLE_MIN, type TaskIn, type TaskOut } from '~/utils/api-types'

useHead({ title: 'Задачи — TaskFlow' })

/** Сервер отдаёт максимум 100 задач за запрос, пагинации нет. */
const LIST_LIMIT = 100

const { request } = useApi()

// ---- список ----
const tasks = ref<TaskOut[]>([])
const minPriority = ref(1)
const loading = ref(true)
const listError = ref<ApiError | null>(null)

async function loadTasks() {
  loading.value = true
  listError.value = null
  try {
    tasks.value = await request<TaskOut[]>('/tasks', { query: { min_priority: minPriority.value, limit: LIST_LIMIT } })
  } catch (e) {
    listError.value = toApiError(e)
  } finally {
    loading.value = false
  }
}

watch(minPriority, loadTasks)
onMounted(loadTasks)

function onUpdated(task: TaskOut) {
  if (task.priority < minPriority.value) {
    tasks.value = tasks.value.filter((t) => t.id !== task.id)
    return
  }
  tasks.value = tasks.value.map((t) => (t.id === task.id ? task : t))
}

function onDeleted(id: number) {
  tasks.value = tasks.value.filter((t) => t.id !== id)
}

const openCount = computed(() => tasks.value.filter((t) => !t.done).length)

// ---- создание ----
const form = reactive({ title: '', priority: 3, description: '' })
const creating = ref(false)
const submitted = ref(false)
const createError = ref<ApiError | null>(null)
const serverFieldErrors = ref<Record<string, string>>({})

const titleError = computed(() => {
  if (serverFieldErrors.value.title) return serverFieldErrors.value.title
  if (submitted.value && form.title.trim().length < TITLE_MIN) return `Минимум ${TITLE_MIN} символа`
  return undefined
})

watch(
  () => form.title,
  () => {
    delete serverFieldErrors.value.title
  },
)

async function createTask() {
  submitted.value = true
  if (titleError.value) return

  creating.value = true
  createError.value = null
  serverFieldErrors.value = {}
  try {
    const body: TaskIn = {
      title: form.title.trim(),
      priority: form.priority,
      description: form.description.trim() || null,
    }
    const task = await request<TaskOut>('/tasks', { method: 'POST', body })
    if (task.priority >= minPriority.value) tasks.value = [...tasks.value, task].sort((a, b) => a.id - b.id)
    form.title = ''
    form.description = ''
    submitted.value = false
  } catch (e) {
    const err = toApiError(e)
    if (err.status === 409) serverFieldErrors.value = { title: err.message }
    else if (err.fieldErrors) serverFieldErrors.value = err.fieldErrors
    createError.value = err
  } finally {
    creating.value = false
  }
}
</script>

<template>
  <div class="stack">
    <form class="card create" novalidate @submit.prevent="createTask">
      <h1>Новая задача</h1>
      <div class="create-row">
        <div class="grow">
          <label for="new-title">Название</label>
          <input
            id="new-title"
            v-model="form.title"
            type="text"
            placeholder="Что нужно сделать?"
            :class="{ invalid: titleError }"
            :aria-invalid="Boolean(titleError)"
          >
        </div>
        <div>
          <label for="new-priority">Приоритет</label>
          <select id="new-priority" v-model.number="form.priority">
            <option v-for="p in PRIORITIES" :key="p" :value="p">{{ p }}</option>
          </select>
        </div>
      </div>
      <p v-if="titleError" class="field-error">{{ titleError }}</p>
      <div class="desc">
        <label for="new-description">Описание <span class="muted small">(необязательно)</span></label>
        <textarea id="new-description" v-model="form.description" rows="2" />
      </div>
      <ErrorBox v-if="createError && !titleError" :error="createError" />
      <button class="btn btn-primary" type="submit" :disabled="creating">
        {{ creating ? 'Создаём…' : 'Добавить' }}
      </button>
    </form>

    <section class="card">
      <div class="list-head">
        <h2>
          Мои задачи
          <span v-if="!loading && tasks.length" class="muted small">открыто {{ openCount }} из {{ tasks.length }}</span>
        </h2>
        <div class="filter">
          <label for="min-priority">Приоритет от</label>
          <select id="min-priority" v-model.number="minPriority">
            <option v-for="p in PRIORITIES" :key="p" :value="p">{{ p }}</option>
          </select>
        </div>
      </div>

      <ErrorBox :error="listError">
        <button class="btn btn-sm retry" @click="loadTasks">Повторить</button>
      </ErrorBox>

      <p v-if="loading" class="muted state">Загрузка…</p>
      <p v-else-if="!listError && tasks.length === 0" class="muted state">
        {{ minPriority > 1 ? `Нет задач с приоритетом от ${minPriority}.` : 'Задач пока нет — создайте первую.' }}
      </p>
      <ul v-else class="list">
        <TaskItem v-for="task in tasks" :key="task.id" :task="task" @updated="onUpdated" @deleted="onDeleted" />
      </ul>
      <p v-if="!loading && tasks.length >= LIST_LIMIT" class="muted small">
        Показаны первые {{ LIST_LIMIT }} задач — это максимум, который отдаёт API за один запрос.
      </p>
    </section>
  </div>
</template>

<style scoped>
.create h1 {
  font-size: 1.1rem;
}

.create > * + * {
  margin-top: 0.75rem;
}

.create-row {
  display: flex;
  gap: 0.75rem;
  align-items: flex-end;
}

.grow {
  flex: 1;
  min-width: 0;
}

.create-row select {
  width: 5rem;
}

.create-row + .field-error {
  margin-top: 0.25rem;
}

.list-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  flex-wrap: wrap;
}

.list-head h2 {
  font-size: 1.1rem;
  margin: 0;
}

.filter {
  display: flex;
  align-items: center;
  gap: 0.5rem;
}

.filter label {
  margin: 0;
  font-weight: 400;
  color: var(--muted);
  white-space: nowrap;
}

.filter select {
  width: 4.5rem;
}

.list {
  margin: 0.5rem 0 0;
  padding: 0;
}

.state {
  margin: 1.25rem 0 0.5rem;
  text-align: center;
}

.retry {
  margin-top: 0.4rem;
}

section > .error-box {
  margin-top: 0.75rem;
}
</style>
