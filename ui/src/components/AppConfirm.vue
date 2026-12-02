<template>
  <Teleport to="body">
    <div v-if="confirm.open" class="fixed inset-0 z-[900] flex items-center justify-center bg-black/55 p-4" @click.self="confirm.dismiss()">
      <div
        class="w-full max-w-sm rounded-lg border border-border-strong bg-bg-elevated p-4 shadow-2xl"
        role="alertdialog"
        :aria-label="confirm.title"
      >
        <div class="flex items-start gap-2.5">
          <span
            class="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md"
            :class="confirm.danger ? 'bg-accent-danger/15 text-accent-danger' : 'bg-accent-primary/15 text-accent-primary'"
          >
            <AppIcon :name="confirm.danger ? 'alert' : 'alert-circle'" :size="15" />
          </span>
          <div class="min-w-0">
            <p class="text-sm font-bold text-text-main">{{ confirm.title }}</p>
            <p v-if="confirm.message" class="mt-1 whitespace-pre-line text-xs leading-5 text-text-dim">{{ confirm.message }}</p>
          </div>
        </div>
        <div class="mt-4 flex justify-end gap-2">
          <button
            type="button"
            class="rounded-md border border-border-base bg-bg-muted px-3 py-1.5 text-xs font-semibold text-text-dim hover:bg-bg-hover hover:text-text-main"
            @click="confirm.dismiss()"
          >{{ t('取消') }}</button>
          <button
            type="button"
            class="rounded-md px-3 py-1.5 text-xs font-bold"
            :class="confirm.danger
              ? 'bg-accent-danger text-on-accent-danger hover:opacity-90'
              : 'bg-accent-primary text-on-accent-primary hover:opacity-90'"
            @click="confirm.accept()"
          >{{ confirm.confirmLabel || t('确认') }}</button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { inject, onBeforeUnmount, onMounted } from 'vue'
import { useConfirmStore } from '../stores/confirm'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const confirm = useConfirmStore()

function onKeydown(event) {
  if (!confirm.open) return
  if (event.key === 'Escape') {
    event.stopPropagation()
    confirm.dismiss()
  } else if (event.key === 'Enter') {
    event.stopPropagation()
    confirm.accept()
  }
}

onMounted(() => window.addEventListener('keydown', onKeydown, true))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown, true))
</script>
