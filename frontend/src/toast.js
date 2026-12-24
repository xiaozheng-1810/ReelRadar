import { reactive } from 'vue'

export const toasts = reactive([])
let nextId = 1

export function toast(message, type = 'info', duration = 3600) {
  const id = nextId++
  toasts.push({ id, message, type })
  if (duration > 0) window.setTimeout(() => dismissToast(id), duration)
  return id
}

export function dismissToast(id) {
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

export function success(message) { return toast(message, 'success') }
export function error(message) { return toast(message, 'error', 5000) }
export function warning(message) { return toast(message, 'warning', 4500) }
export function info(message) { return toast(message, 'info') }
