<script setup>
import { computed, ref, watch } from 'vue'
import { AlertTriangle } from 'lucide-vue-next'

const props = defineProps({
  open: Boolean,
  title: { type: String, default: '确认操作' },
  message: { type: String, default: '' },
  confirmText: { type: String, default: '确认' },
  cancelText: { type: String, default: '取消' },
  danger: Boolean,
  requireText: { type: String, default: '' },
  loading: Boolean,
})
const emit = defineEmits(['confirm', 'cancel'])
const typed = ref('')

watch(() => props.open, (value) => { if (value) typed.value = '' })
const disabled = computed(() => Boolean(props.requireText && typed.value !== props.requireText) || props.loading)

function onKeydown(event) {
  if (!props.open) return
  if (event.key === 'Escape') emit('cancel')
}
if (typeof window !== 'undefined') window.addEventListener('keydown', onKeydown)
</script>

<template>
  <Teleport to="body">
    <div v-if="open" class="modal-backdrop" @click.self="emit('cancel')">
      <div class="modal" role="dialog" aria-modal="true">
        <div class="modal-header">
          <div class="row">
            <div class="empty-icon" style="width:38px;height:38px;margin:0" :style="{ color: danger ? 'var(--danger)' : 'var(--warning)' }">
              <AlertTriangle :size="19" />
            </div>
            <div>
              <div class="modal-title">{{ title }}</div>
              <div v-if="message" class="modal-subtitle" style="margin-top:6px;max-width:480px">{{ message }}</div>
            </div>
          </div>
        </div>
        <div class="modal-body">
          <div v-if="requireText" class="field">
            <label class="label">请输入「{{ requireText }}」确认不可恢复操作</label>
            <input v-model="typed" class="input" :placeholder="`输入 ${requireText}`" />
          </div>
          <slot />
        </div>
        <div class="modal-footer">
          <button class="btn" :disabled="loading" @click="emit('cancel')">{{ cancelText }}</button>
          <button class="btn" :class="danger ? 'btn-danger' : 'btn-primary'" :disabled="disabled" @click="emit('confirm')">
            {{ loading ? '处理中…' : confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>
