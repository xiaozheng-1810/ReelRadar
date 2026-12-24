<script setup>
defineProps({ label: { type: String, default: '正在加载…' } })
</script>

<template>
  <div class="loading-state">
    <div class="spinner" style="margin:0 auto 12px" />
    <div>{{ label }}</div>
  </div>
</template>
