import { defineStore } from 'pinia'

export const PAGES = [
  // 管理
  { id: 'workspace', label: '工作台', group: 'manage', icon: 'grid' },
  { id: 'sorting', label: '排序', group: 'manage', icon: 'sort' },
  { id: 'inventory', label: '模组', group: 'manage', icon: 'box' },
  { id: 'rules', label: '规则', group: 'manage', icon: 'scale' },
  // 维护
  { id: 'diagnostics', label: '诊断', group: 'maintain', icon: 'activity' },
  { id: 'updates', label: '更新', group: 'maintain', icon: 'refresh' },
  { id: 'supplement', label: '补全', group: 'maintain', icon: 'plug' },
  { id: 'residue', label: '残留清理', group: 'maintain', icon: 'trash' },
  { id: 'texture', label: '贴图优化', group: 'maintain', icon: 'image' },
  // 数据
  { id: 'transfer', label: '传输', group: 'data', icon: 'arrows' },
  { id: 'filesearch', label: '文件搜索', group: 'data', icon: 'search' },
  { id: 'data', label: '数据', group: 'data', icon: 'database' },
  // 系统
  { id: 'tools', label: '工具', group: 'system', icon: 'wrench' },
  { id: 'settings', label: '设置', group: 'system', icon: 'settings' },
  { id: 'guide', label: '引导', group: 'system', icon: 'compass' },
]

export const PAGE_GROUPS = [
  { id: 'manage', label: '管理' },
  { id: 'maintain', label: '维护' },
  { id: 'data', label: '数据' },
  { id: 'system', label: '系统' },
]

const FONT_KEY = 'rimforge.fontPx'
const LOCALE_KEY = 'rimforge.locale'
const THEME_KEY = 'rimforge.theme'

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

function loadTheme() {
  try {
    const value = localStorage.getItem(THEME_KEY)
    return value === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

export const useUiStore = defineStore('ui', {
  state: () => ({
    activePage: 'sorting',
    sidebarTab: 'temp',
    settingsTab: 'general',
    selectedModId: null,
    fontPx: loadFontPx(),
    locale: loadLocale(),
    theme: loadTheme(),
    paletteOpen: false,
    diffOpen: false,
    issuesOpen: false,
    helpOpen: false,
    rulesOpen: false,
    firstRunOpen: false,
    sortConflictOpen: false,
    diagnosticsTab: 'log',
  }),
  getters: {
    navGroups: (state) => {
      const groups = [
        { id: 'manage', label: '管理' },
        { id: 'maintain', label: '维护' },
        { id: 'data', label: '数据' },
        { id: 'system', label: '系统' },
      ]
      return groups
        .map((group) => ({
          ...group,
          items: PAGES.filter((page) => page.group === group.id),
        }))
        .filter((group) => group.items.length)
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
    applyTheme() {
      document.documentElement.classList.toggle('light', this.theme === 'light')
    },
    setTheme(theme) {
      if (theme !== 'dark' && theme !== 'light') return
      this.theme = theme
      this.applyTheme()
      try {
        localStorage.setItem(THEME_KEY, theme)
      } catch {
        /* 无持久化环境时仅当前会话生效 */
      }
    },
  },
})
