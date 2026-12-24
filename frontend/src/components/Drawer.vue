<script setup>
import { onBeforeUnmount, onMounted } from 'vue'
import { X } from 'lucide-vue-next'

const props = defineProps({
  open: Boolean,
  title: { type: String, default: '' },
  subtitle: { type: String, default: '' },
  large: Boolean,
})
const emit = defineEmits(['close'])

function onKeydown(event) {
  if (props.open && event.key === 'Escape') emit('close')
}
onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="drawer-backdrop" @click.self="emit('close')">
      <aside class="drawer" :class="{ 'drawer-lg': large }">
        <div class="drawer-header">
          <div>
            <div class="modal-title">{{ title }}</div>
            <div v-if="subtitle" class="modal-subtitle">{{ subtitle }}</div>
          </div>
          <button class="icon-button" @click="emit('close')"><X :size="20" /></button>
        </div>
        <div class="drawer-body"><slot /></div>
      </aside>
    </div>
  </Teleport>
</template>
