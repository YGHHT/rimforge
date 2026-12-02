<template>
  <!-- 数据库来源配置(RimSort 设置→数据库 同构页):应用≠立即更新;none=停用,已装数据保留 -->
  <div class="space-y-2 text-xs">
    <div class="rounded-md border border-border-base bg-bg-muted px-3 py-2 text-[0.65rem] text-text-subtle"> {{ t('与 RimSort「设置 → 数据库」同构：每库四来源（无 / GitHub / 网址 / 本地文件）。 「应用」只保存配置不下载（所以徽标不动）；「立即更新」按已应用配置下载/重载。 GitHub 直连失败自动回退镜像源。同库换源后条数基本不变——数据同源，变的只是取数管道。') }} </div>
    <div class="divide-y divide-border-base rounded-md border border-border-base bg-bg-surface">
      <div v-for="row in rows" :key="row.name" class="px-3 py-2.5">
        <!-- 两列:左=库名/状态/来源输入,右=来源切换/操作;不再三列平铺 -->
        <div class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1.5">
          <!-- 徽标全部锁在同一行(图1样式):nowrap + 子元素不收缩;
               容器放宽到 max-w-5xl,指纹徽标完整显示,不再 overflow 截断 -->
          <div class="flex min-w-0 flex-nowrap items-center gap-1.5 [&>*]:shrink-0">
            <span class="text-xs font-bold">{{ row.label }}</span>
            <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem]" :class="row.installed ? 'text-accent-success' : 'text-text-subtle'">
              {{ row.installed ? t('已加载 {n0} 条', { n0: row.entry_count }) : t('未加载') }}
            </span>
            <span class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] text-text-subtle" :title="row.installed ? t('最近一次成功更新：{n0}', { n0: formatDbTime(row.updated_at) || '—' }) : ''">
              {{ row.installed ? t('来源：{n0}', { n0: row.source_host || '—' }) : '' }}
            </span>
            <span v-if="row.installed && row.updated_at" class="rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] text-text-subtle" :title="t('数据库文件最近一次实际写入时间：{n0}（内容未变化时不会变）', { n0: formatDbTime(row.updated_at) })"> {{ t('落盘于') }} {{ formatDbTime(row.updated_at) }}
            </span>
            <span v-if="row.installed && row.content_hash" class="rounded px-1.5 py-0.5 font-mono text-[0.6rem]" :class="row.content_verified ? 'bg-accent-success/10 text-accent-success' : 'bg-accent-warn/15 text-accent-warn'" :title="row.content_verified ? t('内容指纹已校验，文件未被改动（sha256 前 12 位）') : t('内容与更新记录不符，文件可能被外部改动（sha256 前 12 位）')">
              {{ row.content_verified ? t('已校验') : t('有改动') }} #{{ row.content_hash }}
            </span>
            <span v-if="row.dirty" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn">{{ t('未应用') }}</span>
            <span v-if="row.stale" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn" :title="t('数据超过 7 天未更新，启动时会自动静默更新；也可点「立即更新」')">{{ t('建议更新') }}</span>
          </div>
          <select v-model="row.mode" class="rounded border border-border-base bg-bg-inset px-2 py-1 text-[0.65rem]" @change="row.dirty = true">
            <option value="none">{{ t('无（停用）') }}</option>
            <option value="github">{{ t('GitHub 仓库') }}</option>
            <option value="url">{{ t('网址（zip 直链）') }}</option>
            <option value="local">{{ t('本地文件') }}</option>
          </select>

          <input
            v-if="row.mode === 'url'"
            v-model="row.url"
            :placeholder="t('https://.../xxx.zip 直链')"
            class="min-w-0 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <input
            v-else-if="row.mode === 'github'"
            v-model="row.repo"
            :placeholder="row.repo.trim() ? t('owner/repo 或完整 URL') : (row.defaultUrl || t('owner/repo 或完整 URL'))"
            class="min-w-0 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <input
            v-else-if="row.mode === 'local'"
            v-model="row.local"
            :placeholder="row.name === 'community_rules' ? t('communityRules.json / zip 完整路径') : row.name === 'mod_names' ? t('modNames.json（{packageId: {name: 中文名}}）完整路径') : t('数据 JSON / zip 完整路径')"
            class="min-w-0 rounded border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem]"
            @input="row.dirty = true"
          />
          <p v-else class="min-w-0 text-[0.65rem] text-text-subtle">{{ t('库视为不存在；已下载数据保留，随时可切回。') }}</p>
          <div class="flex shrink-0 items-center gap-1.5">
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-accent-primary px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary/90 disabled:opacity-40"
              :disabled="row.mode === 'none' || !row.dirty"
              :title="t('只保存配置，不下载')"
              @click="applySource(row)"
            ><AppIcon name="check" :size="11" />{{ t('应用') }}</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded bg-bg-active px-2.5 py-1 text-[0.65rem] font-bold hover:opacity-80 disabled:opacity-40"
              :disabled="row.mode === 'none' || row.dirty"
              :title="row.dirty ? t('先应用配置') : (row.mode === 'none' ? t('已停用') : t('按已应用配置触发下载/重载'))"
              @click="updateSource(row)"
            ><AppIcon name="download" :size="11" />{{ t('立即更新') }}</button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 设置页「数据库」页签主体:来源配置从补全页迁入(RimSort 设置对话框同构),
// 社区规则库与四外部库共用 db_sources.json(键 = 库名 / community_rules)。
import { inject, onMounted, reactive, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import AppIcon from './AppIcon.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const rows = ref([])

const LABELS = {
  community_rules: t('社区规则数据库'),
  workshop_db: t('Steam 创意工坊数据库'),
  use_this_instead: t('「替代为此」数据库'),
  no_version_warning: t('「无版本警告」数据库'),
  rimworld_versions: t('RimWorld 版本数据库'),
  mod_names: t('模组译名库'),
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
    // GitHub 仓库完全由用户填(自己的/别人的都行),不预填、不从 URL 反推任何具体仓库名
    repo: source.repo || '',
    // github 模式没填仓库 → 用内置默认源;UI 显示中性「默认源」徽标,不写具体仓库名
    is_default: !!source.is_default,
    // 完整默认 URL 作灰色占位,不写进 repo 值(留空仍走内置默认源)
    defaultUrl: source.url || '',
    local: source.local || '',
    dirty: false,
    installed: !!status.installed,
    entry_count: status.entry_count ?? 0,
    updated_at: status.updated_at ?? 0,
    content_hash: status.content_hash || '',
    content_verified: !!status.content_verified,
    // 过期提示:local/none 模式不参与自动更新,不显示「建议更新」
    stale: !!(status.stale && !['local', 'none'].includes(source.mode)),
    // 来源徽标只看当前 mode:github/url 模式即使残留旧 local 路径也不该显示「本地」
    source_host: source.mode === 'local' ? t('本地') : source.mode === 'github' ? 'GitHub' : source.mode === 'url' ? hostOf(status.url || source.url) : '—',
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
    toast.success(t('{n0} 来源已应用（{n1}）；「立即更新」才会下载', { n0: row.label, n1: modeLabel(row.mode) }))
    await load()
  } else if (res?.error) toast.error(res.error.message)
}

async function updateSource(row) {
  // 先记下更新时间,更新后对比:是否真拉到新数据由后端 update_result 精确判定
  const res = row.name === 'community_rules'
    ? await call('rules_db_update')
    : await modStore.externalDbUpdate(row.name, true)  // 本组件下面报详细文案,store 别再报一条
  if (res?.ok) {
    await load()
    const fresh = rows.value.find((item) => item.name === row.name)
    const count = fresh?.entry_count ?? res.entry_count ?? '?'
    const kind = res.update_result || (res.up_to_date ? 'up_to_date' : '')
    const hash = res.content_hash || fresh?.content_hash || ''
    const verified = hash ? t(' · 内容指纹 #{n0}{n1}', { n0: hash, n1: res.content_verified !== false ? t('（已校验）') : '' }) : ''
    if (kind === 'up_to_date') {
      toast.info(t('{n0} 已是最新（服务器返回未变化），{n1} 条{n2}', { n0: row.label, n1: count, n2: verified }))
    } else if (kind === 'downloaded') {
      toast.success(t('{n0} 更新成功：已拉取最新数据，{n1} 条{n2}', { n0: row.label, n1: count, n2: verified }))
    } else if (kind === 'reloaded') {
      toast.success(t('{n0} 已从本地文件重新载入：{n1} 条{n2}', { n0: row.label, n1: count, n2: verified }))
    } else {
      toast.success(t('{n0} 已更新：{n1} 条{n2}', { n0: row.label, n1: count, n2: verified }))
    }
  } else if (res?.error) toast.error(res.error.message)
}

function formatDbTime(seconds) {
  const value = Number(seconds)
  if (!value) return ''
  return new Date(value * 1000).toLocaleString('zh-CN', { hour12: false })
}

function modeLabel(mode) {
  return { none: t('无'), github: 'GitHub', url: t('网址'), local: t('本地文件') }[mode] || mode
}

onMounted(load)
</script>
