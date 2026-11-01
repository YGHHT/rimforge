<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">补全</span>
      <span class="text-[0.65rem] text-text-subtle">缺失依赖 → 来源建议（工坊 / GitHub）</span>
      <button class="ml-auto flex items-center gap-1 rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="analyze"><AppIcon name="search" :size="12" />分析</button>
    </div>

    <!-- 外部 DB 数据源管理(J 批;与更新页数据库页签同源 editable=true 视角) -->
    <div class="rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">外部 DB 数据源</span>
        <span class="ml-2 text-[0.6rem] text-text-subtle">拉取规则库/DB 数据文件;「应用」只存配置不下载,「立即更新」按已应用配置触发</span>
      </div>
      <div class="divide-y divide-border-base">
        <div v-for="row in dbRows" :key="row.name" class="px-3 py-2.5">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold">{{ row.label }}</span>
            <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem]">{{ row.installed ? `已加载 ${row.entry_count} 条` : '未加载' }}</span>
            <select v-model="row.mode" class="ml-auto rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.65rem]" @change="row.dirty = true">
              <option value="url">URL 直链</option>
              <option value="github">GitHub 仓库</option>
              <option value="local">本地 zip 文件</option>
              <option value="none">none(停用,视为不存在)</option>
            </select>
          </div>
          <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
            <template v-if="row.mode === 'url'">
              <input v-model="row.url" placeholder="zip 直链" class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" @input="row.dirty = true" />
            </template>
            <template v-else-if="row.mode === 'github'">
              <input v-model="row.repo" placeholder="owner/repo,如 RimSort/Use-This-Instead-Database" class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" @input="row.dirty = true" />
            </template>
            <template v-else-if="row.mode === 'local'">
              <input v-model="row.local" placeholder="本地 zip 完整路径" class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" @input="row.dirty = true" />
            </template>
            <button type="button" class="flex items-center gap-1 rounded bg-accent-primary px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary/90 disabled:opacity-40" :disabled="!row.dirty" title="只保存配置,不下载" @click="applySource(row)"><AppIcon name="check" :size="11" />应用</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80"
              :disabled="row.mode === 'none' || row.dirty"
              :title="row.dirty ? '先应用配置' : (row.mode === 'none' ? '已停用' : '按已应用配置触发下载/重载')"
              @click="updateSource(row)"
            ><AppIcon name="download" :size="11" />立即更新</button>
          </div>
        </div>
      </div>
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
        <button class="ml-auto flex shrink-0 items-center gap-1 rounded bg-bg-muted px-2 py-0.5 hover:bg-bg-hover" @click="ui.navigate('updates')">前往更新页<AppIcon name="chevron-right" :size="11" /></button>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">工坊 DB 构建器</span>
        <span class="text-[0.65rem] text-text-subtle">RimSort database_builder 语义:比较两份工坊 DB 依赖差异 / 合并 A ← B / 从已装模组构建草稿</span>
        <button type="button" class="ml-auto shrink-0 text-[0.65rem] text-accent-cool underline" @click="modStore.openExportsDir()">打开导出目录</button>
      </div>
      <div class="grid grid-cols-1 gap-1.5 md:grid-cols-2">
        <input v-model="dbPathA" placeholder="DB A 路径（待更新）,如 data/external_dbs/workshop_db.json" class="rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" />
        <input v-model="dbPathB" placeholder="DB B 路径（比较源）" class="rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" />
      </div>
      <div class="mt-1.5 flex flex-wrap gap-1">
        <button type="button" class="flex items-center gap-1 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80" @click="compareDatabases"><AppIcon name="scan" :size="11" />比较 A / B</button>
        <button type="button" class="flex items-center gap-1 rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] font-bold hover:bg-bg-hover" @click="mergeDatabases"><AppIcon name="download" :size="11" />合并 A ← B</button>
        <button type="button" class="flex items-center gap-1 rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] font-bold hover:bg-bg-hover" @click="buildDatabase"><AppIcon name="box" :size="11" />从已装工坊模组构建</button>
      </div>
      <div v-if="dbReport" class="mt-2 rounded bg-bg-deep p-2 text-[0.65rem]">
        <p class="font-bold">
          差异 {{ dbReport.discrepancy_count }} 项 · A 共 {{ dbReport.entries_a }} 条 · B 共 {{ dbReport.entries_b }} 条
        </p>
        <p v-if="!dbReport.discrepancy_count" class="mt-1 text-text-subtle">两份 DB 的依赖数据一致。</p>
        <div class="mt-1 max-h-48 overflow-auto">
          <div v-for="item in dbReport.details.slice(0, 50)" :key="item.package_id" class="mb-1 font-mono">
            <span class="text-text-dim">{{ item.package_id }}</span>
            <span v-if="item.only_in_a.length" class="ml-1 text-accent-primary">仅A:{{ item.only_in_a.join(',') }}</span>
            <span v-if="item.only_in_b.length" class="ml-1 text-accent-cool">仅B:{{ item.only_in_b.join(',') }}</span>
          </div>
          <p v-if="dbReport.details.length > 50" class="text-text-subtle">…其余 {{ dbReport.details.length - 50 }} 项省略,完整报告见导出目录。</p>
        </div>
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
        <button class="flex items-center gap-1 rounded bg-accent-primary/90 px-3 py-1.5 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="installSource"><AppIcon name="download" :size="12" />安装</button>
      </div>
      <div v-for="source in modStore.gitSources" :key="source.name" class="mt-1.5 flex items-center gap-2 rounded border border-border-base bg-bg-muted px-2 py-1 text-[0.65rem]">
        <span class="font-bold">{{ source.name }}</span>
        <span class="text-text-subtle">{{ source.kind }} · {{ source.repo }} · {{ source.resolved_tag }}</span>
        <button class="ml-auto flex items-center gap-1 text-accent-danger underline" @click="removeSource(source.name)"><AppIcon name="trash" :size="11" />卸载并删除文件</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import { useConfirmStore } from '../stores/confirm'
import AppIcon from '../components/AppIcon.vue'

// ---- 外部 DB 数据源管理(§7:应用≠立即更新;none=库视为不存在,本地数据保留) ----
const DB_LABELS = {
  workshop_db: '工坊数据库',
  use_this_instead: '替代推荐(Use This Instead)',
  no_version_warning: '无版本警告',
  rimworld_versions: 'RimWorld 版本库',
}
const dbRows = ref([])

async function loadDbSources() {
  const [sourcesRes, statusRes] = await Promise.all([call('external_db_sources'), modStore.externalDbsStatus()])
  const statusMap = {}
  for (const item of statusRes?.items || []) statusMap[item.name] = item
  dbRows.value = (sourcesRes?.items || [])
    .filter((item) => item.name !== 'community_rules')
    .map((item) => {
      const status = statusMap[item.name] || {}
      return reactive({
        name: item.name,
        label: DB_LABELS[item.name] || item.name,
        mode: item.mode || 'url',
        url: item.url || '',
        repo: item.repo || '',
        local: item.local || '',
        dirty: false,
        installed: !!status.installed,
        entry_count: status.entry_count ?? 0,
      })
    })
}

async function applySource(row) {
  const res = await call('external_db_configure', row.name, row.mode, row.url, row.repo, row.local)
  if (res?.ok) {
    row.dirty = false
    toast.success(`${row.label} 来源已应用(${row.mode});「立即更新」才会下载`)
    await loadDbSources()
  } else if (res?.error) toast.error(res.error.message)
}

async function updateSource(row) {
  const res = await modStore.externalDbUpdate(row.name)
  if (res?.ok) {
    toast.success(`${row.label} 已更新`)
    await loadDbSources()
  } else if (res?.error) toast.error(res.error.message)
}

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

// ---- 工坊 DB 构建器(RimSort database_builder 语义) ----
const dbPathA = ref('')
const dbPathB = ref('')
const dbReport = ref(null)

async function compareDatabases() {
  if (!dbPathA.value.trim() || !dbPathB.value.trim()) {
    toast.warning('请填写 A / B 两份 DB 的路径')
    return
  }
  const res = await call('db_builder_compare', dbPathA.value.trim(), dbPathB.value.trim())
  if (res?.ok) {
    dbReport.value = res.report
    toast.info(`比较完成:差异 ${res.report.discrepancy_count} 项`)
  } else if (res?.error) toast.error(res.error.message)
}

async function mergeDatabases() {
  if (!dbPathA.value.trim() || !dbPathB.value.trim()) {
    toast.warning('请填写 A / B 两份 DB 的路径')
    return
  }
  const res = await call('db_builder_merge', dbPathA.value.trim(), dbPathB.value.trim())
  if (res?.ok) toast.success(`已合并 ${res.entries} 条 → ${res.output_path}`)
  else if (res?.error) toast.error(res.error.message)
}

async function buildDatabase() {
  const res = await call('db_builder_build')
  if (res?.ok) toast.success(`已从已装工坊模组构建 ${res.entries} 条 → ${res.output_path}`)
  else if (res?.error) toast.error(res.error.message)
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
  void loadDbSources()
  void modStore.gitSourceList()
})
</script>
