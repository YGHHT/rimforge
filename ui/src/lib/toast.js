import { reactive } from 'vue'

// 轻量 toast：无依赖，模块级状态 + 固定容器渲染。交互反馈统一走这里。
export const toasts = reactive([])
let seq = 0

export function toast(message, type = 'info', timeout = 3200) {
  const id = ++seq
  toasts.push({ id, message, type })
  setTimeout(() => dismiss(id), timeout)
  return id
}

export function dismiss(id) {
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

// 带动作按钮的 toast(如应用成功后的「撤销」);action = { label, run }
export function toastAction(message, action, timeout = 6000) {
  const id = ++seq
  toasts.push({ id, message, type: 'success', action })
  setTimeout(() => dismiss(id), timeout)
  return id
}
toast.action = toastAction

toast.success = (message) => toast(message, 'success')
toast.info = (message) => toast(message, 'info')
toast.warning = (message) => toast(message, 'warning', 4200)
toast.error = (message) => toast(message, 'error', 5000)
