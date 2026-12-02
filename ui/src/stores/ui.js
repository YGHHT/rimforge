import { defineStore } from 'pinia'
import { TUTORIALS } from '../lib/tutorials'
import { LOCALE_CODES } from '../i18n'

// 兼容旧存档的 zh/en 别名 + 11 个 RimSort code
export const VALID_LOCALES = [...new Set([...LOCALE_CODES, 'zh', 'en'])]

// label 保留中文原串:模块加载期 t 还没绑定 locale,渲染时再翻(见 CommandPalette)
export const PAGES = [
  // 管理 4
  { id: 'workspace', label: '工作台', group: 'manage', icon: 'grid' },
  { id: 'sorting', label: '排序', group: 'manage', icon: 'sort' },
  { id: 'inventory', label: '模组', group: 'manage', icon: 'box' },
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
const DENSITY_KEY = 'rimforge.density'
const SORT_COLS_KEY = 'rimforge.sortCols'

// 窄窗口(150% 缩放 / 小屏)下四栏并排会把启用列表顶出屏幕；
// 工具侧栏改用「列」菜单按需打开，默认让两个列表先占满可用宽度。
const DEFAULT_SORT_COLS = { details: true, inactive: true, active: true, sidebar: false }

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
    return VALID_LOCALES.includes(value) ? value : 'zh_CN'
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

function loadDensity() {
  try {
    const value = localStorage.getItem(DENSITY_KEY)
    return value === 'compact' || value === 'relaxed' ? value : 'standard'
  } catch {
    return 'standard'
  }
}

export const useUiStore = defineStore('ui', {
  state: () => ({
    activePage: 'sorting',
    sidebarTab: 'temp',
    settingsTab: 'general',
    selectedModId: null,
    // 「在列表中定位」请求(IssuesOverlay/DiffOverlay 语义):一次性信号,
    // 排序页选中并滚动到该行后即清——只设 selectedModId 不够,排序页已挂载时
    // 无人监听它,点击会无声落空
    pendingLocate: null,
    // 多目标定位(Harmony 同方法冲突的双方):排序页临时只显示这几条,保证双方同屏
    pendingLocateMany: [],
    fontPx: loadFontPx(),
    locale: loadLocale(),
    theme: loadTheme(),
    density: loadDensity(),
    sortCols: loadSortCols(),
    paletteOpen: false,
    diffOpen: false,
    // DiffOverlay 对比基线:null = 与上次保存;{ kind:'group'|'snapshot', title, ids } = 与分组/快照对比
    diffBaseline: null,
    issuesOpen: false,
    // 导入清单浮层(排序页「导入清单」按钮 / rimforge:// import 深链),只进不出
    importOpen: false,
    importPreset: '',
    helpOpen: false,
    firstRunOpen: false,
    sortConflictOpen: false,
    diagnosticsTab: 'log',
    // 深链机制(§0):navigate(page, {tab, focus}),目标页 takePendingParams 一次性消费
    pendingParams: null,
    // 教程状态机(§14):{ name, step, status: idle|running|paused|waiting, origin }
    tutorial: { name: null, step: 0, status: 'idle', origin: null },
    // 「这是什么」说明模式(与 TourOverlay/HelpOverlay 全局互斥)
    explainMode: false,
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

    // ---- 教程库(§14) ----
    tutorialRecord() {
      try {
        return JSON.parse(localStorage.getItem('rimforge.tutorial.done') || '{}')
      } catch {
        return {}
      }
    },
    tutorialOrigin() {
      try {
        return localStorage.getItem('rimforge.tutorial.origin') || null
      } catch {
        return null
      }
    },
    // 后端 settings.json 兜底:WebView2 profile 被清掉时仍知道教程已完成
    hydrateTutorial(record) {
      if (!record || typeof record !== 'object') return
      try {
        const local = this.tutorialRecord()
        localStorage.setItem(
          'rimforge.tutorial.done',
          JSON.stringify({ ...record, ...local })
        )
      } catch {
        /* ignore */
      }
    },
    hydrateTutorialOrigin(origin) {
      if (!origin) return
      try {
        if (!localStorage.getItem('rimforge.tutorial.origin')) {
          localStorage.setItem('rimforge.tutorial.origin', origin)
        }
      } catch {
        /* ignore */
      }
    },
    startTutorial(name) {
      if (!TUTORIALS[name]) return false
      // 互斥:一次一个;切换静默中断当前,不覆盖完成标记
      this.explainMode = false
      const record = this.tutorialRecord()
      const origin = this.tutorialOrigin()
      let step = 0
      if (name === 'firststeps') {
        // 步骤 0 只在从未选择过来源时出现;重播且已选过 → 从步骤 1
        if (record.firststeps || origin) step = 1
      }
      this.tutorial = { name, step, status: 'running', origin }
      return true
    },
    // 首启触发:路径已接入才弹;FirstRunSetup 打开时不弹
    checkFirstSteps() {
      const record = this.tutorialRecord()
      if (record.firststeps) return false
      if (this.firstRunOpen) return false
      if (this.tutorial.status === 'running') return false
      return this.startTutorial('firststeps')
    },
    setTutorialStep(step) {
      this.tutorial.step = step
    },
    setTutorialStatus(status) {
      this.tutorial.status = status
    },
    setTutorialOrigin(origin) {
      this.tutorial.origin = origin
      try {
        localStorage.setItem('rimforge.tutorial.origin', origin || '')
      } catch {
        /* ignore */
      }
    },
    finishTutorial(mark) {
      const name = this.tutorial.name
      if (name) {
        const record = this.tutorialRecord()
        record[name] = mark // 'done' | 'skipped'
        try {
          localStorage.setItem('rimforge.tutorial.done', JSON.stringify(record))
        } catch {
          /* ignore */
        }
      }
      this.tutorial = { name: null, step: 0, status: 'idle', origin: this.tutorial.origin }
    },
    locateMod(packageId) {
      this.selectedModId = packageId
      this.pendingLocate = packageId
      this.pendingLocateMany = []
      this.navigate('sorting')
    },
    locateMods(packageIds) {
      const ids = [...new Set((packageIds || []).filter(Boolean))]
      if (!ids.length) return
      this.selectedModId = ids[0]
      this.pendingLocate = null
      this.pendingLocateMany = ids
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
    if (!VALID_LOCALES.includes(locale)) return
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
      // 密度三档:紧凑/标准/宽松,由 main.css 里的 .density-* 规则覆盖列表行距
      root.classList.toggle('density-compact', this.density === 'compact')
      root.classList.toggle('density-relaxed', this.density === 'relaxed')
    },
    setDensity(density) {
      if (density !== 'compact' && density !== 'standard' && density !== 'relaxed') return
      this.density = density
      this.applyTheme()
      try {
        localStorage.setItem(DENSITY_KEY, density)
      } catch {
        /* 无持久化环境时仅当前会话生效 */
      }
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
