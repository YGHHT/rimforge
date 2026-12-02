<template>
  <!-- AI 别名草稿横幅:MCP submit_alias_draft 产草稿,此处审阅应用(RimCrow review-modal 语义) -->
  <div
    v-if="drafts.length"
    :data-explanation="t('AI 别名草稿:逐条检查别名与备注,可编辑后应用;空值不会写回,不会清空已有别名')"
    class="flex items-center gap-2 rounded-md border border-accent-cool/50 bg-accent-cool/10 px-3 py-1.5"
  >
    <AppIcon name="pencil" :size="13" class="shrink-0 text-accent-cool" />
    <span class="text-xs font-bold">{{ t('AI 别名草稿') }} {{ totalItems }} {{ t('条(') }}{{ drafts.length }} {{ t('组)') }}</span>
    <span class="min-w-0 truncate text-[0.65rem] text-text-subtle">{{ summaryText }}</span>
    <div class="ml-auto flex shrink-0 gap-1">
      <button type="button" class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold hover:bg-bg-hover" @click="open = true">
        <AppIcon name="eye" :size="11" />{{ t('审阅') }} </button>
      <button
        type="button"
        class="flex items-center gap-1 rounded bg-accent-success px-2 py-0.5 text-[0.65rem] font-bold text-on-accent-success hover:bg-accent-success/90"
        @click="applyDraft(drafts[0], editedItems(drafts[0]))"
      ><AppIcon name="check" :size="11" />{{ t('应用') }}</button>
      <button type="button" class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover" @click="discardDraft(drafts[0])">
        <AppIcon name="x" :size="11" />{{ t('忽略') }} </button>
    </div>
  </div>

  <!-- 审阅浮层:别名/备注可编辑;空字符串不写回 -->
  <div v-if="open" class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="open = false">
    <div class="flex max-h-full w-full max-w-3xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <AppIcon name="pencil" :size="14" class="text-accent-cool" />
        <span class="text-xs font-bold">{{ t('AI 别名草稿审阅') }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ t('应用后写入用户数据(别名/备注);空值跳过') }}</span>
        <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover" @click="open = false">×</button>
      </div>
      <div class="min-h-0 flex-1 overflow-auto p-2">
        <div v-for="draft in drafts" :key="draft.draft_id" class="mb-2 rounded-md border border-border-base bg-bg-surface p-2.5">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold">{{ draft.note || t('别名建议') }}</span>
            <span v-if="draft.source_model" class="text-[0.6rem] text-text-subtle">{{ draft.source_model }}</span>
            <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem]">{{ (draft.items || []).length }} {{ t('条') }}</span>
            <span v-if="(draft.unknown_ids || []).length" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] text-accent-warn"> {{ t('未知') }} {{ draft.unknown_ids.length }}{{ t('(已忽略)') }} </span>
            <span class="ml-auto text-[0.6rem] text-text-subtle">{{ formatTime(draft.created_at) }}</span>
          </div>
          <div class="mt-1.5 space-y-1">
            <div
              v-for="(item, index) in editing[draft.draft_id] || []"
              :key="item.package_id"
              class="flex items-center gap-1.5 rounded border border-border-base/50 bg-bg-inset px-1.5 py-1"
            >
              <AppIcon name="languages" :size="11" class="shrink-0 text-text-subtle" />
              <span class="w-36 shrink-0 truncate font-mono text-[0.62rem] text-text-subtle" :title="modName(item.package_id)">
                {{ modName(item.package_id) || item.package_id }}
              </span>
              <input
                v-model="item.alias"
                type="text"
                :placeholder="t('通俗别名')"
                class="w-44 shrink-0 rounded border border-border-base bg-bg-surface px-1.5 py-0.5 text-[0.65rem] focus:border-accent-cool focus:outline-none"
              />
              <input
                v-model="item.note"
                type="text"
                :placeholder="t('备注(面向新手的说明)')"
                class="min-w-0 flex-1 rounded border border-border-base bg-bg-surface px-1.5 py-0.5 text-[0.65rem] focus:border-accent-cool focus:outline-none"
              />
              <button
                type="button"
                class="shrink-0 rounded px-1 text-[0.62rem] text-text-dim hover:bg-bg-hover"
                :title="t('清空这条(不写回)')"
                @click="clearItem(draft.draft_id, index)"
              >{{ t('清空') }}</button>
            </div>
            <p v-if="!(editing[draft.draft_id] || []).length" class="p-2 text-center text-[0.65rem] text-text-subtle"> {{ t('本组没有可应用的条目') }} </p>
          </div>
          <div class="mt-1.5 flex gap-1">
            <button
              type="button"
              class="rounded bg-accent-success px-2 py-0.5 text-[0.65rem] font-bold text-on-accent-success hover:bg-accent-success/90"
              @click="applyDraft(draft, editing[draft.draft_id])"
            >{{ t('应用本组') }}</button>
            <button type="button" class="rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] text-text-dim hover:bg-bg-hover" @click="discardDraft(draft)">{{ t('忽略本组') }}</button>
          </div>
        </div>
        <p v-if="!drafts.length" class="p-4 text-center text-xs text-text-subtle">{{ t('草稿已清空') }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
// AI 别名草稿横幅 + 审阅浮层:应用走 bridge alias_draft_apply(空值不写回),
// 忽略走 alias_draft_discard;与 PlanBanner(排序草稿)平行,互不影响。
import { inject, computed, onMounted, ref } from 'vue'
import { call } from '../lib/bridge'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const drafts = ref([])
const editing = ref({})
const open = ref(false)

const totalItems = computed(() => drafts.value.reduce((sum, draft) => sum + (draft.items || []).length, 0))

const summaryText = computed(() => {
  const draft = drafts.value[0]
  if (!draft) return ''
  const bits = []
  if (draft.source_model) bits.push(draft.source_model)
  if (draft.note) bits.push(draft.note)
  return bits.join(' · ')
})

onMounted(load)

async function load() {
  const res = await call('alias_draft_list')
  if (res && Array.isArray(res.items)) {
    drafts.value = res.items
    const next = {}
    for (const draft of res.items) {
      next[draft.draft_id] = (draft.items || []).map((item) => ({ ...item }))
    }
    editing.value = next
  }
}

function editedItems(draft) {
  return editing.value[draft.draft_id] || []
}

function clearItem(draftId, index) {
  const items = editing.value[draftId]
  if (!items) return
  items.splice(index, 1)
}

function modName(packageId) {
  return modStore.modNameMap[packageId] || ''
}

function formatTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

async function applyDraft(draft, items) {
  const payload = (items || []).map((item) => ({
    package_id: item.package_id,
    alias: String(item.alias || '').trim(),
    note: String(item.note || '').trim(),
  }))
  const res = await call('alias_draft_apply', { draft_id: draft.draft_id, items: payload })
  if (res?.ok) {
    const skipped = (res.skipped || []).length
    toast.success(t('已应用 {n0} 条别名/备注{n1}', { n0: res.applied, n1: skipped ? t(',跳过 {n0} 条(空值或未知模组)', { n0: skipped }) : '' }))
    await load()
    if (!drafts.value.length) open.value = false
  } else if (res?.error) {
    toast.error(res.error.message || res.error.code)
  }
}

async function discardDraft(draft) {
  const res = await call('alias_draft_discard', { draft_id: draft.draft_id })
  if (res?.ok) {
    toast.info(t('已忽略该组别名草稿'))
    await load()
    if (!drafts.value.length) open.value = false
  } else if (res?.error) {
    toast.error(res.error.message || res.error.code)
  }
}
</script>
