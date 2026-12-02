// 运行时 DOM 翻译器:Vue 渲染后扫描文本节点与常见属性,按 zhMap 翻译中文。
// 兜底那些没包 t() 的硬编码中文,零源码语法风险。
import { translateZh } from '../i18n/index.js'

const ATTRS = ['title', 'placeholder', 'aria-label', 'alt']
// 原文缓存:WeakMap<node, {text?, attrs?}> —— Vue 复用 DOM 节点时不会重复翻译
const origText = new WeakMap()
const origAttr = new WeakMap()

let currentLocale = 'zh_CN'
let observer = null
let scheduled = false

function isZhLocale(locale) {
  return locale === 'zh_CN' || locale === 'zh' || locale === 'zh_TW'
}

function walk(root) {
  const tree = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT)
  let node
  while ((node = tree.nextNode())) {
    if (node.nodeType === Node.TEXT_NODE) {
      const raw = node.nodeValue || ''
      if (!/[\u4e00-\u9fff]/.test(raw)) continue
      // 跳过 script/style 内容
      const tag = node.parentElement?.tagName
      if (tag === 'SCRIPT' || tag === 'STYLE') continue
      if (!origText.has(node)) origText.set(node, raw)
      const source = origText.get(node)
      node.nodeValue = isZhLocale(currentLocale) ? source : translateZh(source, currentLocale)
    } else {
      const el = node
      for (const attr of ATTRS) {
        if (!el.hasAttribute(attr)) continue
        const raw = el.getAttribute(attr)
        if (!raw || !/[\u4e00-\u9fff]/.test(raw)) continue
        let store = origAttr.get(el)
        if (!store) { store = {}; origAttr.set(el, store) }
        if (store[attr] === undefined) store[attr] = raw
        const source = store[attr]
        const next = isZhLocale(currentLocale) ? source : translateZh(source, currentLocale)
        if (next !== el.getAttribute(attr)) el.setAttribute(attr, next)
      }
    }
  }
}

function flush() {
  scheduled = false
  if (!document?.body) return
  walk(document.body)
}

function schedule() {
  if (scheduled) return
  scheduled = true
  requestAnimationFrame(flush)
}

export function startDomTranslator(localeRef) {
  currentLocale = localeRef.value || 'zh_CN'
  flush()
  if (typeof MutationObserver !== 'undefined') {
    observer = new MutationObserver(schedule)
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
      attributes: true,
      attributeFilter: ATTRS,
    })
  }
  return () => observer?.disconnect()
}

// 语言切换时调用:恢复原文并重新翻译
export function refreshDomTranslator(locale) {
  currentLocale = locale || 'zh_CN'
  // 恢复所有已缓存节点到中文原文,再整体重翻
  // WeakMap 不可迭代,靠全树 walk 时读缓存实现(已存原文)
  schedule()
}
