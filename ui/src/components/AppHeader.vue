<template>
  <header class="flex h-12 shrink-0 items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3">
    <!-- 当前页面 -->
    <div class="flex min-w-0 items-center gap-2">
      <AppIcon :name="activeIcon" :size="15" class="text-accent-primary" />
      <h1 class="truncate text-sm font-bold">{{ t(`nav.${ui.activePage}`) }}</h1>
      <span
        v-if="modStore.settings?.debug"
        class="shrink-0 rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn"
      >{{ t('common.debug') }}</span>
      <span
        v-else-if="!modStore.isLive"
        class="shrink-0 rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn"
      >{{ t('common.noGame') }}</span>
    </div>

    <div class="flex-1"></div>

    <!-- 全局操作 -->
    <button
      type="button"
      class="flex items-center gap-1.5 rounded-md border border-border-base bg-bg-muted px-2.5 py-1.5 text-xs text-text-subtle hover:border-border-strong hover:text-text-dim"
      :title="t('header.commandTooltip')"
      @click="ui.paletteOpen = true"
    >
      <AppIcon name="search" :size="13" />
      <span>{{ t('nav.commandPalette') }}</span>
      <kbd class="rounded border border-border-base bg-bg-inset px-1 py-0.5 font-mono text-[0.55rem]">Ctrl K</kbd>
    </button>

    <button
      type="button"
      class="flex items-center gap-1.5 rounded-md bg-accent-primary px-2.5 py-1.5 text-xs font-bold text-on-accent-primary hover:opacity-90"
      :title="t('nav.launch')"
      @click="launch"
    >
      <AppIcon name="play" :size="12" />
      {{ t('nav.launch') }}
    </button>
  </header>
</template>

<script setup>
import { computed, inject } from 'vue'
import { useUiStore, PAGES } from '../stores/ui'
import { useModStore } from '../stores/mods'
import AppIcon from './AppIcon.vue'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

const activeIcon = computed(() => PAGES.find((page) => page.id === ui.activePage)?.icon || 'grid')

function launch() {
  void modStore.launchGame()
}
</script>
