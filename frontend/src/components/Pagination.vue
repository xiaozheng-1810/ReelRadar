<script setup>
import { computed } from 'vue'
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'

const props = defineProps({
  page: { type: Number, default: 1 },
  pages: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  pageSize: { type: Number, default: 20 },
})
const emit = defineEmits(['change'])
const pageNumbers = computed(() => {
  const result = []
  const start = Math.max(1, props.page - 2)
  const end = Math.min(props.pages, props.page + 2)
  for (let value = start; value <= end; value += 1) result.push(value)
  return result
})
</script>

<template>
  <div v-if="pages > 1 || total > 0" class="pagination">
    <span>共 {{ total }} 条 · 每页 {{ pageSize }} 条</span>
    <div class="page-buttons">
      <button class="btn btn-sm" :disabled="page <= 1" @click="emit('change', page - 1)"><ChevronLeft :size="14" /></button>
      <button v-for="item in pageNumbers" :key="item" class="btn btn-sm" :class="{ active: item === page }" @click="emit('change', item)">{{ item }}</button>
      <button class="btn btn-sm" :disabled="page >= pages" @click="emit('change', page + 1)"><ChevronRight :size="14" /></button>
    </div>
  </div>
</template>
