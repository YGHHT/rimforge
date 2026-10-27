<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" :label="tab.label" @click="active = tab.id" />
    </div>
    <div class="flex-1 overflow-y-auto p-3 text-xs text-text-subtle">
      {{ hint }}
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import TabButton from '../components/TabButton.vue'

const props = defineProps({
  tabs: { type: Array, required: true },
  hints: { type: Object, default: () => ({}) },
})

const active = ref(props.tabs[0]?.id || '')
const hint = computed(() => props.hints[active.value] || '')
</script>
