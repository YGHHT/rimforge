<template>
  <div class="flex h-full w-full flex-col gap-1">
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="flex items-center gap-2">
        <input
          v-model="query"
          placeholder="搜索模组文件内容（名称片段、错误文本、设置项…）"
          class="flex-1 rounded border border-border-base bg-bg-deep px-3 py-1.5 text-xs"
          @keydown.enter="run"
        />
        <label class="flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input v-model="regex" type="checkbox" /> 正则
        </label>
        <label class="flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input v-model="caseSensitive" type="checkbox" /> 区分大小写
        </label>
        <select v-model="scopeMode" class="rounded border border-border-base bg-bg-deep px-2 py-1 text-[0.7rem]">
          <option value="all">全部模组</option>
          <option value="active">仅启用</option>
        </select>
        <button class="rounded bg-bg-active px-3 py-1.5 text-xs font-bold hover:opacity-80" @click="run">搜索</button>
      </div>
    </div>
    <div class="flex min-h-0 flex-1 gap-1">
      <div class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-[0.7rem] text-text-subtle">
          {{ outcome.total ?? 0 }} 条命中 · 扫描 {{ outcome.files_scanned ?? 0 }} 个文件
          <span v-if="outcome.truncated" class="text-accent-warn">（已达上限，结果被截断）</span>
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
          <div v-if="searched && !(outcome.items || []).length" class="py-8 text-center text-[0.7rem] text-text-subtle">没有命中</div>
        </div>
      </div>
      <div v-if="preview" class="flex w-[380px] shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2 text-[0.7rem]">
          <span class="truncate font-bold">{{ preview.file }}</span>
          <button class="ml-auto rounded bg-bg-muted px-2 py-0.5 hover:bg-bg-hover" @click="preview = null">关闭</button>
        </div>
        <div class="flex-1 overflow-auto p-2 text-[0.65rem]">
          <div class="mb-1 text-text-subtle">{{ preview.package_id }} 第 {{ preview.line }} 行</div>
          <pre class="whitespace-pre-wrap rounded bg-bg-deep p-2">{{ preview.text }}</pre>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const modStore = useModStore()
const query = ref('')
const regex = ref(false)
const caseSensitive = ref(false)
const scopeMode = ref('all')
const outcome = ref({})
const preview = ref(null)
const searched = ref(false)

async function run() {
  if (!query.value.trim()) {
    toast.warning('请输入搜索内容')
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
