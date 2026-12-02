import { reactive } from 'vue'

// 轻量 toast：无依赖，模块级状态 + 固定容器渲染。交互反馈统一走这里。
export const toasts = reactive([])
const TOAST_LIMIT = 4 // 同屏上限,超出淘汰最旧,防止高频操作刷屏
let seq = 0

function push(item, timeout) {
  // Infinity = 持久提示(外部变化哨兵),不设定时器;其他提示超时淘汰也走 dismiss,
  // 保证 onDismiss 回调(忽略/重扫状态同步)一致触发。
  item._timeout = timeout
  if (Number.isFinite(timeout)) {
    item._timer = setTimeout(() => dismiss(item.id, 'timeout'), timeout)
  }
  toasts.push(item)
  if (toasts.length > TOAST_LIMIT) {
    // 持久提示(如外部变化哨兵)不能被普通提示挤掉:优先淘汰最旧的非持久项
    const victim = toasts.findIndex((entry) => Number.isFinite(entry._timeout))
    const index = victim >= 0 ? victim : 0
    const [extra] = toasts.splice(index, 1)
    clearTimeout(extra._timer)
    extra.onDismiss?.(extra, 'limit')
  }
}

export function toast(message, type = 'info', timeout = 3200) {
  // 回车快速连续切换等场景会瞬间产生完全相同的反馈:并入最后一条并续期,
  // 只叠 ×N 计数,不再逐条堆叠。
  const last = toasts[toasts.length - 1]
  if (last && !last.action && last.message === message && last.type === type) {
    last.count = (last.count || 1) + 1
    last._timeout = timeout
    clearTimeout(last._timer)
    if (Number.isFinite(timeout)) last._timer = setTimeout(() => dismiss(last.id, 'timeout'), timeout)
    return last.id
  }
  const id = ++seq
  push({ id, message, type }, timeout)
  return id
}

export function dismiss(id, reason = 'manual') {
  const index = toasts.findIndex((item) => item.id === id)
  if (index >= 0) {
    const [item] = toasts.splice(index, 1)
    item?.onDismiss?.(item, reason)
  }
}

// 带动作按钮的 toast(如应用成功后的「撤销」);action = { label, run, onDismiss }
// 不参与合并:每条都带独立按钮,并入会让用户找不到撤销入口。
// type 可指定告警色;onDismiss 在关闭(含点主体关闭)时触发,用于同步外部状态。
export function toastAction(message, action, timeout = 6000, type = 'success') {
  const id = ++seq
  push({ id, message, type, action, onDismiss: action?.onDismiss }, timeout)
  return id
}
toast.action = toastAction

toast.success = (message) => toast(message, 'success')
toast.info = (message) => toast(message, 'info')
toast.warning = (message) => toast(message, 'warning', 4200)
toast.error = (message) => toast(message, 'error', 5000)
