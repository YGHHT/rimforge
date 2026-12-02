<template>
  <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" @click.self="onSkip">
    <div class="w-[560px] max-w-full rounded-lg border border-border-strong bg-bg-surface shadow-2xl">
      <div class="border-b border-border-base px-5 py-4">
        <h2 class="text-sm font-bold text-text-main">{{ t('firstRun.title') }}</h2>
        <p class="mt-1 text-xs leading-4 text-text-subtle">
          {{ t('firstRun.desc') }}
        </p>
      </div>
      <div class="space-y-3 px-5 py-4">
        <div
          v-if="!isLive && !isScanning"
          class="rounded-md border border-accent-warn/30 bg-accent-warn/10 px-3 py-2 text-xs leading-4 text-accent-warn"
        >
          {{ t('firstRun.notDetected') }}
        </div>
        <div v-for="field in fields" :key="field.key" class="space-y-1">
          <p class="text-xs font-bold text-text-dim">
            {{ field.label }}<span v-if="field.required" class="ml-1 text-accent-danger">*</span>
          </p>
          <input
            v-model="form[field.key]"
            type="text"
            :placeholder="field.placeholder"
            class="w-full rounded-md border border-border-base bg-bg-inset px-3 py-2 font-mono text-xs text-text-main outline-none focus:border-accent-primary/60"
          />
          <p v-if="field.hint" class="text-[0.65rem] leading-3 text-text-subtle">{{ field.hint }}</p>
        </div>
        <p v-if="error" class="rounded-md bg-accent-danger/10 px-3 py-2 text-xs text-accent-danger">{{ error }}</p>
      </div>
      <div class="flex items-center justify-between border-t border-border-base px-5 py-3">
        <button
          type="button"
          class="rounded-md px-3 py-1.5 text-xs font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="onSkip"
        >{{ t('firstRun.skip') }}</button>
        <div class="flex items-center gap-2">
          <button
            type="button"
            class="rounded-md bg-bg-muted px-3 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
            @click="onAutoDetect"
          >{{ t('firstRun.autoDetect') }}</button>
          <button
            type="button"
            class="rounded-md bg-accent-primary px-4 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary/90 disabled:opacity-50"
            :disabled="saving || isScanning"
            @click="onSave"
          >{{ saving ? t('firstRun.saving') : t('firstRun.save') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, reactive, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'

const open = defineModel('open', { type: Boolean, default: false })
const modStore = useModStore()
const ui = useUiStore()
const t = inject('t', (k) => k)

const form = reactive({ config_path: '', game_dir: '', mods_dir: '', workshop_dir: '' })
const saving = ref(false)
const error = ref('')

const fields = computed(() => [
  { key: 'game_dir', label: t('firstRun.gameDir'), placeholder: t('firstRun.gameDirPlaceholder'), required: true, hint: t('firstRun.gameDirHint') },
  { key: 'config_path', label: t('firstRun.configPath'), placeholder: t('firstRun.configPlaceholder'), hint: t('firstRun.configHint') },
  { key: 'mods_dir', label: t('firstRun.modsDir'), placeholder: t('firstRun.modsDirPlaceholder') },
  { key: 'workshop_dir', label: t('firstRun.workshopDir'), placeholder: t('firstRun.workshopPlaceholder') },
])

const isLive = () => modStore.isLive
const isScanning = () => modStore.isScanning

watch(open, async (visible) => {
  if (visible) {
    error.value = ''
    await modStore.loadMeta()
    const info = modStore.meta?.paths || {}
    form.config_path = info.config || ''
    form.game_dir = info.game_dir || ''
    form.mods_dir = info.mods_dir || ''
    form.workshop_dir = info.workshop_dir || ''
  }
})

async function onSave() {
  if (!form.game_dir.trim() && !form.config_path.trim()) {
    error.value = t('firstRun.errorRequired')
    return
  }
  saving.value = true
  error.value = ''
  const res = await modStore.applyPaths({
    config_path: form.config_path,
    game_dir: form.game_dir,
    mods_dir: form.mods_dir,
    workshop_dir: form.workshop_dir,
  })
  saving.value = false
  if (res?.ok) {
    open.value = false
  } else if (res?.error) {
    error.value = res.error.message || t('保存失败')
  }
}

async function onAutoDetect() {
  saving.value = true
  error.value = ''
  const res = await modStore.applyPaths({})
  saving.value = false
  if (res?.ok) {
    open.value = false
  } else if (res?.error) {
    error.value = res.error.message
  } else {
    // 自动检测无结果时刷新表单
    const info = modStore.meta?.paths || {}
    form.config_path = info.config || ''
    form.game_dir = info.game_dir || ''
  }
}

function onSkip() {
  open.value = false
  // 允许用户稍后在设置页配置，不强制阻塞
}

defineExpose({ open })
</script>
