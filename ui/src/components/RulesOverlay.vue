<template>
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/50 p-4" @click.self="close">
    <div class="flex h-[86vh] w-[1100px] max-w-full flex-col overflow-hidden rounded-md border border-border-strong bg-bg-surface shadow-2xl">
      <div class="flex items-center justify-between border-b border-border-base px-3 py-2">
        <div class="flex items-center gap-2">
          <span class="text-xs font-bold text-text-dim">规则编辑器</span>
          <span class="text-[0.6rem] text-text-subtle">内置 / 社区 / 用户规则；修改后自动参与排序与冲突检测</span>
        </div>
        <button
          type="button"
          class="rounded px-2 py-1 text-[0.65rem] font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="close"
        >关闭 Esc</button>
      </div>
      <div class="min-h-0 flex-1 p-1">
        <RulesPage />
      </div>
    </div>
  </div>
</template>

<script setup>
import { onBeforeUnmount, watch } from 'vue'
import RulesPage from '../pages/RulesPage.vue'

const open = defineModel('open', { type: Boolean, default: false })

function close() {
  open.value = false
}

function onKeydown(event) {
  if (event.key === 'Escape' && open.value) {
    event.preventDefault()
    close()
  }
}

watch(open, (visible) => {
  if (visible) window.addEventListener('keydown', onKeydown)
  else window.removeEventListener('keydown', onKeydown)
})

onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>
