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
    <CommandPalette v-model:open="ui.paletteOpen" />
    <DiffOverlay v-model:open="ui.diffOpen" />
    <IssuesOverlay v-model:open="ui.issuesOpen" />
    <HelpOverlay v-model:open="ui.helpOpen" />
    <RulesOverlay v-model:open="ui.rulesOpen" />
    <FirstRunSetup v-model:open="ui.firstRunOpen" />
    <ConflictResolver />
    <AppConfirm />
    <AppContextMenu />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useUiStore, PAGES } from './stores/ui'
import { useModStore } from './stores/mods'
import AppHeader from './components/AppHeader.vue'
import AppSidebar from './components/AppSidebar.vue'
import AppFooter from './components/AppFooter.vue'
import AppToasts from './components/AppToasts.vue'
import AppConfirm from './components/AppConfirm.vue'
import AppContextMenu from './components/AppContextMenu.vue'
import CommandPalette from './components/CommandPalette.vue'
import DiffOverlay from './components/DiffOverlay.vue'
import IssuesOverlay from './components/IssuesOverlay.vue'
import HelpOverlay from './components/HelpOverlay.vue'
import RulesOverlay from './components/RulesOverlay.vue'
import FirstRunSetup from './components/FirstRunSetup.vue'
import SortingPage from './pages/SortingPage.vue'
import InventoryPage from './pages/InventoryPage.vue'
import DiagnosticsPage from './pages/DiagnosticsPage.vue'
import UpdatesPage from './pages/UpdatesPage.vue'
import DataPage from './pages/DataPage.vue'
import SettingsPage from './pages/SettingsPage.vue'
import RulesPage from './pages/RulesPage.vue'
import WorkspacePage from './pages/WorkspacePage.vue'
import FileSearchPage from './pages/FileSearchPage.vue'
import ResiduePage from './pages/ResiduePage.vue'
import SupplementPage from './pages/SupplementPage.vue'
import TexturePage from './pages/TexturePage.vue'
import TransferPage from './pages/TransferPage.vue'
import GuidePage from './pages/GuidePage.vue'
import ConflictResolver from './components/ConflictResolver.vue'

const ui = useUiStore()
const modStore = useModStore()

const PAGE_COMPONENTS = {
  workspace: WorkspacePage,
  sorting: SortingPage,
  inventory: InventoryPage,
  rules: RulesPage,
  diagnostics: DiagnosticsPage,
  updates: UpdatesPage,
  supplement: SupplementPage,
  residue: ResiduePage,
  texture: TexturePage,
  transfer: TransferPage,
  filesearch: FileSearchPage,
  data: DataPage,
  settings: SettingsPage,
  guide: GuidePage,
}

const activePageComponent = computed(() => PAGE_COMPONENTS[ui.activePage] || SortingPage)

function onKeydown(event) {
  if (event.key === 'F1') {
    event.preventDefault()
    ui.helpOpen = !ui.helpOpen
    return
  }
  const ctrl = event.ctrlKey || event.metaKey
  if (!ctrl) return
  if (event.key.toLowerCase() === 'k') {
    event.preventDefault()
    ui.paletteOpen = !ui.paletteOpen
    return
  }
  if (event.key.toLowerCase() === 's') {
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
    ui.diffOpen = true
    return
  }
  const index = Number(event.key)
  if (index >= 1 && index <= PAGES.length) {
    event.preventDefault()
    ui.navigate(PAGES[index - 1].id)
  }
}

onMounted(() => {
  ui.applyFontPx()
  ui.applyTheme()
  window.addEventListener('keydown', onKeydown)
  // 设置持久化：本地 localStorage 立即生效，后端 settings.json 负责跨重装保持。
  modStore.loadSettings().then(() => {
    const saved = Number(modStore.settings?.font_px)
    if (saved >= 16 && saved <= 24 && saved !== ui.fontPx) ui.setFontPx(saved)
    const savedLocale = modStore.settings?.locale
    if (savedLocale === 'zh' || savedLocale === 'en') ui.setLocale(savedLocale)
    const savedTheme = modStore.settings?.theme
    if (savedTheme === 'dark' || savedTheme === 'light' || savedTheme === 'cyber') ui.setTheme(savedTheme)
  })
  // 首次安装：未检测到游戏时自动弹出路径配置（主页）
  modStore.loadMeta().then(() => {
    if (!modStore.isLive && !modStore.isScanning) {
      // 延迟一帧，确保 SortingPage 的 loadWorkspace 已触发
      setTimeout(() => {
        if (!modStore.isLive && !modStore.isScanning) ui.firstRunOpen = true
      }, 300)
    }
  })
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

onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>
