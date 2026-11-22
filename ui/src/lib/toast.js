import { reactive } from 'vue'

// 轻量 toast：无依赖，模块级状态 + 固定容器渲染。交互反馈统一走这里。
export const toasts = reactive([])
const TOAST_LIMIT = 4 // 同屏上限,超出淘汰最旧,防止高频操作刷屏
let seq = 0

function push(item, timeout) {
  toasts.push(item)
  item._timer = setTimeout(() => dismiss(item.id), timeout)
  if (toasts.length > TOAST_LIMIT) toasts.splice(0, toasts.length - TOAST_LIMIT)
}

export function toast(message, type = 'info', timeout = 3200) {
  // 回车快速连续切换等场景会瞬间产生完全相同的反馈:并入最后一条并续期,
  // 只叠 ×N 计数,不再逐条堆叠。
  const last = toasts[toasts.length - 1]
  if (last && !last.action && last.message === message && last.type === type) {
    last.count = (last.count || 1) + 1
    clearTimeout(last._timer)
    last._timer = setTimeout(() => dismiss(last.id), timeout)
    return last.id
  }
  const id = ++seq
  push({ id, message, type }, timeout)
  return id
}

export function dismiss(id) {
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) toasts.splice(index, 1)
}

// 带动作按钮的 toast(如应用成功后的「撤销」);action = { label, run }
// 不参与合并:每条都带独立按钮,并入会让用户找不到撤销入口。
export function toastAction(message, action, timeout = 6000) {
  const id = ++seq
  push({ id, message, type: 'success', action }, timeout)
  return id
}
toast.action = toastAction

toast.success = (message) => toast(message, 'success')
toast.info = (message) => toast(message, 'info')
toast.warning = (message) => toast(message, 'warning', 4200)
toast.error = (message) => toast(message, 'error', 5000)
