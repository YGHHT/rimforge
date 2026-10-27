<template>
  <button
    type="button"
    class="rounded-md px-2.5 py-1 text-xs font-bold transition-colors"
    :class="active
      ? 'bg-accent-primary/15 text-accent-primary'
      : 'text-text-dim hover:bg-bg-hover hover:text-text-main'"
  >
    <slot />
  </button>
</template>

<script setup>
defineProps({ active: { type: Boolean, default: false } })
</script>
