<template>
  <div class="space-y-4">
    <!-- 服务开关 -->
    <section class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">MCP 服务</h4>
      <div class="flex items-center gap-3">
        <button
          type="button"
          class="rounded-md px-3 py-1.5 text-xs font-bold"
          :class="running
            ? 'bg-accent-danger/90 text-on-accent-danger hover:bg-accent-danger'
            : 'bg-accent-success text-on-accent-success hover:bg-accent-success/90'"
          @click="toggleService"
        >
          {{ running ? '停止服务' : '启动服务' }}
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
          {{ running ? `运行中 · http://127.0.0.1:${port}/mcp` : '未运行' }}
        </span>
      </div>
      <p class="mt-2 text-[0.65rem] text-text-subtle">仅绑定 127.0.0.1；未创建任何密钥时允许匿名只读，创建密钥后必须携带密钥访问。</p>
    </section>

    <!-- 密钥管理 -->
    <section class="rounded-md border border-border-base bg-bg-muted p-3">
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
        <p class="text-accent-warn">密钥仅显示一次，请立即复制：</p>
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
              <button v-if="key.active" type="button" class="text-accent-danger underline" @click="revoke(key)">吊销</button>
              <span v-else class="text-text-disabled">已吊销{{ revokedRemain(key) > 0 ? ` · ${revokedRemain(key)}s 后移除` : '' }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="text-xs text-text-subtle">尚无客户端密钥。创建后客户端凭密钥连接；未创建密钥时服务允许匿名只读。吊销的密钥 60 秒后自动删除。</p>
    </section>

    <!-- 客户端配置片段 -->
    <section class="rounded-md border border-border-base bg-bg-muted p-3">
      <h4 class="mb-2 text-xs font-bold text-text-dim">客户端配置</h4>
      <div class="space-y-2">
        <div v-for="client in snippets" :key="client.name" class="rounded-md border border-border-base bg-bg-inset p-2">
          <div class="mb-1 flex items-center">
            <span class="text-xs font-bold text-text-dim">{{ client.name }}</span>
            <button type="button" class="ml-auto text-[0.65rem] text-accent-cool underline" @click="copy(client.json)">复制</button>
          </div>
          <pre class="overflow-x-auto text-[0.65rem] leading-4 text-text-dim">{{ client.json }}</pre>
        </div>
      </div>
    </section>

    <!-- 审计 -->
    <section class="rounded-md border border-border-base bg-bg-muted p-3">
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
import { toast } from '../lib/toast'

const modStore = useModStore()
const confirm = useConfirmStore()

const port = ref(18971)
const createdKey = ref('')
const newKeyName = ref('')
const newKeyScope = ref('read')

// 吊销倒计时：每秒跳动，归零后刷新列表（后端在这次访问里物理删除过期密钥）
const nowTick = ref(0)
let tickTimer = null
let refreshingExpired = false

onMounted(async () => {
  await modStore.mcpRefreshStatus()
  port.value = modStore.mcp.port || 18971
  await modStore.mcpListKeys()
  await modStore.getAudit()
  tickTimer = setInterval(() => {
    nowTick.value = Math.floor(Date.now() / 1000)
    void maybeRefreshExpired()
  }, 1000)
})

onBeforeUnmount(() => {
  if (tickTimer) clearInterval(tickTimer)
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
const keys = computed(() => modStore.mcpKeys)

const snippets = computed(() => [
  {
    name: 'Claude Desktop（stdio）',
    json: JSON.stringify({ mcpServers: { rimforge: { command: 'RimForge.exe', args: ['serve-mcp'] } } }, null, 2),
  },
  {
    name: 'Cursor / Cherry Studio / VS Code（HTTP）',
    json: JSON.stringify(
      { mcpServers: { rimforge: { type: 'streamable-http', url: `http://127.0.0.1:${port.value}/mcp` } } },
      null,
      2
    ),
  },
])

async function toggleService() {
  if (running.value) await modStore.mcpStop()
  else await modStore.mcpStart(port.value)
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
