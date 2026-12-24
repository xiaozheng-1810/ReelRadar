<script setup>
import { computed } from 'vue'
import { statusMeta } from '../format'

const props = defineProps({ status: { type: String, default: '' } })
const meta = computed(() => statusMeta(props.status))
</script>

<template>
  <span class="pill" :class="meta[1]"><span class="dot" />{{ meta[0] }}</span>
</template>
