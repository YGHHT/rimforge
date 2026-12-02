<template>
  <button
    type="button"
    class="inline-flex items-center gap-0.5 font-bold text-accent-primary underline hover:text-accent-primary/80"
    :title="title || t('播放引导')"
    @click="ui.startTutorial(tutorial)"
  >
    <AppIcon name="compass" :size="10" />{{ t(label) }}
  </button>
</template>

<script setup>
import { inject } from 'vue'

// 关键节点就地播引导:教程注册在 lib/tutorials,这里只发指令,不重复文案
import { useUiStore } from '../stores/ui'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

defineProps({
  tutorial: { type: String, required: true },
  label: { type: String, default: '看引导' },
  title: { type: String, default: '' },
})

const ui = useUiStore()
</script>
