<template>
  <div
    v-if="visible"
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-6"
    @click.self="dismiss"
  >
    <div class="w-full max-w-lg rounded-lg border border-border-base bg-bg-surface p-4 shadow-2xl">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-sm font-bold text-accent-warn">{{ t('⚠ 排序冲突需要决策') }}</span>
        <button class="ml-auto text-xs text-text-subtle hover:text-text-main" @click="dismiss">{{ t('稍后处理') }}</button>
      </div>
      <p class="mb-3 text-xs text-text-subtle">{{ detail }}</p>
      <div class="mb-3 flex flex-col gap-1.5">
        <button
          v-for="option in options"
          :key="option.id"
          class="rounded-md border border-border-base bg-bg-muted px-3 py-2 text-left text-xs hover:bg-bg-hover"
          @click="choose(option)"
        >
          <span class="font-bold">{{ option.label }}</span>
          <span v-if="option.description" class="ml-1 text-text-subtle">{{ option.description }}</span>
        </button>
      </div>
      <p class="text-[0.65rem] text-text-subtle">{{ t('冲突规则来自社区规则库或用户规则；选择后可在排序页右栏「规则」页签复查。') }}</p>
    </div>
  </div>
</template>

<script setup>
// 全局规则冲突解决浮层（RimCrow SortRuleConflictResolver 语义）：
// 当排序页检测到需要用户决策的冲突时自动挂载。
import { inject, computed } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()

const visible = computed(() => ui.sortConflictOpen)
const options = computed(() => modStore.pendingSortConflict?.options || [])
const detail = computed(
  () => modStore.pendingSortConflict?.detail || t('两个模组对加载顺序提出了矛盾的要求，请选择一个解决方案。')
)

function dismiss() {
  ui.sortConflictOpen = false
}

function choose(option) {
  const conflict = modStore.pendingSortConflict
  if (conflict?.resolve) conflict.resolve(option.id)
  ui.sortConflictOpen = false
}
</script>
