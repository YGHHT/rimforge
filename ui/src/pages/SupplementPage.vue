<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">补全</span>
      <span class="text-[0.65rem] text-text-subtle">缺失依赖 → 来源建议（工坊 / GitHub）</span>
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
                  class="text-accent-cool hover:underline"
                  :href="workshopSearchUrl(entry.package_id)"
                  @click.prevent="openUrl(workshopSearchUrl(entry.package_id))"
                >Steam 工坊搜索</a>
                <a
                  class="ml-2 text-accent-cool hover:underline"
                  :href="githubSearchUrl(entry.package_id)"
                  @click.prevent="openUrl(githubSearchUrl(entry.package_id))"
                >GitHub</a>
              </td>
              <td class="text-right text-text-subtle">{{ isInstalled(entry.package_id) ? '已安装未启用' : '未安装' }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!missing.length" class="py-8 text-center text-[0.7rem] text-text-subtle">没有缺失依赖，或尚未分析</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="flex items-center gap-2 text-[0.65rem] text-text-subtle">
        <span class="text-xs font-bold text-text-dim">Use This Instead</span>
        <span>替代推荐在「更新」页的「数据库」中加载。</span>
        <button class="ml-auto shrink-0 rounded bg-bg-muted px-2 py-0.5 hover:bg-bg-hover" @click="ui.navigate('updates')">前往更新页</button>
      </div>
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
        <button class="ml-auto text-accent-danger underline" @click="removeSource(source.name)">卸载并删除文件</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import { useConfirmStore } from '../stores/confirm'

const modStore = useModStore()
const ui = useUiStore()
const confirm = useConfirmStore()
const missing = ref([])

async function analyze() {
  const issues = modStore.issues || []
  const map = new Map()
  for (const issue of issues) {
    if (issue.type !== 'missing_dependency') continue
    // issue.mods = [依赖方, 缺失依赖1, 缺失依赖2, ...]（diagnosis.py: missing_dependency）
    const [owner, ...deps] = issue.mods || []
    for (const dep of deps) {
      const entry = map.get(dep) || { package_id: dep, required_by: [] }
      if (owner && !entry.required_by.includes(owner)) entry.required_by.push(owner)
      map.set(dep, entry)
    }
  }
  missing.value = [...map.values()]
  if (!missing.value.length) toast.info('当前启用列表未发现缺失依赖')
}

// ---- Git 来源 ----
const srcName = ref('')
const srcKind = ref('github')
const srcRepo = ref('')
const srcUrl = ref('')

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

function isInstalled(packageId) {
  return modStore.inactiveMods.some((mod) => String(mod.packageId).toLowerCase() === packageId)
}

async function removeSource(name) {
  const ok = await confirm.ask({
    title: `卸载来源「${name}」并删除文件？`,
    message: '会删除该来源部署到本地 Mods 目录的模组文件，删除后无法从本页恢复。',
    confirmLabel: '卸载',
    danger: true,
  })
  if (!ok) return
  await modStore.gitSourceRemove(name, true)
}

function workshopSearchUrl(packageId) {
  return `https://steamcommunity.com/workshop/browse/?searchtext=${encodeURIComponent(packageId)}`
}

function githubSearchUrl(packageId) {
  return `https://github.com/search?q=${encodeURIComponent(packageId)}&type=repositories`
}

async function openUrl(url) {
  await modStore.openExternal(url)
}

onMounted(() => {
  void modStore.gitSourceList()
})
</script>
