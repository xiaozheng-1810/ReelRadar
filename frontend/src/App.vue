<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppLayout from './components/AppLayout.vue'
import ToastHub from './components/ToastHub.vue'

const route = useRoute()
const router = useRouter()
const isPublic = computed(() => Boolean(route.meta.public))
const appReady = ref(false)

onMounted(async () => {
  await router.isReady()
  appReady.value = true
})

window.addEventListener('cmm:unauthorized', () => {
  if (!isPublic.value) router.push({ path: '/login', query: { redirect: route.fullPath } })
})
</script>

<template>
  <ToastHub />
  <template v-if="appReady">
    <AppLayout v-if="!isPublic">
      <router-view />
    </AppLayout>
    <router-view v-else />
  </template>
</template>
