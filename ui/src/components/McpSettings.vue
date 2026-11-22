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
    </div>
    <!-- 服务开关 -->
    <section v-show="mcpTab === 'service'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">MCP HTTP 服务</h4>
      <div class="flex items-center gap-3">
        <button
          type="button"
          class="rounded-md px-3 py-1.5 text-xs font-bold"
          :class="running
            ? 'bg-accent-danger/90 text-on-accent-danger hover:bg-accent-danger'
            : 'bg-accent-success text-on-accent-success hover:bg-accent-success/90'"
          @click="toggleService"
        >
          {{ running ? '停止 HTTP 服务' : '启动 HTTP 服务' }}
        </button>
        <label class="flex items-center gap-2 text-xs text-text-dim">
          端口
          <input
            v-model.number="port"
            type="number"
            min="1024"
            max="65535"
            :disabled="running"
            class="w-20 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60 disabled:opacity-50"
          />
        </label>
        <span class="text-xs" :class="running ? 'text-accent-success' : 'text-text-subtle'">
          {{ running ? `运行中 · http://127.0.0.1:${port}/mcp` : 'HTTP 未启动' }}
        </span>
      </div>
      <div class="mt-2 flex flex-wrap items-center gap-3">
        <CommonSwitch
          v-model="autostart"
          mini
          label="随应用常驻：启动 RimForge 时自动开启 HTTP 服务"
          title="开启后每次启动自动拉起 HTTP 服务，无需手动点击；端口被占用时这里会提示"
          @update:model-value="saveAutostart"
        />
        <span v-if="mcpError" class="text-[0.65rem] font-bold text-accent-danger">{{ mcpError }}</span>
      </div>
      <p class="mt-2 text-[0.65rem] text-text-subtle">仅绑定 127.0.0.1；未创建任何密钥时允许匿名只读，创建密钥后必须携带密钥访问。stdio 客户端由 Claude Desktop 等直接拉起，不受这个 HTTP 开关影响。</p>
      <div class="mt-2 flex flex-wrap items-center gap-2 rounded bg-bg-inset px-2 py-1 text-[0.65rem]">
        <span class="font-bold text-text-subtle">stdio</span>
        <span :class="stdioClients.length ? 'text-accent-success' : 'text-text-subtle'">
          {{ stdioClients.length ? `${stdioClients.length} 个客户端已连接` : '未连接' }}
        </span>
        <span v-if="stdioClients.length" class="text-text-subtle">
          PID {{ stdioClients.map((item) => item.pid).join(', ') }} · 最近活动 {{ formatTime(stdioClients[0].last_seen) }}
        </span>
        <span v-if="stdioClients.length" class="ml-auto text-text-subtle">累计调用 {{ modStore.mcp.stdio_calls || 0 }}</span>
      </div>
      <div class="mt-1 w-fit">
        <CommonSwitch
          v-model="stopStdioOnExit"
          mini
          label="退出 RimForge 时结束后台 stdio 进程"
          title="关闭 RimForge 主窗口时，结束本安装目录启动的 RimForge.exe serve-mcp 进程"
          @update:model-value="saveStopStdio"
        />
      </div>
    </section>

    <!-- 连接日志 -->
    <section v-show="mcpTab === 'logs'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">连接日志（最近 200 条）</h4>
        <button type="button" class="ml-auto text-[0.65rem] text-text-dim underline hover:text-text-main" @click="loadEvents">刷新</button>
        <button v-if="mcpEvents.length" type="button" class="text-[0.65rem] text-text-subtle underline hover:text-text-main" @click="clearEvents">清空</button>
      </div>
      <p v-if="!mcpEvents.length" class="text-xs text-text-subtle">暂无连接层事件。服务启停、端口占用、客户端被拒（密钥无效）会记录在这里；工具调用的明细在下方审计区。</p>
      <ul v-else class="max-h-56 space-y-0.5 overflow-y-auto font-mono text-[0.65rem] leading-4">
        <li v-for="(item, index) in mcpEvents" :key="index" class="flex gap-2">
          <span class="shrink-0 text-text-subtle">{{ formatTime(item.ts) }}</span>
          <span
            class="w-8 shrink-0 font-bold"
            :class="item.level === 'error' ? 'text-accent-danger' : item.level === 'warn' ? 'text-accent-warn' : 'text-text-dim'"
          >{{ item.level === 'error' ? '错误' : item.level === 'warn' ? '警告' : '信息' }}</span>
          <span class="min-w-0 break-all text-text-dim">{{ item.message }}</span>
        </li>
      </ul>
    </section>

    <!-- 密钥管理 -->
    <section v-show="mcpTab === 'keys'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">客户端密钥</h4>
      <div class="mb-2 flex items-center gap-1.5">
        <input
          v-model="newKeyName"
          type="text"
          placeholder="客户端名称，如 Claude Desktop"
          class="w-48 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
        />
        <select v-model="newKeyScope" class="rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none">
          <option value="read">只读</option>
          <option value="write">读写</option>
        </select>
        <button
          type="button"
          class="ml-auto rounded-md bg-accent-primary/90 px-2 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
          @click="createKey"
        >
          新建密钥
        </button>
      </div>
      <div v-if="createdKey" class="mb-2 rounded-md border border-accent-warn/40 bg-accent-warn/10 p-2 text-xs">
        <p class="text-accent-warn">密钥已保存到本机密钥库，下方列表随时可复制：</p>
        <code class="mt-1 block break-all font-mono text-text-main">{{ createdKey }}</code>
        <div class="mt-1 flex gap-2">
          <button type="button" class="text-[0.65rem] text-accent-cool underline" @click="copyPlaintext">复制密钥</button>
          <button type="button" class="text-[0.65rem] text-text-subtle underline" @click="createdKey = ''">我已保存</button>
        </div>
      </div>
      <table v-if="keys.length" class="w-full text-xs">
        <thead>
          <tr class="text-left text-text-subtle">
            <th class="py-1">名称</th>
            <th>作用域</th>
            <th>创建时间</th>
            <th>最近使用</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="key in keys" :key="key.id" class="border-t border-border-base/50">
            <td class="py-1.5 text-text-main">{{ key.name }}<span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ key.id.slice(0, 8) }}</span></td>
            <td>{{ key.scopes.includes('write') ? '读写' : '只读' }}</td>
            <td class="text-text-subtle">{{ formatTime(key.created_at) }}</td>
            <td class="text-text-subtle">{{ key.last_used_at ? formatTime(key.last_used_at) : '从未' }}</td>
            <td class="text-right">
              <button v-if="key.plaintext" type="button" class="mr-2 text-accent-cool underline" @click="copyKey(key.plaintext)">复制</button>
              <button v-if="key.active" type="button" class="text-accent-danger underline" @click="revoke(key)">吊销</button>
              <span v-else class="text-text-disabled">已吊销{{ revokedRemain(key) > 0 ? ` · ${revokedRemain(key)}s 后移除` : '' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="text-xs text-text-subtle">尚无客户端密钥。创建后客户端凭密钥连接；未创建密钥时服务允许匿名只读。吊销的密钥 60 秒后自动删除。</p>
    </section>

    <!-- 客户端配置片段 -->
    <section v-show="mcpTab === 'clients'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex flex-wrap items-center gap-2">
        <h4 class="text-xs font-bold text-text-dim">客户端配置</h4>
        <span class="text-[0.6rem] text-text-subtle">密钥只用于本机生成片段，不写盘</span>
      </div>
      <div class="mb-2 flex flex-wrap items-center gap-2 rounded-md border border-border-base bg-bg-inset p-2">
        <label for="mcp-config-key" class="text-[0.65rem] text-text-subtle">客户端密钥</label>
        <input
          id="mcp-config-key"
          v-model="configKey"
          type="text"
          placeholder="rfk_…（新建密钥后自动填入）"
          class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-deep px-2 py-1 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
        />
        <button
          v-if="createdKey && configKey !== createdKey"
          type="button"
          class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover"
          @click="configKey = createdKey"
        >用刚创建的密钥</button>
        <button
          v-if="configKey"
          type="button"
          class="rounded px-2 py-1 text-[0.65rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="configKey = ''"
        >清空</button>
      </div>
      <p v-if="!configKey" class="mb-2 text-[0.6rem] leading-4 text-accent-warn">
        还没填密钥：片段里是 rfk_… 占位符。创建密钥后会自动填入；也可以把已有的 rfk_ 密钥粘进来。
      </p>
      <div class="space-y-2">
        <div v-for="client in snippets" :key="client.name" class="rounded-md border border-border-base bg-bg-inset p-2">
          <div class="mb-1 flex flex-wrap items-center gap-2">
            <span class="text-xs font-bold text-text-dim">{{ client.name }}</span>
            <span v-if="client.hint" class="text-[0.6rem] text-text-subtle">{{ client.hint }}</span>
            <button type="button" class="ml-auto text-[0.65rem] text-accent-cool underline" @click="copy(client.text)">复制</button>
          </div>
          <pre class="overflow-x-auto text-[0.65rem] leading-4 text-text-dim">{{ client.text }}</pre>
          <p v-if="client.note" class="mt-1 text-[0.6rem] leading-4 text-text-subtle">{{ client.note }}</p>
        </div>
      </div>
      <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">
        HTTP 统一用请求头 <code class="font-mono">Authorization: Bearer rfk_…</code>；密钥明文保存在本机密钥库，列表里随时可复制，丢失不必重建。
        每个客户端改完配置都要重启或重连。
      </p>
    </section>

    <!-- 审计 -->
    <section v-show="mcpTab === 'audit'" class="rounded-md border border-border-base bg-bg-muted p-3">
      <div class="mb-2 flex items-center">
        <h4 class="text-xs font-bold text-text-dim">调用审计（最近 20 条）</h4>
        <button type="button" class="ml-auto text-[0.65rem] text-text-dim underline hover:text-text-main" @click="modStore.getAudit()">刷新</button>
      </div>
      <p v-if="!modStore.audit.length" class="text-xs text-text-subtle">暂无调用记录。HTTP 服务每次工具调用都会记录在这里。</p>
      <table v-else class="w-full text-xs">
        <thead>
          <tr class="text-left text-[0.65rem] text-text-subtle">
            <th class="py-1">时间</th>
            <th>工具</th>
            <th>客户端</th>
            <th>耗时</th>
            <th>结果</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in modStore.audit" :key="index" class="border-t border-border-base/50">
            <td class="py-1 text-text-subtle">{{ row.ts?.replace('T', ' ').slice(5, 19) }}</td>
            <td class="font-mono text-text-main">{{ row.tool }}</td>
            <td>{{ row.key }}</td>
            <td class="text-text-subtle">{{ row.ms }}ms</td>
            <td>
              <span :class="row.ok ? 'text-accent-success' : 'text-accent-danger'" :title="row.error">{{ row.ok ? '成功' : '失败' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { useConfirmStore } from '../stores/confirm'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import CommonSwitch from './CommonSwitch.vue'
import TabButton from './TabButton.vue'

const modStore = useModStore()
const confirm = useConfirmStore()

// MCP 页子页签:服务 / 密钥 / 客户端配置 / 日志 / 审计,分区展示不再一长页
const mcpTabs = [
  { id: 'service', label: '服务' },
  { id: 'keys', label: '密钥' },
  { id: 'clients', label: '客户端配置' },
  { id: 'logs', label: '日志' },
  { id: 'audit', label: '审计' },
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
const mcpError = computed(() => modStore.mcp.error || '')
const stdioClients = computed(() => modStore.mcp.stdio_clients || [])
const keys = computed(() => modStore.mcpKeys)

const authHeader = computed(() => `Bearer ${configKey.value.trim() || 'rfk_...'}`)
const httpUrl = computed(() => `http://127.0.0.1:${port.value}/mcp`)

const snippets = computed(() => [
  {
    name: 'Claude Desktop（stdio）',
    hint: '不需要 HTTP 密钥',
    text: JSON.stringify(
      { mcpServers: { rimforge: { command: launch.value.command, args: launch.value.args } } },
      null,
      2
    ),
    note: 'stdio 直接拉起本机进程；如需密钥校验，在 args 末尾加 "--key" 和 rfk_ 密钥，但 stdio 只授只读 scope。',
  },
  {
    name: 'Cursor（HTTP）',
    hint: '~/.cursor/mcp.json',
    text: JSON.stringify(
      { mcpServers: { rimforge: { url: httpUrl.value, headers: { Authorization: authHeader.value } } } },
      null,
      2
    ),
    note: 'Cursor 的 url 走 Streamable HTTP；headers 必须原样保留。',
  },
  {
    name: 'Cherry Studio（HTTP）',
    hint: '新建 MCP 服务器 → JSON',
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
    note: '类型必须是 streamableHttp；整段贴进 JSON 模式即可。',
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
    note: 'VS Code 用 servers 而不是 mcpServers，type 是 http。',
  },
  {
    name: 'Claude Code（HTTP）',
    hint: '终端一行命令',
    text: `claude mcp add --transport http rimforge ${httpUrl.value} --header "Authorization: ${authHeader.value}"`,
    note: '如果本机没有 claude 命令，先安装 Claude Code 再执行。',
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
  if (res?.ok === false && res?.error) toast.error(res.error.message || 'HTTP 服务启动失败')
  await modStore.mcpRefreshStatus()
}

async function saveStopStdio() {
  await modStore.saveSetting('stop_stdio_on_exit', stopStdioOnExit.value)
}

async function createKey() {
  const name = newKeyName.value.trim()
  if (!name) {
    toast.warning('请先填写客户端名称')
    return
  }
  const res = await modStore.mcpCreateKey(name, newKeyScope.value)
  if (res?.ok) {
    createdKey.value = res.plaintext
    configKey.value = res.plaintext
    newKeyName.value = ''
  }
}

async function revoke(key) {
  const ok = await confirm.ask({
    title: `吊销「${key.name}」的密钥？`,
    message: '该客户端将立即失去访问权。',
    confirmLabel: '吊销',
    danger: true,
  })
  if (!ok) return
  await modStore.mcpRevokeKey(key.id)
}

async function copyPlaintext() {
  try {
    await navigator.clipboard.writeText(createdKey.value)
    toast.success('密钥已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

async function copyKey(plaintext) {
  try {
    await navigator.clipboard.writeText(plaintext)
    toast.success('密钥已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success('配置片段已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>
