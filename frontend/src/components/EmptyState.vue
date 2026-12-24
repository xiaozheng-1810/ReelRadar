<script setup>
defineProps({ title: { type: String, default: '暂无数据' }, message: { type: String, default: '' } })
</script>

<template>
  <div class="empty-state">
    <div class="empty-icon"><slot name="icon">◎</slot></div>
    <div class="empty-title">{{ title }}</div>
    <p v-if="message">{{ message }}</p>
    <slot />
  </div>
</template>
