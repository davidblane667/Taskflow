<script setup lang="ts">
import { ApiError, toApiError } from '~/utils/api-error'
import { PRIORITIES, TITLE_MIN, type TaskOut, type TaskPatch } from '~/utils/api-types'

const props = defineProps<{ task: TaskOut }>()
const emit = defineEmits<{ updated: [task: TaskOut]; deleted: [id: number] }>()

const { request } = useApi()

const busy = ref(false)
const error = ref<ApiError | null>(null)
const mode = ref<'view' | 'edit' | 'confirm-delete'>('view')

const draft = reactive({ title: '', priority: 3, description: '' })
const titleError = ref<string | undefined>()

function startEdit() {
  draft.title = props.task.title
  draft.priority = props.task.priority
  draft.description = props.task.description ?? ''
  titleError.value = undefined
  error.value = null
  mode.value = 'edit'
}

function cancel() {
  mode.value = 'view'
  error.value = null
  titleError.value = undefined
}

async function patch(body: TaskPatch): Promise<boolean> {
  busy.value = true
  error.value = null
  try {
    const updated = await request<TaskOut>(`/tasks/${props.task.id}`, { method: 'PATCH', body })
    emit('updated', updated)
    return true
  } catch (e) {
    const err = toApiError(e)
    error.value = err
    if (err.status === 409) titleError.value = err.message
    else if (err.fieldErrors?.title) titleError.value = err.fieldErrors.title
    return false
  } finally {
    busy.value = false
  }
}

function toggleDone() {
  patch({ done: !props.task.done })
}

// PATCH только изменённых полей.
async function save() {
  const title = draft.title.trim()
  if (title.length < TITLE_MIN) {
    titleError.value = `Минимум ${TITLE_MIN} символа`
    return
  }
  const description = draft.description.trim() || null

  const body: TaskPatch = {}
  if (title !== props.task.title) body.title = title
  if (draft.priority !== props.task.priority) body.priority = draft.priority
  if (description !== (props.task.description ?? null)) body.description = description

  if (Object.keys(body).length === 0) {
    cancel()
    return
  }
  if (await patch(body)) cancel()
}

async function remove() {
  busy.value = true
  error.value = null
  try {
    await request<void>(`/tasks/${props.task.id}`, { method: 'DELETE' })
    emit('deleted', props.task.id)
  } catch (e) {
    error.value = toApiError(e)
    mode.value = 'view'
  } finally {
    busy.value = false
  }
}

watch(
  () => draft.title,
  () => {
    titleError.value = undefined
  },
)
</script>

<template>
  <li class="task" :class="{ done: task.done, busy }">
    <template v-if="mode !== 'edit'">
      <div class="row">
        <input
          :id="`done-${task.id}`"
          type="checkbox"
          class="check"
          :checked="task.done"
          :disabled="busy"
          :aria-label="task.done ? 'Отметить невыполненной' : 'Отметить выполненной'"
          @change="toggleDone"
        >
        <div class="body">
          <label :for="`done-${task.id}`" class="title">{{ task.title }}</label>
          <p v-if="task.description" class="description">{{ task.description }}</p>
        </div>
        <span class="priority" :data-p="task.priority" :title="`Приоритет ${task.priority}`">P{{ task.priority }}</span>
        <div v-if="mode === 'view'" class="actions">
          <button class="btn btn-sm" :disabled="busy" @click="startEdit">Изменить</button>
          <button class="btn btn-sm btn-danger" :disabled="busy" @click="mode = 'confirm-delete'">Удалить</button>
        </div>
      </div>
      <div v-if="mode === 'confirm-delete'" class="confirm">
        <span>Удалить задачу?</span>
        <button class="btn btn-sm btn-danger" :disabled="busy" @click="remove">Да, удалить</button>
        <button class="btn btn-sm" :disabled="busy" @click="mode = 'view'">Отмена</button>
      </div>
    </template>

    <form v-else class="edit" novalidate @submit.prevent="save" @keydown.esc="cancel">
      <div class="edit-row">
        <div class="grow">
          <label :for="`title-${task.id}`" class="sr-only">Название</label>
          <input
            :id="`title-${task.id}`"
            v-model="draft.title"
            type="text"
            :class="{ invalid: titleError }"
            :aria-invalid="Boolean(titleError)"
          >
        </div>
        <div>
          <label :for="`prio-${task.id}`" class="sr-only">Приоритет</label>
          <select :id="`prio-${task.id}`" v-model.number="draft.priority">
            <option v-for="p in PRIORITIES" :key="p" :value="p">P{{ p }}</option>
          </select>
        </div>
      </div>
      <p v-if="titleError" class="field-error">{{ titleError }}</p>
      <label :for="`desc-${task.id}`" class="sr-only">Описание</label>
      <textarea :id="`desc-${task.id}`" v-model="draft.description" rows="2" placeholder="Описание (необязательно)" />
      <div class="actions">
        <button class="btn btn-sm btn-primary" type="submit" :disabled="busy">Сохранить</button>
        <button class="btn btn-sm" type="button" :disabled="busy" @click="cancel">Отмена</button>
      </div>
    </form>

    <ErrorBox v-if="error && !titleError" :error="error" class="item-error" />
  </li>
</template>

<style scoped>
.task {
  list-style: none;
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--border);
}

.task:last-child {
  border-bottom: none;
}

.task.busy {
  opacity: 0.7;
}

.row {
  display: flex;
  align-items: flex-start;
  gap: 0.7rem;
}

.check {
  width: 1.1rem;
  height: 1.1rem;
  margin-top: 0.2rem;
  accent-color: var(--accent);
  flex-shrink: 0;
}

.body {
  flex: 1;
  min-width: 0;
}

.title {
  font-weight: 400;
  margin: 0;
  cursor: pointer;
  overflow-wrap: anywhere;
}

.done .title {
  text-decoration: line-through;
  color: var(--muted);
}

.description {
  margin: 0.15rem 0 0;
  color: var(--muted);
  font-size: 0.88rem;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.priority {
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0.1rem 0.4rem;
  border-radius: 4px;
  border: 1px solid var(--border);
  color: var(--muted);
  flex-shrink: 0;
  margin-top: 0.1rem;
}

.priority[data-p='4'],
.priority[data-p='5'] {
  color: var(--danger);
  border-color: var(--danger);
}

.actions {
  display: flex;
  gap: 0.4rem;
  flex-shrink: 0;
}

.confirm {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin: 0.5rem 0 0 1.8rem;
  font-size: 0.9rem;
}

.edit {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.edit-row {
  display: flex;
  gap: 0.5rem;
}

.grow {
  flex: 1;
}

.edit-row select {
  width: auto;
}

.field-error {
  margin: 0;
}

.item-error {
  margin-top: 0.5rem;
}

.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

@media (max-width: 520px) {
  .row {
    flex-wrap: wrap;
  }

  .row .actions {
    width: 100%;
    padding-left: 1.8rem;
  }
}
</style>
