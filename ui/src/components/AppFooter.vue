<template>
  <footer class="m-1 flex h-7 shrink-0 items-center gap-4 rounded-md border border-border-base bg-bg-surface px-3 text-[0.65rem] text-text-dim">
    <span>{{ t('footer.taskQueue') }} · {{ t('common.idle') }}</span>
    <button type="button" class="hover:text-text-main" @click="ui.navigate('sorting')">
      {{ modStore.isScanning ? t('common.scanning') : t('footer.scanReady') }}
    </button>
    <span>{{ t('footer.gameNotRunning') }}</span>

    <button
      type="button"
      class="ml-auto flex items-center gap-1 hover:text-text-main"
      title="打开 MCP 设置"
      @click="openMcp"
    >
      <span class="inline-block size-2 rounded-full" :class="ui.mcpStatus.running ? 'bg-accent-success' : 'bg-text-disabled'"></span>
      MCP {{ ui.mcpStatus.running ? `127.0.0.1:${ui.mcpStatus.port}` : t('footer.mcpNotStarted') }}
    </button>
    <span class="text-text-subtle">{{ t('footer.shortcuts') }}</span>
  </footer>
</template>

<script setup>
import { inject } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'

const ui = useUiStore()
const modStore = useModStore()
const t = inject('t', (k) => k)

function openMcp() {
  ui.settingsTab = 'mcp'
  ui.navigate('settings')
}
</script>
