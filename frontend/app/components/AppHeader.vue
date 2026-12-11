<script setup lang="ts">
const { user, logout } = useApi()
const leaving = ref(false)

async function onLogout() {
  leaving.value = true
  try {
    await logout()
  } finally {
    leaving.value = false
  }
}
</script>

<template>
  <header class="header">
    <div class="container inner">
      <NuxtLink to="/" class="brand">TaskFlow</NuxtLink>
      <nav class="nav">
        <NuxtLink to="/">Задачи</NuxtLink>
        <NuxtLink to="/stats">Статистика</NuxtLink>
      </nav>
      <div class="user">
        <span class="name" :title="user?.name">{{ user?.name }}</span>
        <button class="btn btn-sm" :disabled="leaving" @click="onLogout">Выйти</button>
      </div>
    </div>
  </header>
</template>

<style scoped>
.header {
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}

.inner {
  display: flex;
  align-items: center;
  gap: 1.25rem;
  padding-top: 0.6rem;
  padding-bottom: 0.6rem;
}

.brand {
  font-weight: 700;
  color: var(--text);
  text-decoration: none;
}

.nav {
  display: flex;
  gap: 0.9rem;
}

.nav a {
  color: var(--muted);
  text-decoration: none;
}

.nav a.router-link-exact-active {
  color: var(--text);
  font-weight: 500;
}

.user {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 0.6rem;
  min-width: 0;
}

.name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 12rem;
}

@media (max-width: 480px) {
  .inner {
    gap: 0.75rem;
  }

  .name {
    max-width: 6rem;
  }
}
</style>
