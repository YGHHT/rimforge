const BRIDGE = () => window.pywebview?.api || null

export const hasBridge = () => !!BRIDGE()

// pywebview 先注入 api 对象、后逐个挂载方法:对象存在 ≠ 可调用。
// 用 get_meta 当哨兵,方法真正就位才算 ready(否则启动链所有调用同时 TypeError)。
const isBridgeReady = () => typeof window.pywebview?.api?.get_meta === 'function'

async function ready() {
  if (isBridgeReady()) return
  await new Promise((resolve) => {
    const timer = setInterval(() => {
      if (isBridgeReady()) {
        cleanup()
        resolve()
      }
    }, 100)
    // rimforge-ready 事件只作加速:事件到了但方法未挂载时继续等轮询
    const onReady = () => {
      if (isBridgeReady()) {
        cleanup()
        resolve()
      }
    }
    const cleanup = () => {
      clearInterval(timer)
      window.removeEventListener('rimforge-ready', onReady)
    }
    window.addEventListener('rimforge-ready', onReady)
    setTimeout(() => {
      cleanup()
      resolve()
    }, 5000)
  })
}

export async function call(method, ...args) {
  await ready()
  const api = BRIDGE()
  if (!api) return { debug: true, ok: false }
  // 罕见竞态兜底:超时后方法仍未挂载,软失败而不是整条启动链崩溃
  if (typeof api[method] !== 'function') return { ok: false }
  return api[method](...args)
}
