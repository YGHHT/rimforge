import { defineStore } from 'pinia'

export const PAGES = [
  { id: 'sorting', label: '排序', group: 'manage' },
  { id: 'inventory', label: '库存', group: 'manage' },
  { id: 'diagnostics', label: '诊断', group: 'maintain' },
  { id: 'tools', label: '工具', group: 'maintain' },
  { id: 'updates', label: '更新', group: 'maintain' },
  { id: 'data', label: '数据', group: 'maintain' },
  { id: 'settings', label: '设置', group: 'maintain' },
]

const FONT_KEY = 'rimforge.fontPx'
const LOCALE_KEY = 'rimforge.locale'

function loadFontPx() {
  try {
    const value = Number(localStorage.getItem(FONT_KEY))
    return value >= 16 && value <= 24 ? value : 18
  } catch {
    return 18
  }
}

function loadLocale() {
  try {
    const value = localStorage.getItem(LOCALE_KEY)
    return value === 'en' || value === 'zh' ? value : 'zh'
  } catch {
    return 'zh'
  }
}

export const useUiStore = defineStore('ui', {
  state: () => ({
    activePage: 'sorting',
    sidebarTab: 'temp',
    settingsTab: 'general',
    selectedModId: null,
    mcpStatus: { enabled: false, port: 18971, running: false },
    fontPx: loadFontPx(),
    locale: loadLocale(),
    paletteOpen: false,
    diffOpen: false,
    issuesOpen: false,
    helpOpen: false,
    rulesOpen: false,
    firstRunOpen: false,
  }),
  getters: {
    navGroups: (state) => {
      const groups = [
        { id: 'manage', label: '管理' },
        { id: 'maintain', label: '维护' },
      ]
      return groups.map((group) => ({
        ...group,
        items: PAGES.filter((page) => page.group === group.id),
      }))
    },
  },
  actions: {
    navigate(pageId) {
      if (PAGES.some((page) => page.id === pageId)) {
        this.activePage = pageId
      }
    },
    locateMod(packageId) {
      this.selectedModId = packageId
      this.navigate('sorting')
    },
    applyFontPx() {
      document.documentElement.style.fontSize = `${this.fontPx}px`
    },
    setFontPx(px) {
      this.fontPx = px
      this.applyFontPx()
      try {
        localStorage.setItem(FONT_KEY, String(px))
      } catch {
        /* 无持久化环境时仅当前会话生效 */
      }
    },
    setLocale(locale) {
      if (locale !== 'zh' && locale !== 'en') return
      this.locale = locale
      try {
        localStorage.setItem(LOCALE_KEY, locale)
      } catch {
        /* 无持久化环境时仅当前会话生效 */
      }
    },
  },
})
