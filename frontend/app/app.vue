<script setup lang="ts">
const token = useAccessToken()
</script>

<template>
  <div>
    <AppHeader v-if="token" />
    <main class="container">
      <NuxtPage />
    </main>
  </div>
</template>
