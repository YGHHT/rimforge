<template>
  <!-- 数据库来源配置(RimSort 设置→数据库 同构页):应用≠立即更新;none=停用,已装数据保留 -->
  <div class="space-y-2 text-xs">
    <div class="rounded-md border border-border-base bg-bg-muted px-3 py-2 text-[0.65rem] text-text-subtle">
      与 RimSort「设置 → 数据库」同构：每库四来源（无 / GitHub / 网址 / 本地文件）。
      「应用」只保存配置不下载（所以徽标不动）；「立即更新」按已应用配置下载/重载。
      GitHub 直连失败自动回退镜像源。同库换源后条数基本不变——数据同源，变的只是取数管道。
    </div>
    <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-surface">
      <div v-for="row in rows" :key="row.name" class="px-3 py-2.5">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-xs font-bold">{{ row.label }}</span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem]" :class="row.installed ? 'text-accent-success' : 'text-text-subtle'">
            {{ row.installed ? `已加载 ${row.entry_count} 条` : '未加载' }}
          </span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] text-text-subtle" :title="`最近一次成功加载的来源`">
            {{ row.installed ? `来源：${row.source_host || '—'}` : '' }}
          </span>
          <span v-if="row.dirty" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn">未应用</span>
          <select v-model="row.mode" class="ml-auto rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.65rem]" @change="row.dirty = true">
            <option value="none">无（停用）</option>
            <option value="github">GitHub 仓库</option>
            <option value="url">网址（zip 直链）</option>
            <option value="local">本地文件</option>
          </select>
        </div>
        <div class="mt-1.5 flex flex-wrap items-center gap-1.5">
          <input
            v-if="row.mode === 'url'"
            v-model="row.url"
            placeholder="https://.../xxx.zip 直链"
            class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <input
            v-else-if="row.mode === 'github'"
            v-model="row.repo"
            placeholder="owner/repo，如 RimSort/Community-Rules-Database"
            class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <input
            v-else-if="row.mode === 'local'"
            v-model="row.local"
            :placeholder="row.name === 'community_rules' ? 'communityRules.json / zip 完整路径' : row.name === 'mod_names' ? 'modNames.json（{packageId: {name: 中文名}}）完整路径' : '数据 JSON / zip 完整路径'"
            class="min-w-0 flex-1 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <p v-else class="min-w-0 flex-1 text-[0.65rem] text-text-subtle">库视为不存在；已下载数据保留，随时可切回。</p>
          <button
            type="button"
            class="flex items-center gap-1 rounded bg-accent-primary px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary/90 disabled:opacity-40"
            :disabled="row.mode === 'none' || !row.dirty"
            title="只保存配置，不下载"
            @click="applySource(row)"
          ><AppIcon name="check" :size="11" />应用</button>
          <button
            type="button"
            class="flex items-center gap-1 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80 disabled:opacity-40"
            :disabled="row.mode === 'none' || row.dirty"
            :title="row.dirty ? '先应用配置' : (row.mode === 'none' ? '已停用' : '按已应用配置触发下载/重载')"
            @click="updateSource(row)"
          ><AppIcon name="download" :size="11" />立即更新</button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 设置页「数据库」页签主体:来源配置从补全页迁入(RimSort 设置对话框同构),
// 社区规则库与四外部库共用 db_sources.json(键 = 库名 / community_rules)。
import { onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import AppIcon from './AppIcon.vue'

const modStore = useModStore()
const rows = ref([])

const LABELS = {
  community_rules: '社区规则数据库',
  workshop_db: 'Steam 创意工坊数据库',
  use_this_instead: '「替代为此」数据库',
  no_version_warning: '「无版本警告」数据库',
  rimworld_versions: 'RimWorld 版本数据库',
  mod_names: '模组译名库',
}

function hostOf(url) {
  try {
    return new URL(url).host
  } catch {
    return ''
  }
}

function mkRow(source, status) {
  return reactive({
    name: source.name,
    label: LABELS[source.name] || source.name,
    mode: source.mode || 'url',
    url: source.url || '',
    repo: source.repo || '',
    local: source.local || '',
    dirty: false,
    installed: !!status.installed,
    entry_count: status.entry_count ?? 0,
    // 最近一次成功加载的来源 host(meta.url):本地模式显示「本地」
    source_host: source.mode === 'local' || source.local ? '本地' : hostOf(status.url),
  })
}

async function load() {
  const [external, rules, statusRes] = await Promise.all([
    call('external_db_sources'),
    call('rules_db_sources'),
    modStore.externalDbsStatus(),
  ])
  const statusMap = {}
  for (const item of statusRes?.items || []) statusMap[item.name] = item
  const community = (rules?.items || [])[0] || { name: 'community_rules', mode: 'url' }
  // rules_db_status 直接返回状态字段(无 ok 包装),不可用 ?.ok 判空
  const communityStatus = await call('rules_db_status')
  const order = ['community_rules', 'workshop_db', 'use_this_instead', 'no_version_warning', 'rimworld_versions', 'mod_names']
  const byName = {
    community_rules: mkRow(community, communityStatus || {}),
    ...(external?.items || []).reduce((acc, item) => {
      acc[item.name] = mkRow(item, statusMap[item.name] || {})
      return acc
    }, {}),
  }
  rows.value = order.map((name) => byName[name]).filter(Boolean)
}

async function applySource(row) {
  const res = row.name === 'community_rules'
    ? await call('rules_db_configure', row.mode, row.url, row.repo, row.local)
    : await call('external_db_configure', row.name, row.mode, row.url, row.repo, row.local)
  if (res?.ok) {
    row.dirty = false
    toast.success(`${row.label} 来源已应用（${modeLabel(row.mode)}）；「立即更新」才会下载`)
    await load()
  } else if (res?.error) toast.error(res.error.message)
}

async function updateSource(row) {
  const res = row.name === 'community_rules'
    ? await call('rules_db_update')
    : await modStore.externalDbUpdate(row.name)
  if (res?.ok) {
    await load()
    const fresh = rows.value.find((item) => item.name === row.name)
    toast.success(`${row.label} 已更新：已加载 ${fresh?.entry_count ?? '?'} 条（同一上游数据条数基本不变，属正常）`)
  } else if (res?.error) toast.error(res.error.message)
}

function modeLabel(mode) {
  return { none: '无', github: 'GitHub', url: '网址', local: '本地文件' }[mode] || mode
}

onMounted(load)
</script>
