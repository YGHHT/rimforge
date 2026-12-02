import enUS from './catalogs/en_US.json'
import zhCN from './catalogs/zh_CN.json'
import zhTW from './catalogs/zh_TW.json'
import deDE from './catalogs/de_DE.json'
import esES from './catalogs/es_ES.json'
import frFR from './catalogs/fr_FR.json'
import jaJP from './catalogs/ja_JP.json'
import koKR from './catalogs/ko_KR.json'
import ptBR from './catalogs/pt_BR.json'
import ruRU from './catalogs/ru_RU.json'
import trTR from './catalogs/tr_TR.json'

// 语言包 = 每语种一个扁平 JSON(catalogs/*.json),key 可以是点号 key,也可以是
// 中文原文。扁平存储意味着不做点号嵌套解析:ModsConfig.xml 这类带点的 key 不会
// 被当成路径。新增语种只需加一个 JSON + 这里一行,不再改组件。
const messages = {
  en_US: enUS,
  zh_CN: zhCN,
  zh_TW: zhTW,
  de_DE: deDE,
  es_ES: esES,
  fr_FR: frFR,
  ja_JP: jaJP,
  ko_KR: koKR,
  pt_BR: ptBR,
  ru_RU: ruRU,
  tr_TR: trTR,
}

// zh / en 为旧存档兼容别名
const ALIAS = { zh: 'zh_CN', en: 'en_US' }

const ZH_KEY = /[\u4e00-\u9fff]/
const CJK = /[\u4e00-\u9fff]/

function codeOf(locale) {
  return ALIAS[locale] || locale
}

function lookup(locale, key) {
  if (typeof key !== 'string') return undefined
  const chain = [codeOf(locale), 'en_US', 'zh_CN']
  for (const code of chain) {
    const dict = messages[code]
    if (dict && Object.prototype.hasOwnProperty.call(dict, key)) return dict[key]
  }
  return undefined
}

function interpolate(str, params) {
  if (!params) return str
  return str.replace(/\{(\w+)\}/g, (_, key) => (params[key] !== undefined ? String(params[key]) : `{${key}}`))
}

// 供运行时 DOM 翻译器使用:长词优先只算一次
const ZH_KEYS_DESC = Object.keys(enUS)
  .filter((key) => ZH_KEY.test(key))
  .sort((a, b) => b.length - a.length)
const zhCache = new Map()

// 在 out 里查找 key,要求命中位置前后都不是汉字(中文词边界),
// 否则「已保存」里的「保存」会被单独替换,产出「已Save」这种垃圾。
function replaceBounded(out, key, value) {
  let result = ''
  let i = 0
  let changed = false
  while (i < out.length) {
    const pos = out.indexOf(key, i)
    if (pos < 0) {
      result += out.slice(i)
      break
    }
    const before = pos > 0 ? out[pos - 1] : ''
    const after = out[pos + key.length] || ''
    const leftOk = !before || !CJK.test(before)
    const rightOk = !after || !CJK.test(after)
    if (leftOk && rightOk) {
      result += out.slice(i, pos) + value
      i = pos + key.length
      changed = true
    } else {
      result += out.slice(i, pos + 1)
      i = pos + 1
    }
  }
  return changed ? result : null
}

export function translateZh(text, locale) {
  if (typeof text !== 'string' || !ZH_KEY.test(text)) return text
  const cacheKey = locale + '\u0000' + text
  const cached = zhCache.get(cacheKey)
  if (cached !== undefined) return cached

  const trimmed = text.trim()
  const exact = lookup(locale, trimmed)
  if (exact !== undefined) {
    const result = trimmed === text ? exact : text.replace(trimmed, exact)
    zhCache.set(cacheKey, result)
    return result
  }

  // 混合文本(含动态数字/ID):按词边界逐段替换,长的优先
  let out = text
  for (const key of ZH_KEYS_DESC) {
    if (!out.includes(key)) continue
    const value = lookup(locale, key)
    if (value === undefined || value === key) continue
    const next = replaceBounded(out, key, value)
    if (next !== null) out = next
  }
  if (zhCache.size > 4000) zhCache.clear()
  zhCache.set(cacheKey, out)
  return out
}

function translateFor(locale, key, params) {
  // 中文原文 key:直接查目录,缺失回退 en_US → zh_CN → 原串
  if (typeof key === 'string' && ZH_KEY.test(key)) {
    return interpolate(lookup(locale, key) ?? key, params)
  }
  const hit = lookup(locale, key)
  return hit === undefined ? key : interpolate(hit, params)
}

// store / lib 这类非组件代码拿不到 inject,用模块级共享 t。
// 未绑定前(模块加载期)按 zh_CN 原样返回中文,不会崩。
let sharedLocaleRef = null

export function t(key, params) {
  return translateFor(sharedLocaleRef?.value || 'zh_CN', key, params)
}

export function createI18n(localeRef) {
  sharedLocaleRef = localeRef
  function boundT(key, params) {
    return translateFor(localeRef.value || 'zh_CN', key, params)
  }

  return { t: boundT, messages }
}

// 与 RimSort 语言下拉一致(11 种);value 用 RimSort 原始 code。
export const availableLocales = [
  { value: 'en_US', label: 'English' },
  { value: 'es_ES', label: 'Español' },
  { value: 'fr_FR', label: 'Français' },
  { value: 'de_DE', label: 'Deutsch' },
  { value: 'zh_CN', label: '简体中文' },
  { value: 'ja_JP', label: '日本語' },
  { value: 'ru_RU', label: 'Русский' },
  { value: 'tr_TR', label: 'Türkçe' },
  { value: 'pt_BR', label: 'Português (Brasil)' },
  { value: 'zh_TW', label: '正體中文' },
  { value: 'ko_KR', label: '한국어' },
]

// zh/en 为兼容别名,不列入下拉;白名单用全部 code + 别名。
export const LOCALE_CODES = availableLocales.map((item) => item.value)
