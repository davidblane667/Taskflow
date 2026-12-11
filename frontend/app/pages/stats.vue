<script setup lang="ts">
import { ApiError, toApiError } from '~/utils/api-error'
import type { UserStats } from '~/utils/api-types'

useHead({ title: 'Статистика — TaskFlow' })

const { request } = useApi()

const stats = ref<UserStats[]>([])
const loading = ref(true)
const error = ref<ApiError | null>(null)

async function load() {
  loading.value = true
  error.value = null
  try {
    stats.value = await request<UserStats[]>('/users/stats')
  } catch (e) {
    error.value = toApiError(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="card">
    <h1>Статистика пользователей</h1>
    <p class="muted small">Все пользователи сервиса: сколько у каждого задач и сколько из них открыто.</p>

    <ErrorBox :error="error" />
    <p v-if="loading" class="muted">Загрузка…</p>
    <p v-else-if="!error && stats.length === 0" class="muted">Пользователей пока нет.</p>
    <div v-else-if="stats.length" class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Имя</th>
            <th class="num">Всего</th>
            <th class="num">Открытых</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in stats" :key="row.name">
            <td>{{ row.name }}</td>
            <td class="num">{{ row.total }}</td>
            <td class="num">{{ row.open }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<style scoped>
.table-wrap {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th,
td {
  text-align: left;
  padding: 0.5rem 0.4rem;
  border-bottom: 1px solid var(--border);
}

th {
  font-weight: 500;
  color: var(--muted);
  font-size: 0.85rem;
}

.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
</style>
