<template>
  <!-- 灵动岛式提示:顶部居中(横向正中、纵向贴顶),经典灵动岛位置;
       单行胶囊、点击关闭,带动作的提示单独保留按钮 -->
  <TransitionGroup
    name="island"
    tag="div"
    class="pointer-events-none fixed left-1/2 top-1.5 z-50 flex w-auto max-w-[min(92vw,42rem)] -translate-x-1/2 flex-col items-center gap-1"
    aria-live="polite"
  >
    <div
      v-for="item in toasts"
      :key="item.id"
      class="pointer-events-auto flex max-w-full cursor-pointer items-center gap-2 rounded-full border bg-bg-elevated px-3 py-1 text-xs leading-4 shadow-lg backdrop-blur transition-colors hover:bg-bg-hover"
      :class="borderClass(item.type)"
      :title="t('{n0}（点击关闭）', { n0: item.message })"
      @click="dismiss(item.id)"
    >
      <span class="size-1.5 shrink-0 rounded-full" :class="dotClass(item.type)" />
      <span class="min-w-0 truncate text-text-main">{{ item.message }}</span>
      <span v-if="item.count > 1" class="shrink-0 text-text-dim">×{{ item.count }}</span>
      <button
        v-if="item.action"
        type="button"
        class="shrink-0 rounded-full bg-bg-active px-2 py-0.5 text-[0.65rem] font-bold text-text-main hover:bg-bg-hover"
        @click.stop="runAction(item)"
      >{{ item.action.label }}</button>
    </div>
  </TransitionGroup>
</template>

<script setup>
import { inject } from 'vue'

import { toasts, dismiss } from '../lib/toast'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

function runAction(item) {
  dismiss(item.id, 'action')
  item.action?.run?.()
}

function borderClass(type) {
  return {
    success: 'border-accent-success/60',
    warning: 'border-accent-warn/60',
    error: 'border-accent-danger/60',
    info: 'border-border-strong',
  }[type] || 'border-border-base'
}

function dotClass(type) {
  return {
    success: 'bg-accent-success',
    warning: 'bg-accent-warn',
    error: 'bg-accent-danger',
    info: 'bg-text-subtle',
  }[type] || 'bg-text-subtle'
}
</script>

<style scoped>
/* 从页头中央滑入/收起,模拟灵动岛的轻微下沉 */
.island-enter-active,
.island-leave-active {
  transition: opacity 160ms ease, transform 160ms ease;
}
.island-enter-from,
.island-leave-to {
  opacity: 0;
  transform: translateY(-8px) scale(0.96);
}
.island-move {
  transition: transform 160ms ease;
}
</style>
