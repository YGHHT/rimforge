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
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">Use This Instead</span>
        <button class="ml-auto rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="loadUti">加载社区库</button>
      </div>
      <div v-if="utiLoaded" class="text-[0.65rem] text-text-subtle">社区替代库已就绪——在下方「Git 来源安装」装好模组后，缺失依赖会自动尝试匹配替代推荐。</div>
      <p v-else class="mt-1 text-[0.65rem] text-text-subtle">点击「加载社区库」获取 RimSort 社区维护的替代模组推荐（一次性下载）。</p>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">Git 来源安装</span>
        <span class="text-[0.65rem] text-text-subtle">GitHub / GitLab / GitGud release 或 zip 直链，部署到本地 Mods</span>
      </div>
      <div class="grid grid-cols-[120px_110px_1fr_1fr_auto] gap-1.5">
        <input v-model="srcName" placeholder="名称" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <select v-model="srcKind" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 text-[0.65rem] text-text-main outline-none">
          <option value="github">GitHub</option>
          <option value="gitlab">GitLab</option>
          <option value="gitgud">GitGud</option>
          <option value="url">zip 直链</option>
        </select>
        <input v-model="srcRepo" placeholder="owner/repo 或 release zip 直链" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <input v-model="srcUrl" placeholder="kind=url 时的直链（可选）" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <button class="rounded bg-accent-primary/90 px-3 py-1.5 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="installSource">安装</button>
      </div>
      <div v-for="source in modStore.gitSources" :key="source.name" class="mt-1.5 flex items-center gap-2 rounded border border-border-base bg-bg-muted px-2 py-1 text-[0.65rem]">
        <span class="font-bold">{{ source.name }}</span>
        <span class="text-text-subtle">{{ source.kind }} · {{ source.repo }} · {{ source.resolved_tag }}</span>
        <button class="ml-auto text-accent-danger underline" @click="modStore.gitSourceRemove(source.name, true)">卸载并删除文件</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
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

// ---- Use This Instead + Git 来源 ----
const utiLoaded = ref(false)
const srcName = ref('')
const srcKind = ref('github')
const srcRepo = ref('')
const srcUrl = ref('')

async function loadUti() {
  const res = await modStore.externalDbUpdate('use_this_instead')
  if (res?.ok) utiLoaded.value = true
}

async function installSource() {
  if (!srcName.value.trim() || !srcRepo.value.trim()) {
    toast.warning('名称与来源都不能为空')
    return
  }
  const res = await modStore.gitSourceInstall(srcName.value.trim(), srcKind.value, srcRepo.value.trim(), srcUrl.value.trim())
  if (res?.ok) {
    srcName.value = ''
    srcRepo.value = ''
    srcUrl.value = ''
  }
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

onMounted(() => {
  void modStore.gitSourceList()
})
