<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <div class="flex items-center gap-2 rounded-md border border-border-base bg-bg-surface px-3 py-2">
      <span class="text-xs font-bold">{{ t('补全') }}</span>
      <span class="text-[0.65rem] text-text-subtle">{{ t('缺失依赖 → 来源建议（工坊 / GitHub）') }}</span>
      <GuideLink tutorial="dependencies" class="ml-auto" :title="t('缺依赖与补全引导')" />
      <button data-tour="supplement-analyze" class="flex items-center gap-1 rounded bg-bg-active px-3 py-1 text-[0.7rem] font-bold hover:opacity-80" @click="analyze"><AppIcon name="search" :size="12" />{{ t('分析') }}</button>
    </div>

    <!-- 来源配置已迁至 设置 → 数据库(RimSort 设置对话框同构);此处保留去向指引 -->
    <div class="rounded-md border border-border-base bg-bg-surface px-3 py-2 text-[0.65rem] text-text-subtle"> {{ t('数据库来源配置已移至') }} <button type="button" class="font-bold text-accent-cool underline" @click="goDbSettings">{{ t('设置 → 数据库') }}</button> {{ t('（无 / GitHub / 网址 / 本地文件 四来源，「应用」与「立即更新」分离）；本页保留缺失依赖与来源建议。') }} </div>

    <div data-tour="supplement-missing" class="rounded-md border border-border-base bg-bg-surface">
      <div class="border-b border-border-base px-3 py-2 text-xs font-bold">{{ t('缺失依赖（') }}{{ missing.length }}）</div>
      <div class="overflow-auto">
        <table class="w-full text-[0.7rem]">
          <thead class="text-left text-text-subtle">
            <tr><th class="px-3 py-1.5">{{ t('缺失的包 ID') }}</th><th>{{ t('被这些模组依赖') }}</th><th>{{ t('来源建议') }}</th><th></th></tr>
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
                >{{ t('Steam 工坊搜索') }}</a>
                <a
                  class="ml-2 text-accent-cool hover:underline"
                  :href="githubSearchUrl(entry.package_id)"
                  @click.prevent="openUrl(githubSearchUrl(entry.package_id))"
                >GitHub</a>
              </td>
              <td class="text-right text-text-subtle">{{ isInstalled(entry.package_id) ? t('已安装未启用') : t('未安装') }}</td>
            </tr>
          </tbody>
        </table>
        <div v-if="!missing.length" class="py-8 text-center text-[0.7rem] text-text-subtle">{{ t('没有缺失依赖，或尚未分析') }}</div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="flex items-center gap-2 text-[0.65rem] text-text-subtle">
        <span class="text-xs font-bold text-text-dim">Use This Instead</span>
        <span>{{ t('替代推荐在「更新」页的「数据库」中加载。') }}</span>
        <button class="ml-auto flex shrink-0 items-center gap-1 rounded bg-bg-muted px-2 py-0.5 hover:bg-bg-hover" @click="ui.navigate('updates')">{{ t('前往更新页') }}<AppIcon name="chevron-right" :size="11" /></button>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">{{ t('工坊 DB 构建器') }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ t('RimSort database_builder 语义:比较两份工坊 DB 依赖差异 / 合并 A ← B / 从已装模组构建草稿') }}</span>
        <button type="button" class="ml-auto shrink-0 text-[0.65rem] text-accent-cool underline" @click="modStore.openExportsDir()">{{ t('打开导出目录') }}</button>
      </div>
      <div class="grid grid-cols-1 gap-1.5 md:grid-cols-2">
        <input v-model="dbPathA" :placeholder="t('DB A 路径（待更新）,如 data/external_dbs/workshop_db.json')" class="rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" />
        <input v-model="dbPathB" :placeholder="t('DB B 路径（比较源）')" class="rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]" />
      </div>
      <div class="mt-1.5 flex flex-wrap gap-1">
        <button type="button" class="flex items-center gap-1 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80" @click="compareDatabases"><AppIcon name="scan" :size="11" />{{ t('比较 A / B') }}</button>
        <button type="button" class="flex items-center gap-1 rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] font-bold hover:bg-bg-hover" @click="mergeDatabases"><AppIcon name="download" :size="11" />{{ t('合并 A ← B') }}</button>
        <button type="button" class="flex items-center gap-1 rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] font-bold hover:bg-bg-hover" @click="buildDatabase"><AppIcon name="box" :size="11" />{{ t('从已装工坊模组构建') }}</button>
      </div>
      <div v-if="dbReport" class="mt-2 rounded bg-bg-deep p-2 text-[0.65rem]">
        <p class="font-bold"> {{ t('差异') }} {{ dbReport.discrepancy_count }} {{ t('项 · A 共') }} {{ dbReport.entries_a }} {{ t('条 · B 共') }} {{ dbReport.entries_b }} {{ t('条') }} </p>
        <p v-if="!dbReport.discrepancy_count" class="mt-1 text-text-subtle">{{ t('两份 DB 的依赖数据一致。') }}</p>
        <div class="mt-1 max-h-48 overflow-auto">
          <div v-for="item in dbReport.details.slice(0, 50)" :key="item.package_id" class="mb-1 font-mono">
            <span class="text-text-dim">{{ item.package_id }}</span>
            <span v-if="item.only_in_a.length" class="ml-1 text-accent-primary">{{ t('仅A:') }}{{ item.only_in_a.join(',') }}</span>
            <span v-if="item.only_in_b.length" class="ml-1 text-accent-cool">{{ t('仅B:') }}{{ item.only_in_b.join(',') }}</span>
          </div>
          <p v-if="dbReport.details.length > 50" class="text-text-subtle">{{ t('…其余') }} {{ dbReport.details.length - 50 }} {{ t('项省略,完整报告见导出目录。') }}</p>
        </div>
      </div>
    </div>

    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">{{ t('Git 来源安装') }}</span>
        <span class="text-[0.65rem] text-text-subtle">{{ t('GitHub / GitLab / GitGud release 或 zip 直链，部署到本地 Mods') }}</span>
      </div>
      <div class="grid grid-cols-[120px_110px_1fr_1fr_auto] gap-1.5">
        <input v-model="srcName" :placeholder="t('名称')" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <select v-model="srcKind" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 text-[0.65rem] text-text-main outline-none">
          <option value="github">GitHub</option>
          <option value="gitlab">GitLab</option>
          <option value="gitgud">GitGud</option>
          <option value="url">{{ t('zip 直链') }}</option>
        </select>
        <input v-model="srcRepo" :placeholder="t('owner/repo 或 release zip 直链')" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <input v-model="srcUrl" :placeholder="t('kind=url 时的直链（可选）')" class="rounded border border-border-base bg-bg-inset px-2 py-1.5 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
        <button class="flex items-center gap-1 rounded bg-accent-primary/90 px-3 py-1.5 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="installSource"><AppIcon name="download" :size="12" />{{ t('安装') }}</button>
      </div>
      <div v-for="source in modStore.gitSources" :key="source.name" class="mt-1.5 flex items-center gap-2 rounded border border-border-base bg-bg-muted px-2 py-1 text-[0.65rem]">
        <span class="font-bold">{{ source.name }}</span>
        <span class="text-text-subtle">{{ source.kind }} · {{ source.repo }} · {{ source.resolved_tag }}</span>
        <button class="ml-auto flex items-center gap-1 text-accent-danger underline" @click="removeSource(source.name)"><AppIcon name="trash" :size="11" />{{ t('卸载并删除文件') }}</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import { useConfirmStore } from '../stores/confirm'
import AppIcon from '../components/AppIcon.vue'
import GuideLink from '../components/GuideLink.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

function goDbSettings() {
  ui.navigate('settings')
  ui.settingsTab = 'databases'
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
  if (!missing.value.length) toast.info(t('当前启用列表未发现缺失依赖'))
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
    toast.warning(t('请填写 A / B 两份 DB 的路径'))
    return
  }
  const res = await call('db_builder_compare', dbPathA.value.trim(), dbPathB.value.trim())
  if (res?.ok) {
    dbReport.value = res.report
    toast.info(t('比较完成:差异 {n0} 项', { n0: res.report.discrepancy_count }))
  } else if (res?.error) toast.error(res.error.message)
}

async function mergeDatabases() {
  if (!dbPathA.value.trim() || !dbPathB.value.trim()) {
    toast.warning(t('请填写 A / B 两份 DB 的路径'))
    return
  }
  const res = await call('db_builder_merge', dbPathA.value.trim(), dbPathB.value.trim())
  if (res?.ok) toast.success(t('已合并 {n0} 条 → {n1}', { n0: res.entries, n1: res.output_path }))
  else if (res?.error) toast.error(res.error.message)
}

async function buildDatabase() {
  const res = await call('db_builder_build')
  if (res?.ok) toast.success(t('已从已装工坊模组构建 {n0} 条 → {n1}', { n0: res.entries, n1: res.output_path }))
  else if (res?.error) toast.error(res.error.message)
}

async function installSource() {
  if (!srcName.value.trim() || !srcRepo.value.trim()) {
    toast.warning(t('名称与来源都不能为空'))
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
    title: t('卸载来源「{n0}」并删除文件？', { n0: name }),
    message: t('会删除该来源部署到本地 Mods 目录的模组文件，删除后无法从本页恢复。'),
    confirmLabel: t('卸载'),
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
