<template>
  <div class="space-y-4">
    <!-- 子页签:五个区块分区展示,不再一长页堆叠 -->
    <div class="flex gap-1 overflow-x-auto border-b border-border-base pb-1">
      <TabButton
        v-for="tab in mcpTabs"
        :key="tab.id"
        :active="mcpTab === tab.id"
        @click="mcpTab = tab.id"
      >
        {{ tab.label }}
      </TabButton>
      <GuideLink tutorial="ai-sort" class="ml-auto shrink-0 self-center" :title="t('MCP 与 AI 排序引导')" />
    </div>
    <!-- 服务开关 -->
    <section v-show="mcpTab === 'service'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">{{ t('MCP HTTP 服务') }}</h4>
      <div class="flex items-center gap-3">
        <button
          type="button"
          class="rounded-md px-3 py-1.5 text-xs font-bold"
          :class="running
            ? 'bg-accent-danger/90 text-on-accent-danger hover:bg-accent-danger'
            : 'bg-accent-success text-on-accent-success hover:bg-accent-success/90'"
          @click="toggleService"
        >
          {{ running ? t('停止 HTTP 服务') : t('启动 HTTP 服务') }}
        </button>
        <label class="flex items-center gap-2 text-xs text-text-dim"> {{ t('端口') }} <input
            v-model.number="port"
            type="number"
            min="1024"
            max="65535"
            :disabled="running"
            class="w-20 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60 disabled:opacity-50"
          />
        </label>
        <span class="text-xs" :class="running ? 'text-accent-success' : 'text-text-subtle'">
          {{ running ? t('运行中 · http://127.0.0.1:{n0}/mcp', { n0: port }) : t('HTTP 未启动') }}
        </span>
      </div>
      <div class="mt-2 flex flex-wrap items-center gap-3">
        <CommonSwitch
          v-model="autostart"
          mini
          :label="t('随应用常驻：启动 RimForge 时自动开启 HTTP 服务')"
          :title="t('开启后每次启动自动拉起 HTTP 服务，无需手动点击；端口被占用时这里会提示')"
          @update:model-value="saveAutostart"
        />
        <span v-if="mcpError" class="text-[0.65rem] font-bold text-accent-danger">{{ mcpError }}</span>
      </div>
      <p class="mt-2 text-[0.65rem] text-text-subtle">{{ t('仅绑定 127.0.0.1；未创建任何密钥时允许匿名只读，创建密钥后必须携带密钥访问。stdio 客户端由 Claude Desktop 等直接拉起，不受这个 HTTP 开关影响。') }}</p>
      <div class="mt-2 flex flex-wrap items-center gap-2 rounded bg-bg-inset px-2 py-1 text-[0.65rem]">
        <span class="font-bold text-text-subtle">stdio</span>
        <span :class="stdioClients.length ? 'text-accent-success' : 'text-text-subtle'">
          {{ stdioClients.length ? t('{n0} 个客户端已连接', { n0: stdioClients.length }) : t('未连接') }}
        </span>
        <span v-if="stdioClients.length" class="text-text-subtle">
          PID {{ stdioClients.map((item) => item.pid).join(', ') }} {{ t('· 最近活动') }} {{ formatTime(stdioClients[0].last_seen) }}
        </span>
        <span v-if="stdioClients.length" class="ml-auto text-text-subtle">{{ t('累计调用') }} {{ modStore.mcp.stdio_calls || 0 }}</span>
      </div>
      <div class="mt-1 w-fit">
        <CommonSwitch
          v-model="stopStdioOnExit"
          mini
          :label="t('退出 RimForge 时结束后台 stdio 进程')"
          :title="t('关闭 RimForge 主窗口时，结束本安装目录启动的 RimForge.exe serve-mcp 进程')"
          @update:model-value="saveStopStdio"
        />
      </div>
    </section>

    <!-- 连接日志 -->
    <section v-show="mcpTab === 'logs'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">{{ t('连接日志（最近 200 条）') }}</h4>
        <button type="button" class="ml-auto text-[0.65rem] text-text-dim underline hover:text-text-main" @click="loadEvents">{{ t('刷新') }}</button>
        <button v-if="mcpEvents.length" type="button" class="text-[0.65rem] text-text-subtle underline hover:text-text-main" @click="clearEvents">{{ t('清空') }}</button>
      </div>
      <p v-if="!mcpEvents.length" class="text-xs text-text-subtle">{{ t('暂无连接层事件。服务启停、端口占用、客户端被拒（密钥无效）会记录在这里；工具调用的明细在下方审计区。') }}</p>
      <ul v-else class="max-h-56 space-y-0.5 overflow-y-auto font-mono text-[0.65rem] leading-4">
        <li v-for="(item, index) in mcpEvents" :key="index" class="flex gap-2">
          <span class="shrink-0 text-text-subtle">{{ formatTime(item.ts) }}</span>
          <span
            class="w-8 shrink-0 font-bold"
            :class="item.level === 'error' ? 'text-accent-danger' : item.level === 'warn' ? 'text-accent-warn' : 'text-text-dim'"
          >{{ item.level === 'error' ? t('错误') : item.level === 'warn' ? t('警告') : t('信息') }}</span>
          <span class="min-w-0 break-all text-text-dim">{{ item.message }}</span>
        </li>
      </ul>
    </section>

    <!-- 密钥管理 -->
    <section v-show="mcpTab === 'keys'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">{{ t('客户端密钥') }}</h4>
      <div class="mb-2 w-fit">
        <CommonSwitch
          v-model="keepPlaintext"
          mini
          :label="t('允许再次复制密钥（明文落盘）')"
          :title="t('关闭后:新建密钥只在创建时显示一次;已存密钥的明文不受影响')"
          @update:model-value="saveKeepPlaintext"
        />
      </div>
      <div class="mb-2 flex items-center gap-1.5">
        <input
          v-model="newKeyName"
          type="text"
          :placeholder="t('客户端名称，如 Claude Desktop')"
          class="w-48 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
        />
        <select v-model="newKeyScope" class="rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none">
          <option value="read">{{ t('只读') }}</option>
          <option value="write">{{ t('读写') }}</option>
        </select>
        <button
          type="button"
          class="ml-auto rounded-md bg-accent-primary/90 px-2 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
          @click="createKey"
        > {{ t('新建密钥') }} </button>
      </div>
      <div v-if="createdKey" class="mb-2 rounded-md border border-accent-warn/40 bg-accent-warn/10 p-2 text-xs">
        <p class="text-accent-warn">{{ t('密钥已保存到本机密钥库，下方列表随时可复制：') }}</p>
        <code class="mt-1 block break-all font-mono text-text-main">{{ createdKey }}</code>
        <div class="mt-1 flex gap-2">
          <button type="button" class="text-[0.65rem] text-accent-cool underline" @click="copyPlaintext">{{ t('复制密钥') }}</button>
          <button type="button" class="text-[0.65rem] text-text-subtle underline" @click="createdKey = ''">{{ t('我已保存') }}</button>
        </div>
      </div>
      <table v-if="keys.length" class="w-full text-xs">
        <thead>
          <tr class="text-left text-text-subtle">
            <th class="py-1">{{ t('名称') }}</th>
            <th>{{ t('作用域') }}</th>
            <th>{{ t('创建时间') }}</th>
            <th>{{ t('最近使用') }}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="key in keys" :key="key.id" class="border-t border-border-base/50">
            <td class="py-1.5 text-text-main">{{ key.name }}<span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ key.id.slice(0, 8) }}</span></td>
            <td>{{ key.scopes.includes('write') ? t('读写') : t('只读') }}</td>
            <td class="text-text-subtle">{{ formatTime(key.created_at) }}</td>
            <td class="text-text-subtle">{{ key.last_used_at ? formatTime(key.last_used_at) : t('从未') }}</td>
            <td class="text-right">
              <button v-if="key.plaintext" type="button" class="mr-2 text-accent-cool underline" @click="copyKey(key.plaintext)">{{ t('复制') }}</button>
              <button v-if="key.active" type="button" class="text-accent-danger underline" @click="revoke(key)">{{ t('吊销') }}</button>
              <span v-else class="text-text-disabled">{{ t('已吊销') }}{{ revokedRemain(key) > 0 ? t(' · {n0}s 后移除', { n0: revokedRemain(key) }) : '' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="text-xs text-text-subtle">{{ t('尚无客户端密钥。创建后客户端凭密钥连接；未创建密钥时服务允许匿名只读。吊销的密钥 60 秒后自动删除。') }}</p>
    </section>

    <!-- 工具与权限:把权限分层摆到明面上(只读 / 草稿写入 / 应用与回滚) -->
    <section v-show="mcpTab === 'tools'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">{{ t('工具与权限') }}</h4>
        <span class="text-[0.6rem] text-text-subtle">
          {{ t('只读 {n0} 个 · 草稿写入 {n1} 个 · 应用与回滚 {n2} 个（仅 UI）', { n0: counts.read, n1: counts.write, n2: counts.admin }) }}
        </span>
        <button type="button" class="ml-auto text-[0.65rem] text-text-dim underline hover:text-text-main" @click="loadCatalog">{{ t('刷新') }}</button>
      </div>
      <p class="mb-2 text-[0.6rem] leading-4 text-text-subtle">
        {{ t('权限按 key 的作用域逐请求校验；只读 key 在 tools/list 里就看不到写工具。stdio 永不给 write。') }}
      </p>
      <div class="space-y-2">
        <div v-for="tier in catalogTiers" :key="tier.id" class="rounded-md border border-border-base bg-bg-inset p-2">
          <div class="mb-1 flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold text-text-dim">{{ tier.label }}</span>
            <span class="rounded px-1 font-mono text-[0.6rem]" :class="tier.countClass">{{ tier.count }}</span>
            <span class="min-w-0 text-[0.6rem] text-text-subtle">{{ tier.hint }}</span>
          </div>
          <ul v-if="tier.items.length" class="space-y-0.5">
            <li v-for="item in tier.items" :key="item.name" class="flex gap-2 text-[0.65rem] leading-4">
              <code class="shrink-0 font-mono text-text-main">{{ item.name }}</code>
              <span class="min-w-0 text-text-subtle">{{ item.description }}</span>
            </li>
          </ul>
          <p v-else class="text-[0.65rem] text-text-subtle">{{ tier.emptyHint }}</p>
          <div v-if="tier.id === 'admin'" class="mt-1 flex flex-wrap gap-1">
            <code v-for="name in adminReserved" :key="name" class="rounded bg-bg-deep px-1 font-mono text-[0.6rem] text-text-disabled">{{ name }}</code>
          </div>
        </div>
      </div>
    </section>

    <!-- 客户端配置片段 -->
    <section v-show="mcpTab === 'clients'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">{{ t('客户端配置') }}</h4>
        <span class="text-[0.6rem] text-text-subtle">{{ t('密钥只用于本机生成片段，不写盘') }}</span>
      </div>
      <div class="mb-2 flex flex-wrap items-center gap-2 rounded-md border border-border-base bg-bg-inset p-2">
        <label for="mcp-config-key" class="text-[0.65rem] text-text-subtle">{{ t('客户端密钥') }}</label>
        <input
          id="mcp-config-key"
          v-model="configKey"
          type="text"
          :placeholder="t('rfk_…（新建密钥后自动填入）')"
          class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-deep px-2 py-1 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        />
        <button
          v-if="createdKey && configKey !== createdKey"
          type="button"
          class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover"
          @click="configKey = createdKey"
        >{{ t('用刚创建的密钥') }}</button>
        <button
          v-if="configKey"
          type="button"
          class="rounded px-2 py-1 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="configKey = ''"
        >{{ t('清空') }}</button>
      </div>
      <p v-if="!configKey" class="mb-2 text-[0.6rem] leading-4 text-accent-warn"> {{ t('还没填密钥：片段里是 rfk_… 占位符。创建密钥后会自动填入；也可以把已有的 rfk_ 密钥粘进来。') }} </p>
      <div class="space-y-2">
        <div v-for="client in snippets" :key="client.name" class="rounded-md border border-border-base bg-bg-inset p-2">
          <div class="mb-1 flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold text-text-dim">{{ client.name }}</span>
            <span v-if="client.hint" class="text-[0.6rem] text-text-subtle">{{ client.hint }}</span>
            <button type="button" class="ml-auto text-[0.65rem] text-accent-cool underline" @click="copy(client.text)">{{ t('复制') }}</button>
          </div>
          <pre class="overflow-x-auto text-[0.65rem] leading-4 text-text-dim">{{ client.text }}</pre>
          <p v-if="client.note" class="mt-1 text-[0.6rem] leading-4 text-text-subtle">{{ client.note }}</p>
        </div>
      </div>
      <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle"> {{ t('HTTP 统一用请求头') }} <code class="font-mono">Authorization: Bearer rfk_…</code>{{ t('；密钥明文保存在本机密钥库，列表里随时可复制，丢失不必重建。 每个客户端改完配置都要重启或重连。') }} </p>
    </section>

    <!-- 审计 -->
    <section v-show="mcpTab === 'audit'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">{{ t('调用审计（最近 100 条）') }}</h4>
        <input
          v-model="auditFilter"
          type="text"
          :placeholder="t('按客户端或工具过滤')"
          class="w-40 rounded-md border border-border-base bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        />
        <button type="button" class="ml-auto text-[0.65rem] text-text-dim underline hover:text-text-main" @click="modStore.getAudit()">{{ t('刷新') }}</button>
      </div>
      <p v-if="!auditRows.length" class="text-xs text-text-subtle">
        {{ modStore.audit.length ? t('没有匹配的记录。') : t('暂无调用记录。HTTP 服务每次工具调用都会记录在这里。') }}
      </p>
      <table v-else class="w-full text-xs">
        <thead>
          <tr class="text-left text-[0.65rem] text-text-subtle">
            <th class="py-1">{{ t('时间') }}</th>
            <th>{{ t('工具') }}</th>
            <th>{{ t('客户端') }}</th>
            <th>{{ t('耗时') }}</th>
            <th>{{ t('结果') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in auditRows" :key="index" class="border-t border-border-base/50">
            <td class="py-1 text-text-subtle">{{ row.ts?.replace('T', ' ').slice(5, 19) }}</td>
            <td class="font-mono text-text-main" :title="(row.args || []).length ? t('入参：{n0}', { n0: (row.args || []).join(', ') }) : ''">{{ row.tool }}</td>
            <td>{{ row.key }}</td>
            <td class="text-text-subtle">{{ row.ms }}ms</td>
            <td>
              <span :class="row.ok ? 'text-accent-success' : 'text-accent-danger'" :title="row.error">{{ row.ok ? t('成功') : t('失败') }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<script setup>
import { inject, computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import CommonSwitch from './CommonSwitch.vue'
import GuideLink from './GuideLink.vue'
import TabButton from './TabButton.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const confirm = useConfirmStore()

// MCP 页子页签:服务 / 密钥 / 工具与权限 / 客户端配置 / 日志 / 审计
const mcpTabs = [
  { id: 'service', label: t('服务') },
  { id: 'keys', label: t('密钥') },
  { id: 'tools', label: t('工具与权限') },
  { id: 'clients', label: t('客户端配置') },
  { id: 'logs', label: t('日志') },
  { id: 'audit', label: t('审计') },
]
const mcpTab = ref('service')

const port = ref(18971)
const createdKey = ref('')
const configKey = ref('')
const launch = ref({ command: 'RimForge.exe', args: ['serve-mcp'] })
const newKeyName = ref('')
const newKeyScope = ref('read')
const stopStdioOnExit = ref(true)
const mcpEvents = ref([])

// 权限名录(来自后端 registry,不在前端重复维护工具清单)
const catalog = ref({ tiers: { read: [], write: [], admin: [] }, counts: { read: 0, write: 0, admin: 0 } })
const counts = computed(() => catalog.value.counts || { read: 0, write: 0, admin: 0 })
const auditFilter = ref('')
const auditRows = computed(() => {
  const q = auditFilter.value.trim().toLowerCase()
  if (!q) return modStore.audit
  return modStore.audit.filter((row) => `${row.tool} ${row.key}`.toLowerCase().includes(q))
})

// 过滤走服务端搜索:后端从 500 条里筛,前端只保留最近 100 条展示
let auditTimer = null
watch(auditFilter, (value) => {
  if (auditTimer) clearTimeout(auditTimer)
  auditTimer = setTimeout(() => {
    void modStore.getAudit(100, value)
  }, 250)
})

// admin 层只存在于 UI 桥:列出来是让你知道边界在哪,不是可调用的 MCP 工具
const adminReserved = ['apply_plan', 'rollback_snapshot', 'write_rules', 'toggle_mods']

const catalogTiers = computed(() => [
  {
    id: 'read',
    label: t('只读'),
    hint: t('默认权限:stdio、匿名访问都只有这一层'),
    items: catalog.value.tiers?.read || [],
    count: (catalog.value.tiers?.read || []).length,
    emptyHint: t('无'),
    countClass: 'bg-accent-success/15 text-accent-success',
  },
  {
    id: 'write',
    label: t('草稿写入'),
    hint: t('只产草稿、不落盘;你在 UI 里确认后才生效'),
    items: catalog.value.tiers?.write || [],
    count: (catalog.value.tiers?.write || []).length,
    emptyHint: t('无'),
    countClass: 'bg-accent-warn/15 text-accent-warn',
  },
  {
    id: 'admin',
    label: t('应用与回滚(仅 UI)'),
    hint: t('MCP 不暴露,密钥也不签发这一层'),
    items: catalog.value.tiers?.admin || [],
    count: (catalog.value.tiers?.admin || []).length,
    emptyHint: t('保留层:当前没有暴露给 MCP 的工具'),
    countClass: 'bg-accent-danger/15 text-accent-danger',
  },
])

async function loadCatalog() {
  const res = await call('mcp_tool_catalog')
  if (res?.tiers) catalog.value = res
}

// 吊销倒计时：每秒跳动，归零后刷新列表（后端在这次访问里物理删除过期密钥）
const nowTick = ref(0)
let tickTimer = null
let statusTimer = null
let refreshingExpired = false

onMounted(async () => {
  await modStore.mcpRefreshStatus()
  await modStore.loadSettings()
  stopStdioOnExit.value = modStore.settings?.stop_stdio_on_exit !== false
  port.value = modStore.mcp.port || 18971
  const info = await call('mcp_client_launch')
  if (info?.command) launch.value = info
  await modStore.mcpListKeys()
  await modStore.getAudit()
  await loadCatalog()
  await loadEvents()
  statusTimer = setInterval(() => {
    void modStore.mcpRefreshStatus()
    void loadEvents()
  }, 3000)
  tickTimer = setInterval(() => {
    nowTick.value = Math.floor(Date.now() / 1000)
    void maybeRefreshExpired()
  }, 1000)
})

onBeforeUnmount(() => {
  if (tickTimer) clearInterval(tickTimer)
  if (statusTimer) clearInterval(statusTimer)
  if (auditTimer) clearTimeout(auditTimer)
})

const REVOKED_TTL_SECONDS = 60

function revokedRemain(key) {
  void nowTick.value
  if (!key?.revoked_at) return 0
  const elapsed = (Date.now() - Date.parse(key.revoked_at)) / 1000
  return Math.max(0, Math.ceil(REVOKED_TTL_SECONDS - elapsed))
}

async function maybeRefreshExpired() {
  if (refreshingExpired) return
  const expired = keys.value.some((key) => !key.active && revokedRemain(key) <= 0)
  if (!expired) return
  refreshingExpired = true
  try {
    await modStore.mcpListKeys()
  } finally {
    refreshingExpired = false
  }
}

const running = computed(() => !!modStore.mcp.running)
const autostart = computed(() => !!modStore.mcp.autostart)
const keepPlaintext = computed(() => !!modStore.mcp.keep_plaintext)
const mcpError = computed(() => modStore.mcp.error || '')
const stdioClients = computed(() => modStore.mcp.stdio_clients || [])
const keys = computed(() => modStore.mcpKeys)

const authHeader = computed(() => `Bearer ${configKey.value.trim() || 'rfk_...'}`)
const httpUrl = computed(() => `http://127.0.0.1:${port.value}/mcp`)

const snippets = computed(() => [
  {
    name: 'Claude Desktop（stdio）',
    hint: t('不需要 HTTP 密钥'),
    text: JSON.stringify(
      { mcpServers: { rimforge: { command: launch.value.command, args: launch.value.args } } },
      null,
      2
    ),
    note: t('stdio 直接拉起本机进程；如需密钥校验，在 args 末尾加 "--key" 和 rfk_ 密钥，但 stdio 只授只读 scope。'),
  },
  {
    name: 'Cursor（HTTP）',
    hint: '~/.cursor/mcp.json',
    text: JSON.stringify(
      { mcpServers: { rimforge: { url: httpUrl.value, headers: { Authorization: authHeader.value } } } },
      null,
      2
    ),
    note: t('Cursor 的 url 走 Streamable HTTP；headers 必须原样保留。'),
  },
  {
    name: 'Cherry Studio（HTTP）',
    hint: t('新建 MCP 服务器 → JSON'),
    text: JSON.stringify(
      {
        mcpServers: {
          rimforge: {
            type: 'streamableHttp',
            url: httpUrl.value,
            headers: { Authorization: authHeader.value },
          },
        },
      },
      null,
      2
    ),
    note: t('类型必须是 streamableHttp；整段贴进 JSON 模式即可。'),
  },
  {
    name: 'VS Code（HTTP）',
    hint: '.vscode/mcp.json',
    text: JSON.stringify(
      {
        servers: {
          rimforge: {
            type: 'http',
            url: httpUrl.value,
            headers: { Authorization: authHeader.value },
          },
        },
      },
      null,
      2
    ),
    note: t('VS Code 用 servers 而不是 mcpServers，type 是 http。'),
  },
  {
    name: 'Claude Code（HTTP）',
    hint: t('终端一行命令'),
    text: `claude mcp add --transport http rimforge ${httpUrl.value} --header "Authorization: ${authHeader.value}"`,
    note: t('如果本机没有 claude 命令，先安装 Claude Code 再执行。'),
  },
])

async function toggleService() {
  if (running.value) await modStore.mcpStop()
  else await modStore.mcpStart(port.value)
}

// 连接层事件(Cherry Studio ServerLogBuffer 语义):服务启停/端口占用/客户端被拒
async function loadEvents() {
  const res = await call('mcp_events_list')
  if (res?.items) mcpEvents.value = res.items
}

async function clearEvents() {
  await call('mcp_events_clear')
  await loadEvents()
}

// 常驻开关(SJMCL 语义):开启立即启动并把当前端口一并持久化;失败弹错但开关保持(状态区显示原因)
async function saveAutostart(value) {
  const res = await call('mcp_set_autostart', !!value, port.value)
  if (res?.ok === false && res?.error) toast.error(res.error.message || t('HTTP 服务启动失败'))
  await modStore.mcpRefreshStatus()
}

async function saveKeepPlaintext(value) {
  const res = await call('mcp_set_keep_plaintext', !!value)
  if (res?.ok === false && res?.error) toast.error(res.error.message || t('保存失败'))
  await modStore.mcpRefreshStatus()
}

async function saveStopStdio() {
  await modStore.saveSetting('stop_stdio_on_exit', stopStdioOnExit.value)
}

async function createKey() {
  const name = newKeyName.value.trim()
  if (!name) {
    toast.warning(t('请先填写客户端名称'))
    return
  }
  const res = await modStore.mcpCreateKey(name, newKeyScope.value)
  if (res?.ok) {
    createdKey.value = res.plaintext
    configKey.value = res.plaintext
    newKeyName.value = ''
  } else if (res?.error) {
    toast.error(res.error.message || t('创建密钥失败'))
  }
}

async function revoke(key) {
  const ok = await confirm.ask({
    title: t('吊销「{n0}」的密钥？', { n0: key.name }),
    message: t('该客户端将立即失去访问权。'),
    confirmLabel: t('吊销'),
    danger: true,
  })
  if (!ok) return
  await modStore.mcpRevokeKey(key.id)
}

async function copyPlaintext() {
  try {
    await navigator.clipboard.writeText(createdKey.value)
    toast.success(t('密钥已复制'))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

async function copyKey(plaintext) {
  try {
    await navigator.clipboard.writeText(plaintext)
    toast.success(t('密钥已复制'))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success(t('配置片段已复制'))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>
