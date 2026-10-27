<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">补全</span>
      <span class="text-[0.65rem] text-text-subtle">缺失依赖 → 来源建议（工坊/GitHub）· Use-This-Instead 待社区数据接入</span>
      <button class="ml-auto rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="analyze">分析</button>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2 text-xs font-bold">缺失依赖（{{ missing.length }}）</div>
      <div class="overflow-auto">
        <table class="w-full text-[0.7rem]">
          <thead class="text-left text-text-subtle">
            <tr><th class="px-3 py-1.5">缺失的包 ID</th><th>被这些模组依赖</th><th>来源建议</th><th></th></tr>
          </thead>
          <tbody>
            <tr v-for="entry in missing" :key="entry.package_id" class="border-t border-border-base/40">
              <td class="px-3 py-1.5 font-mono">{{ entry.package_id }}</td>
              <td class="text-text-subtle">{{ entry.required_by.join('、') }}</td>
              <td>
                <a
                  class="text-blue-400 hover:underline"
                  :href="workshopSearchUrl(entry.package_id)"
                  @click.prevent="openUrl(workshopSearchUrl(entry.package_id))"
                >Steam 工坊搜索</a>
                <a
                  class="ml-2 text-blue-400 hover:underline"
                  :href="githubSearchUrl(entry.package_id)"
                  @click.prevent="openUrl(githubSearchUrl(entry.package_id))"
                >GitHub</a>
              </td>
              <td class="text-right text-text-subtle">未安装</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!missing.length" class="py-8 text-center text-[0.7rem] text-text-subtle">没有缺失依赖，或尚未分析</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="text-xs font-bold">Use This Instead</div>
      <p class="mt-1 text-[0.65rem] text-text-subtle">
        该区域依赖 RimSort 社区「替代模组」数据库，将在社区数据库接入后启用；当前为占位。
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const modStore = useModStore()
const missing = ref([])

async function analyze() {
  const issues = modStore.issues || []
  const map = new Map()
  for (const issue of issues) {
    if (issue.type !== 'missing_dependency') continue
    const target = issue.evidence || issue.mods?.[1] || ''
    if (!target) continue
    const entry = map.get(target) || { package_id: target, required_by: [] }
    for (const mod of issue.mods || []) {
      if (mod !== target && !entry.required_by.includes(mod)) entry.required_by.push(mod)
    }
    map.set(target, entry)
  }
  missing.value = [...map.values()]
  if (!missing.value.length) toast.info('当前启用列表未发现缺失依赖')
}

function workshopSearchUrl(packageId) {
  const [author, name] = packageId.split('.')
  return `https://steamcommunity.com/workshop/browse/?searchtext=${encodeURIComponent(name || packageId)}`
}

function githubSearchUrl(packageId) {
  return `https://github.com/search?q=${encodeURIComponent(packageId)}&type=repositories`
}

async function openUrl(url) {
  await modStore.openExternal(url)
}
</script>
