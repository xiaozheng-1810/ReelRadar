<script setup>
import { toasts, dismissToast } from '../toast'
</script>

<template>
  <div class="toast-stack">
    <div v-for="item in toasts" :key="item.id" class="toast" :class="item.type">
      <div class="grow">{{ item.message }}</div>
      <button class="icon-button" style="color:#fff" @click="dismissToast(item.id)">×</button>
    </div>
  </div>
</template>
