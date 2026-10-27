<template>
  <header class="m-1 flex h-12 shrink-0 items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3">
    <div class="flex items-center gap-1.5">
      <span class="text-sm font-bold"><span class="text-accent-primary">Rim</span>Forge</span>
      <span class="rounded bg-bg-muted px-1 font-mono text-[0.6rem] text-text-subtle">v{{ version }}</span>
    </div>
    <div class="mx-1 h-6 w-px bg-border-base"></div>

    <button
      type="button"
      :title="modStore.isLive ? t('header.envTooltipLive') : t('header.envTooltipDemo')"
      class="flex items-center gap-1.5 rounded-md border border-border-base bg-bg-muted px-2 py-1 text-xs text-text-dim hover:bg-bg-hover hover:text-text-main"
      @click="openEnv"
    >
      <span class="inline-block size-1.5 rounded-full" :class="modStore.isLive ? 'bg-accent-success' : 'bg-accent-warn'"></span>
      {{ envName }}
      <span class="text-[0.6rem] text-text-subtle">▾</span>
    </button>

    <nav class="flex flex-1 items-center justify-center gap-2 overflow-x-auto" aria-label="主导航">
      <div
        v-for="group in ui.navGroups"
        :key="group.id"
        class="flex items-center gap-1 rounded-md border border-border-base bg-bg-muted px-1.5 py-1"
      >
        <span class="px-1 text-[0.6rem] font-bold text-text-disabled">{{ t(`nav.${group.id}`) }}</span>
        <button
          v-for="item in group.items"
          :key="item.id"
          type="button"
          class="rounded-md px-2 py-1 text-xs font-semibold"
          :title="shortcutOf[item.id] ? `快捷键 ${shortcutOf[item.id]}` : t(`nav.${item.id}`)"
          :class="ui.activePage === item.id
            ? 'bg-accent-primary/15 text-accent-primary'
            : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
          @click="ui.navigate(item.id)"
        >
          {{ t(`nav.${item.id}`) }}
        </button>
      </div>
    </nav>

    <button
      type="button"
      class="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-semibold text-text-dim hover:bg-bg-hover hover:text-text-main"
      :title="t('header.helpTooltip')"
      @click="ui.helpOpen = true"
    >
      {{ t('nav.help') }}
      <kbd class="rounded border border-border-base bg-bg-inset px-1 py-0.5 font-mono text-[0.55rem] text-text-subtle">F1</kbd>
    </button>
    <button
      type="button"
      class="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs font-semibold text-text-dim hover:bg-bg-hover hover:text-text-main"
      :title="t('header.commandTooltip')"
      @click="ui.paletteOpen = true"
    >
      {{ t('nav.commandPalette') }}
      <kbd class="rounded border border-border-base bg-bg-inset px-1 py-0.5 font-mono text-[0.55rem] text-text-subtle">Ctrl K</kbd>
    </button>
    <div class="h-6 w-px bg-border-base"></div>

    <!-- MCP 徽标：点击跳 AI 控制台 -->
    <button
      type="button"
      class="flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold"
      :class="mcpRunning ? 'text-accent-success' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
      :title="mcpRunning ? `MCP 服务运行中 :${mcpPort}（点击管理）` : 'MCP 未启动（点击去 AI 控制台）'"
      @click="ui.navigate('ai')"
    >
      <span class="inline-block size-1.5 rounded-full" :class="mcpRunning ? 'bg-accent-success animate-pulse' : 'bg-text-disabled'"></span>
      MCP
    </button>

    <button
      type="button"
      class="rounded-md bg-accent-primary/90 px-2.5 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
      :title="t('nav.launch')"
      @click="launch"
    >
      {{ t('nav.launch') }}
    </button>

    <button
      type="button"
      class="rounded-md px-2 py-1 text-xs font-semibold"
      :class="ui.activePage === 'settings'
        ? 'bg-accent-primary/15 text-accent-primary'
        : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
      @click="ui.navigate('settings')"
    >
      {{ t('nav.settings') }}
    </button>
  </header>
</template>

<script setup>
import { computed, inject, onMounted } from 'vue'
import { useUiStore, PAGES } from '../stores/ui'
import { useModStore } from '../stores/mods'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

onMounted(() => {
  modStore.loadInstances()
  modStore.mcpRefreshStatus()
})

const version = computed(() => modStore.meta?.version || '0.1.0')
const mcpRunning = computed(() => modStore.mcp?.running || ui.mcpStatus?.running || false)
const mcpPort = computed(() => modStore.mcp?.port || 18971)
const envName = computed(
  () => modStore.instances.find((item) => item.id === modStore.activeInstanceId)?.name || t('header.envDefault')
)

const shortcutOf = Object.fromEntries(PAGES.map((page, index) => [page.id, `Ctrl+${index + 1}`]))

function openEnv() {
  ui.settingsTab = 'instances'
  ui.navigate('settings')
}

function launch() {
  void modStore.launchGame()
}
</script>
