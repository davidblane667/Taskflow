<script setup lang="ts">
import type { ApiError } from '~/utils/api-error'

// Единый блок показа ошибки API. message можно переопределить (например, «Неверное имя или пароль»).
const props = defineProps<{ error: ApiError | null; message?: string }>()
</script>

<template>
  <div v-if="props.error" class="error-box" role="alert">
    <p class="error-message">
      <span v-if="props.error.status" class="status">{{ props.error.status }}</span>
      {{ props.message ?? props.error.message }}
    </p>
    <slot />
    <p v-if="props.error.requestId" class="request-id">X-Request-ID: {{ props.error.requestId }}</p>
  </div>
</template>

<style scoped>
.error-box {
  background: var(--danger-bg);
  border: 1px solid var(--danger);
  border-radius: 6px;
  padding: 0.6rem 0.8rem;
  color: var(--danger);
}

.error-message {
  margin: 0;
  font-weight: 500;
}

.status {
  display: inline-block;
  font-size: 0.75rem;
  font-weight: 600;
  padding: 0 0.35rem;
  margin-right: 0.3rem;
  border: 1px solid currentColor;
  border-radius: 4px;
}

.request-id {
  margin: 0.3rem 0 0;
  font: 0.72rem/1.3 ui-monospace, SFMono-Regular, Consolas, monospace;
  color: var(--muted);
  word-break: break-all;
}
</style>
