const BRIDGE = () => window.pywebview?.api || null

export const hasBridge = () => !!BRIDGE()

async function ready() {
  if (BRIDGE()) return
  // pywebview injects the API object asynchronously
  await new Promise((resolve) => {
    if (window.pywebview?.api) return resolve()
    const timer = setInterval(() => {
      if (window.pywebview?.api) {
        clearInterval(timer)
        resolve()
      }
    }, 100)
    window.addEventListener('rimforge-ready', () => {
      clearInterval(timer)
      resolve()
    }, { once: true })
    setTimeout(() => { clearInterval(timer); resolve() }, 4000)
  })
}

export async function call(method, ...args) {
  await ready()
  const api = BRIDGE()
  if (!api) return { debug: true, ok: false }
  return api[method](...args)
}
