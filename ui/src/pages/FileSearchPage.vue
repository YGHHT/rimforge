<template>
  <div class="flex h-full w-full flex-col gap-1">
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="flex items-center gap-2">
        <input
          v-model="query"
          :placeholder="t('搜索模组文件内容（名称片段、错误文本、设置项…）')"
          class="flex-1 rounded border border-border-base bg-bg-deep px-3 py-1.5 text-xs"
          @keydown.enter="run"
        />
        <label class="flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input v-model="regex" type="checkbox" /> {{ t('正则') }} </label>
        <label class="flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input v-model="caseSensitive" type="checkbox" /> {{ t('区分大小写') }} </label>
        <select v-model="scopeMode" class="rounded border border-border-base bg-bg-deep px-2 py-1 text-[0.7rem]">
          <option value="all">{{ t('全部模组') }}</option>
          <option value="active">{{ t('仅启用') }}</option>
        </select>
        <button class="flex items-center gap-1 rounded bg-bg-active px-3 py-1.5 text-xs font-bold hover:opacity-80" @click="run"><AppIcon name="search" :size="13" />{{ t('搜索') }}</button>
        <button type="button" class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1.5 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" :title="t('忽略目录/通配符,搜文本跳过 Textures 等大目录')" @click="openIgnore"><AppIcon name="filter" :size="12" />{{ t('忽略规则') }}</button>
      </div>
    </div>
    <div class="flex min-h-0 flex-1 gap-1">
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-[0.7rem] text-text-subtle">
          {{ outcome.total ?? 0 }} {{ t('条命中 · 扫描') }} {{ outcome.files_scanned ?? 0 }} {{ t('个文件') }} <span v-if="outcome.truncated" class="text-accent-warn">{{ t('（已达') }} {{ hitCap }} {{ t('条上限，缩小范围或增加忽略规则）') }}</span>
        </div>
        <div class="flex-1 overflow-auto p-1">
          <div
            v-for="(hit, index) in outcome.items || []"
            :key="index"
            class="cursor-pointer rounded px-2 py-1.5 text-[0.7rem] hover:bg-bg-hover"
            @click="preview = hit"
          >
            <div class="flex items-center gap-2">
              <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem]">{{ hit.package_id }}</span>
              <span class="text-text-subtle">{{ hit.file }}:{{ hit.line }}</span>
            </div>
            <div class="mt-0.5 truncate text-text-dim">{{ hit.text }}</div>
          </div>
          <div v-if="searched && !(outcome.items || []).length" class="py-8 text-center text-[0.7rem] text-text-subtle">{{ t('没有命中') }}</div>
        </div>
      </div>
      <div v-if="preview" class="flex w-[380px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2 text-[0.7rem]">
          <span class="truncate font-bold">{{ preview.file }}</span>
          <button class="ml-auto flex items-center rounded bg-bg-muted p-1 hover:bg-bg-hover" :title="t('关闭预览')" @click="preview = null"><AppIcon name="x" :size="12" /></button>
        </div>
        <div class="flex-1 overflow-auto p-2 text-[0.65rem]">
          <div class="mb-1 text-text-subtle">{{ preview.package_id }} {{ t('第') }} {{ preview.line }} {{ t('行') }}</div>
          <pre class="whitespace-pre-wrap rounded bg-bg-deep p-2">{{ preview.text }}</pre>
        </div>
      </div>
    </div>

    <!-- 忽略规则浮层(§16 迁移:工具页 ignore 编辑器的家) -->
    <div v-if="ignoreOpen" class="fixed inset-0 z-40 flex items-center justify-center bg-black/40 p-6" @click.self="ignoreOpen = false">
      <div class="flex max-h-full w-full max-w-xl flex-col rounded-md border border-border-strong bg-bg-elevated shadow-xl">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
          <span class="text-xs font-bold">{{ t('忽略规则') }}</span>
          <span class="text-[0.65rem] text-text-subtle">{{ t('含 * 即通配符;否则为相对 Mods 根的目录前缀;只影响本页搜索') }}</span>
          <button type="button" class="ml-auto rounded px-1.5 text-xs text-text-dim hover:bg-bg-hover" @click="ignoreOpen = false">×</button>
        </div>
        <div class="min-h-0 flex-1 overflow-auto p-3">
          <p v-if="!ignoreDraft.length" class="mb-2 rounded border border-dashed border-border-base p-3 text-center text-[0.7rem] text-text-subtle"> {{ t('暂无忽略规则，所有目录都会被搜索') }} </p>
          <div v-for="(entry, index) in ignoreDraft" :key="index" class="mb-1 flex gap-1">
            <input
              v-model="ignoreDraft[index]"
              :placeholder="t('如 Textures/ 或 **/node_modules/**')"
              class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            />
            <button type="button" class="flex items-center rounded bg-bg-muted px-1.5 text-accent-danger hover:bg-bg-hover" :title="t('删除该行规则')" @click="ignoreDraft.splice(index, 1)"><AppIcon name="trash" :size="12" /></button>
          </div>
          <button type="button" class="mt-1 flex items-center gap-1 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ignoreDraft.push('')"><AppIcon name="plus" :size="12" />{{ t('添加一行') }}</button>
        </div>
        <div class="flex items-center gap-2 border-t border-border-base p-2">
          <span class="text-[0.6rem] text-text-subtle">{{ t('保存后自动重跑当前查询') }}</span>
          <button type="button" class="ml-auto flex items-center gap-1 rounded bg-accent-primary px-3 py-1 text-[0.7rem] font-bold text-on-accent-primary hover:bg-accent-primary/90" @click="saveIgnore"><AppIcon name="save" :size="12" />{{ t('保存') }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'
import AppIcon from '../components/AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const query = ref('')
const regex = ref(false)
const caseSensitive = ref(false)
const scopeMode = ref('all')
const outcome = ref({})
const preview = ref(null)
const searched = ref(false)
const hitCap = 400
const ignoreOpen = ref(false)
const ignoreDraft = ref([])

async function openIgnore() {
  const res = await modStore.getSearchIgnore()
  ignoreDraft.value = [...(res?.items || [])]
  ignoreOpen.value = true
}

async function saveIgnore() {
  const res = await modStore.saveSearchIgnore(ignoreDraft.value.filter((entry) => entry.trim()))
  if (res?.ok) {
    ignoreOpen.value = false
    toast.success(t('忽略规则已保存'))
    // 保存后自动重跑当前查询(查询非空一律重跑,§10)
    if (query.value.trim()) void run()
  } else if (res?.error) toast.error(res.error.message)
}

async function run() {
  if (!query.value.trim()) {
    toast.warning(t('请输入搜索内容'))
    return
  }
  const scope = scopeMode.value === 'active' ? modStore.activeIds : null
  const res = await modStore.searchContentV2(query.value.trim(), scope, null, regex.value, caseSensitive.value)
  if (res?.ok) {
    outcome.value = res
    searched.value = true
  } else if (res?.error) toast.error(res.error.message)
}
</script>
