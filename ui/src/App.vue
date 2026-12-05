<template>
  <div class="flex h-screen w-full select-none bg-bg-deep p-1 text-text-main">
    <AppSidebar />
    <div class="ml-1 flex min-w-0 flex-1 flex-col">
      <AppHeader />
      <main class="mt-1 flex min-h-0 flex-1">
        <component :is="activePageComponent" :key="ui.activePage" class="min-w-0 flex-1" />
      </main>
      <AppFooter class="mt-1" />
    </div>
    <AppToasts />
    <TourOverlay />
    <CommandPalette v-model:open="ui.paletteOpen" />
    <DiffOverlay v-model:open="ui.diffOpen" />
    <ImportOrderOverlay v-if="ui.importOpen" :preset="ui.importPreset" @close="ui.importOpen = false" />
    <IssuesOverlay v-model:open="ui.issuesOpen" />
    <HelpOverlay v-model:open="ui.helpOpen" />
    <FirstRunSetup v-model:open="ui.firstRunOpen" />
    <ConflictResolver />
    <AppConfirm />
    <AppContextMenu />
  </div>
</template>

<script setup>
import { inject, computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useUiStore, PAGES, VALID_LOCALES } from './stores/ui'
import { useModStore } from './stores/mods'
import { toast } from './lib/toast'
import AppHeader from './components/AppHeader.vue'
import AppSidebar from './components/AppSidebar.vue'
import AppFooter from './components/AppFooter.vue'
import AppToasts from './components/AppToasts.vue'
import AppConfirm from './components/AppConfirm.vue'
import AppContextMenu from './components/AppContextMenu.vue'
import CommandPalette from './components/CommandPalette.vue'
import DiffOverlay from './components/DiffOverlay.vue'
import ImportOrderOverlay from './components/ImportOrderOverlay.vue'
import IssuesOverlay from './components/IssuesOverlay.vue'
import HelpOverlay from './components/HelpOverlay.vue'
import FirstRunSetup from './components/FirstRunSetup.vue'
import TourOverlay from './components/TourOverlay.vue'
import SortingPage from './pages/SortingPage.vue'
import InventoryPage from './pages/InventoryPage.vue'
import DiagnosticsPage from './pages/DiagnosticsPage.vue'
import UpdatesPage from './pages/UpdatesPage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import WorkspacePage from './pages/WorkspacePage.vue'
import FileSearchPage from './pages/FileSearchPage.vue'
import SupplementPage from './pages/SupplementPage.vue'
import TexturePage from './pages/TexturePage.vue'
import GuidePage from './pages/GuidePage.vue'
import ConflictResolver from './components/ConflictResolver.vue'

const ui = useUiStore()
const modStore = useModStore()

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

// 11 页终态(16→11 折叠,docs/pages-spec.md §16):残留/传输/快照/数据/工具 独立页取消
const PAGE_COMPONENTS = {
  workspace: WorkspacePage,
  sorting: SortingPage,
  inventory: InventoryPage,
  diagnostics: DiagnosticsPage,
  updates: UpdatesPage,
  supplement: SupplementPage,
  texture: TexturePage,
  filesearch: FileSearchPage,
  settings: SettingsPage,
  guide: GuidePage,
}

const activePageComponent = computed(() => PAGE_COMPONENTS[ui.activePage] || SortingPage)

function onExplainKeydown(event) {
  if (event.key === 'Escape' && ui.explainMode) {
    ui.explainMode = false
  }
}

function onExplainClick(event) {
  if (!ui.explainMode) return
  const target = event.target.closest('[data-explanation]')
  if (!target) return
  event.preventDefault()
  event.stopImmediatePropagation()
  // 解释浮泡:随元素定位,点别处继续;全局一次一个(直接覆盖)
  document.getElementById('explain-bubble')?.remove()
  const rect = target.getBoundingClientRect()
  const bubble = document.createElement('div')
  bubble.id = 'explain-bubble'
  bubble.textContent = target.getAttribute('data-explanation') || t('(无说明)')
  bubble.style.cssText = `position:fixed;z-index:70;max-width:320px;left:${Math.max(8, Math.min(rect.left, window.innerWidth - 340))}px;top:${Math.min(rect.bottom + 6, window.innerHeight - 90)}px;background:#1f2937;color:#e5e7eb;border:1px solid #4b5563;border-radius:6px;padding:8px 10px;font-size:12px;line-height:1.4;box-shadow:0 8px 20px rgba(0,0,0,.4)`
  document.body.appendChild(bubble)
}

function onKeydown(event) {
  if (event.key === 'F1') {
    event.preventDefault()
    ui.helpOpen = !ui.helpOpen
    return
  }
  const ctrl = event.ctrlKey || event.metaKey
  if (!ctrl || event.altKey) return
  // Shift 组合(Ctrl+Shift+K/S…)留给人家的习惯,不触发命令面板/保存
  if (event.key.toLowerCase() === 'k' && !event.shiftKey) {
    event.preventDefault()
    ui.paletteOpen = !ui.paletteOpen
    return
  }
  if (event.key.toLowerCase() === 's' && !event.shiftKey) {
    event.preventDefault()
    if (ui.activePage === 'sorting') void modStore.applySort()
    return
  }
  if (event.key.toLowerCase() === 'z') {
    if (ui.activePage !== 'sorting') return
    event.preventDefault()
    if (event.shiftKey) modStore.redo()
    else modStore.undo()
    return
  }
  if (event.key.toLowerCase() === 'y') {
    if (ui.activePage !== 'sorting') return
    event.preventDefault()
    modStore.redo()
    return
  }
  if (event.key.toLowerCase() === 'd') {
    if (ui.activePage !== 'sorting') return
    event.preventDefault()
    ui.diffBaseline = null
    ui.diffOpen = true
    return
  }
  const index = Number(event.key)
  if (index >= 1 && index <= PAGES.length) {
    event.preventDefault()
    ui.navigate(PAGES[index - 1].id)
  }
}

let watchTimer = null
let deeplinkTimer = null

onMounted(async () => {
  ui.applyFontPx()
  ui.applyTheme()
  window.addEventListener('keydown', onKeydown)
  // 外部改动哨兵：ModsConfig / Saves / Mods / Workshop 的 mtime 变化只提示，不强制重载。
  watchTimer = setInterval(() => void modStore.pollWatch(), 3000)
  // deeplink 协作(SJMCL 语义):导入分享码 / 页面跳转,轮询消费 rimforge:// 转发
  deeplinkTimer = setInterval(async () => {
    const res = await modStore.pollDeeplink()
    const parsed = res?.parsed
    if (!parsed?.action) return
    if (parsed.action === 'import' && parsed.code) {
      // 分享码落回排序页的导入浮层,预填并自动对比(只进不出)
      ui.importPreset = parsed.code
      ui.importOpen = true
    } else if (parsed.action === 'page' && parsed.page) {
      ui.navigate(parsed.page)
    }
  }, 3000)
  // 设置持久化：本地 localStorage 立即生效，后端 settings.json 负责跨重装保持。
  await modStore.loadSettings()
  const saved = Number(modStore.settings?.font_px)
  if (saved >= 16 && saved <= 24 && saved !== ui.fontPx) ui.setFontPx(saved)
  const savedLocale = modStore.settings?.locale
  if (savedLocale && VALID_LOCALES.includes(savedLocale)) ui.setLocale(savedLocale)
  const savedTheme = modStore.settings?.theme
  if (savedTheme === 'dark' || savedTheme === 'light' || savedTheme === 'cyber') ui.setTheme(savedTheme)
  // WebView2 profile 被清掉时，从 settings.json 恢复教程完成标记（避免每次启动重弹）
  ui.hydrateTutorial(modStore.settings?.tutorial_done)
  ui.hydrateTutorialOrigin(modStore.settings?.tutorial_origin)
  // 首次安装：未检测到游戏时自动弹出路径配置（主页）
  await modStore.loadMeta()
  // 启动自动检查应用更新（设置里可关）：有新版给一条可点提示，不打断首启流程
  if (modStore.settings?.auto_update_check !== false) {
    setTimeout(async () => {
      const info = await modStore.checkAppUpdate()
      if (!info?.ok || !info.is_newer) return
      toast.action(
        t('发现新版本 v{n0}，可在 设置 → 关于 中更新', { n0: info.latest }),
        {
          label: t('查看'),
          run: () => {
            ui.navigate('settings')
            ui.settingsTab = 'about'
          },
        },
        8000,
        'info',
      )
    }, 4000)
  }
  if (modStore.isLive) {
    // 路径已接入 → 首启无记录则弹 firststeps(§14 触发链)
    setTimeout(() => ui.checkFirstSteps(), 600)
  } else if (!modStore.isScanning) {
    // 延迟一帧，确保 SortingPage 的 loadWorkspace 已触发
    setTimeout(() => {
      if (!modStore.isLive && !modStore.isScanning) ui.firstRunOpen = true
    }, 300)
  }
  // FirstRunSetup 成功关闭的瞬间 → 立即 checkFirstSteps(§14:第一晚就有引导,不用重启)
  watch(
    () => ui.firstRunOpen,
    (open, previous) => {
      if (previous && !open && modStore.isLive) setTimeout(() => ui.checkFirstSteps(), 400)
    }
  )
  // 「这是什么」:Esc 退出;捕获点击解释 data-explanation 控件
  window.addEventListener('keydown', onExplainKeydown, true)
  window.addEventListener('click', onExplainClick, true)
})

watch(
  () => ui.fontPx,
  (px) => {
    void modStore.saveSetting('font_px', px)
  }
)

watch(
  () => ui.theme,
  (theme) => {
    void modStore.saveSetting('theme', theme)
  }
)

// 教程完成/跳过状态写回后端 settings.json；即使 WebView2 profile 被清也能恢复
watch(
  () => ui.tutorial.status,
  (status) => {
    if (status !== 'idle') return
    const record = ui.tutorialRecord()
    if (JSON.stringify(record) === JSON.stringify(modStore.settings?.tutorial_done || {})) return
    void modStore.saveSetting('tutorial_done', record)
  }
)
watch(
  () => ui.tutorial.origin,
  (origin) => {
    if (!origin || origin === modStore.settings?.tutorial_origin) return
    void modStore.saveSetting('tutorial_origin', origin)
  }
)

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('keydown', onExplainKeydown, true)
  window.removeEventListener('click', onExplainClick, true)
  if (watchTimer) clearInterval(watchTimer)
  if (deeplinkTimer) clearInterval(deeplinkTimer)
})
</script>
