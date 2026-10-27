<template>
  <div class="pointer-events-none fixed bottom-10 right-3 z-50 flex w-72 flex-col gap-1.5">
    <div
      v-for="item in toasts"
      :key="item.id"
      class="pointer-events-auto rounded-md border bg-bg-elevated px-3 py-2 text-xs leading-4 shadow-lg"
      :class="borderClass(item.type)"
    >
      <span class="mr-1 font-bold" :class="textClass(item.type)">{{ typeLabel(item.type) }}</span>
      <span class="text-text-main">{{ item.message }}</span>
    </div>
  </div>
</template>

<script setup>
import { toasts } from '../lib/toast'

function borderClass(type) {
  return {
    success: 'border-accent-success/60',
    warning: 'border-accent-warn/60',
    error: 'border-accent-danger/60',
    info: 'border-border-strong',
  }[type] || 'border-border-base'
}

function textClass(type) {
  return {
    success: 'text-accent-success',
    warning: 'text-accent-warn',
    error: 'text-accent-danger',
    info: 'text-text-dim',
  }[type] || 'text-text-dim'
}

function typeLabel(type) {
  return { success: '完成', warning: '注意', error: '失败', info: '提示' }[type] || ''
}
</script>
