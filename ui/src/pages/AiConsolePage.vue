<template>
  <div class="flex h-full w-full flex-col gap-1 overflow-auto p-1">
    <!-- 连接状态卡 -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">MCP 连接</span>
        <span
          class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
          :class="modStore.mcp?.running ? 'bg-green-500/20 text-green-400' : 'bg-bg-muted text-text-subtle'"
        >
          {{ modStore.mcp?.running ? `运行中 :${modStore.mcp?.port}` : '已停止' }}
        </span>
        <div class="ml-auto flex gap-1">
          <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="start">启动</button>
          <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="stop">停止</button>
        </div>
      </div>
      <ol class="mb-2 grid grid-cols-4 gap-1 text-center text-[0.6rem] text-text-subtle">
        <li class="rounded bg-bg-muted p-1.5">1. 启动 MCP 服务</li>
        <li class="rounded bg-bg-muted p-1.5">2. 客户端匿名只读接入</li>
        <li class="rounded bg-bg-muted p-1.5">3. 签发配对 key</li>
        <li class="rounded bg-bg-muted p-1.5">4. mcp-config 写入客户端</li>
      </ol>
      <div class="text-[0.65rem] text-text-subtle">
        Streamable HTTP：<code>http://127.0.0.1:{{ modStore.mcp?.port || 18971 }}/mcp</code>（Authorization: Bearer rfk_…）
        ｜ stdio：<code>rimforge serve-mcp</code>
      </div>
    </div>

    <!-- 密钥管理 -->
    <div class="rounded-md border border-border-base bg-bg-surface p-3">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-xs font-bold">配对密钥</span>
        <input
          v-model="newKeyName"
          placeholder="客户端名称，如 claude-desktop"
          class="ml-2 w-56 rounded border border-border-base bg-bg-deep px-2 py-1 text-[0.7rem]"
        />
        <label class="flex items-center gap-1 text-[0.65rem] text-text-subtle">
          <input v-model="allowWrite" type="checkbox" /> 授予写入
        </label>
        <button class="rounded bg-bg-active px-2 py-1 text-[0.65rem] hover:opacity-80" @click="createKey">签发</button>
      </div>
      <div v-if="plaintext" class="mb-2 rounded border border-amber-500/40 bg-amber-500/10 p-2 text-[0.7rem]">
        <div class="mb-1 font-bold text-amber-400">密钥已创建！明文仅显示这一次，请立即复制保存：</div>
        <code class="block break-all">{{ plaintext }}</code>
        <div class="mt-1 flex gap-2">
          <button class="rounded bg-amber-500/30 px-2 py-0.5 text-[0.65rem] font-bold hover:bg-amber-500/40" @click="copyPlaintext">复制密钥</button>
          <button class="text-[0.65rem] text-text-subtle underline" @click="plaintext = ''">我已保存</button>
        </div>
      </div>
      <table class="w-full text-[0.7rem]">
        <thead class="text-left text-text-subtle">
          <tr><th class="py-1">名称</th><th>scope</th><th>最近使用</th><th>状态</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="key in modStore.mcpKeys" :key="key.id" class="border-t border-border-base/40">
            <td class="py-1">{{ key.name }}<span class="ml-1 font-mono text-[0.6rem] text-text-subtle">{{ key.id.slice(0, 8) }}</span></td>
            <td>{{ key.scopes.join(', ') }}</td>
            <td class="text-text-subtle">{{ key.last_used_at || '从未' }}</td>
            <td>
              <span :class="key.active ? 'text-green-400' : 'text-red-400'">{{ key.active ? '有效' : '已吊销' }}</span>
            </td>
            <td class="text-right">
              <button v-if="key.active" class="rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="revoke(key.id)">吊销</button>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="!modStore.mcpKeys.length" class="py-3 text-center text-[0.65rem] text-text-subtle">还没有密钥——签发后外部 AI 才能获得写权限</div>
    </div>

    <!-- 审计时间线 -->
    <div class="flex min-h-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface">
      <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
        <span class="text-xs font-bold">工具调用审计</span>
        <button class="ml-auto rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="modStore.auditLog()">刷新</button>
      </div>
      <div class="flex-1 overflow-auto p-2">
        <div v-for="(entry, index) in modStore.audit" :key="index" class="mb-1 flex items-center gap-2 rounded border border-border-base/40 px-2 py-1.5 text-[0.65rem]">
          <span class="text-text-subtle">{{ entry.ts }}</span>
          <span class="rounded bg-bg-muted px-1.5 py-0.5">{{ entry.key }}</span>
          <span class="font-bold">{{ entry.tool }}</span>
          <span class="text-text-subtle">{{ entry.ms }}ms</span>
          <span :class="entry.ok ? 'text-green-400' : 'text-red-400'">{{ entry.ok ? 'OK' : entry.error }}</span>
        </div>
        <div v-if="!modStore.audit.length" class="py-6 text-center text-[0.65rem] text-text-subtle">暂无调用记录</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { useModStore } from '../stores/mods'
import { toast } from '../lib/toast'

const modStore = useModStore()
const newKeyName = ref('')
const allowWrite = ref(false)
const plaintext = ref('')

async function start() {
  await modStore.mcpStart()
}
async function stop() {
  await modStore.mcpStop()
}
async function createKey() {
  if (!newKeyName.value.trim()) {
    toast.warning('请填写客户端名称')
    return
  }
  const res = await modStore.mcpCreateKey(newKeyName.value.trim(), allowWrite.value ? 'write' : 'read')
  if (res?.ok) {
    plaintext.value = res.plaintext || ''
    newKeyName.value = ''
  }
}
async function revoke(id) {
  await modStore.mcpRevokeKey(id)
}

async function copyPlaintext() {
  try {
    await navigator.clipboard.writeText(plaintext.value)
    toast.success('密钥已复制')
  } catch {
    toast.error('剪贴板不可用')
  }
}

onMounted(() => {
  void modStore.mcpListKeys()
  void modStore.mcpRefreshStatus()
  void modStore.auditLog()
})
</script>
