<template>
  <div class="flex h-full w-full flex-col items-center justify-center gap-1 p-6 text-center">
    <p class="text-xs font-bold text-text-dim">{{ title }}</p>
    <p v-if="reason" class="max-w-sm text-[0.68rem] leading-5 text-text-subtle">{{ reason }}</p>
    <slot />
  </div>
</template>

<script setup>
defineProps({
  title: { type: String, required: true },
  reason: { type: String, default: '' },
})
</script>
