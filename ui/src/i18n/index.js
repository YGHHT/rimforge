import zh from './locales/zh.js'
import en from './locales/en.js'

const messages = { zh, en }

function getNested(obj, path) {
  return path.split('.').reduce((acc, key) => (acc && acc[key] !== undefined ? acc[key] : undefined), obj)
}

function interpolate(str, params) {
  if (!params) return str
  return str.replace(/\{(\w+)\}/g, (_, key) => (params[key] !== undefined ? String(params[key]) : `{${key}}`))
}

export function createI18n(localeRef) {
  function t(key, params) {
    const locale = localeRef.value || 'zh'
    const msg = getNested(messages[locale] || messages.zh, key)
    if (msg === undefined) {
      // fallback to zh
      const fallback = getNested(messages.zh, key)
      return fallback !== undefined ? interpolate(fallback, params) : key
    }
    return typeof msg === 'string' ? interpolate(msg, params) : msg
  }

  return { t, messages }
}

export const availableLocales = [
  { value: 'zh', label: '简体中文' },
  { value: 'en', label: 'English' },
]
