import { defineStore } from 'pinia'

export const PAGES = [
  // 管理 4
  { id: 'workspace', label: '工作台', group: 'manage', icon: 'grid' },
  { id: 'sorting', label: '排序', group: 'manage', icon: 'sort' },
  { id: 'inventory', label: '模组', group: 'manage', icon: 'box' },
  { id: 'rules', label: '规则', group: 'manage', icon: 'scale' },
  // 维护 3
  { id: 'diagnostics', label: '诊断', group: 'maintain', icon: 'activity' },
  { id: 'updates', label: '更新', group: 'maintain', icon: 'refresh' },
  { id: 'supplement', label: '补全', group: 'maintain', icon: 'plug' },
  // 实用 2
  { id: 'texture', label: '贴图优化', group: 'utility', icon: 'image' },
  { id: 'filesearch', label: '文件搜索', group: 'utility', icon: 'search' },
  // 系统 2
  { id: 'settings', label: '设置', group: 'system', icon: 'settings' },
  { id: 'guide', label: '引导', group: 'system', icon: 'compass' },
]

export const PAGE_GROUPS = [
  { id: 'manage', label: '管理' },
  { id: 'maintain', label: '维护' },
  { id: 'utility', label: '实用' },
  { id: 'system', label: '系统' },
]

const FONT_KEY = 'rimforge.fontPx'
const LOCALE_KEY = 'rimforge.locale'
const THEME_KEY = 'rimforge.theme'
const SORT_COLS_KEY = 'rimforge.sortCols'

const DEFAULT_SORT_COLS = { details: true, inactive: true, active: true, sidebar: true }

function loadSortCols() {
  try {
    const raw = JSON.parse(localStorage.getItem(SORT_COLS_KEY) || '{}')
    return { ...DEFAULT_SORT_COLS, ...raw, active: true }
  } catch {
    return { ...DEFAULT_SORT_COLS }
  }
}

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
    return value === 'light' || value === 'cyber' ? value : 'dark'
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
    sortCols: loadSortCols(),
    paletteOpen: false,
    diffOpen: false,
    issuesOpen: false,
    helpOpen: false,
    rulesOpen: false,
    firstRunOpen: false,
    sortConflictOpen: false,
    diagnosticsTab: 'log',
    // 深链机制(§0):navigate(page, {tab, focus}),目标页 takePendingParams 一次性消费
    pendingParams: null,
    // toast 撤销用计划计数缓存(工作台 AI 卡与排序页横幅共用拉取)
    pendingPlanCount: 0,
  }),
  getters: {
    navGroups: () => {
      return PAGE_GROUPS
        .map((group) => ({
          ...group,
          items: PAGES.filter((page) => page.group === group.id),
        }))
        .filter((group) => group.items.length)
    },
  },
  actions: {
    navigate(pageId, params) {
      if (PAGES.some((page) => page.id === pageId)) {
        this.activePage = pageId
        // 先切页后传参:params 一次性消费,目标页读完即清(§0 深链三约束)
        this.pendingParams = params ? { tab: params.tab, focus: params.focus } : null
      }
    },
    takePendingParams() {
      const params = this.pendingParams
      this.pendingParams = null
      return params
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
      const root = document.documentElement
      root.classList.toggle('light', this.theme === 'light')
      root.classList.toggle('cyber', this.theme === 'cyber')
    },
    setSortCol(key, value) {
      if (!(key in this.sortCols) || key === 'active') return
      this.sortCols[key] = !!value
      try {
        localStorage.setItem(SORT_COLS_KEY, JSON.stringify(this.sortCols))
      } catch {
        /* 无持久化环境时仅当前会话生效 */
      }
    },
    setTheme(theme) {
      if (theme !== 'dark' && theme !== 'light' && theme !== 'cyber') return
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
