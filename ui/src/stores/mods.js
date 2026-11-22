import { defineStore } from 'pinia'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'

let scanTimer = null

export const useModStore = defineStore('mods', {
  state: () => ({
    activeIds: [],
    activeMods: [],
    lastLoadedIds: [],
    inactiveMods: [],
    live: false, // true when data came from the pywebview bridge
    issues: [],
    sortWarnings: [],
    plans: [], // 待确认 AI 草稿(kind=sort),横幅与工作台 AI 卡共用
    snapshots: [],
    saves: [],
    savesPath: '',
    logFiles: [],
    logBlocks: [],
    errorSummary: {},
    meta: {},
    externalChanges: [],
    bisect: null,
    mcp: {},
    mcpKeys: [],
    settings: {},
    userRules: [],
    instances: [],
    activeInstanceId: null,
    tempIds: [],
    groups: [],
    interlocks: [],
    categories: {},
    categoryLabels: {},
    workshopItems: [],
    collections: [],
    audit: [],
    undoStack: [],
    workspaceSummary: null,
    communityRules: [],
    ruleConflicts: [],
    userData: {},
    // 全量模组元数据缓存(packageId → 最近一次后端元数据):扫描未完成时列表
    // 只能给出"只有 packageId 的占位对象",这个缓存防止已知名字/来源被占位冲掉
    modsById: {},
    // 译名库(个人覆盖层 + mod_names 第六库合并结果):packageId → 中文名
    nameDb: {},
    versionReport: null,
    appLog: { lines: [], path: '' },
    pendingSortConflict: null,
    externalDbs: [],
    gitSources: [],
    workshopUpdate: null,
    redoStack: [],
  }),
  getters: {
    modNameMap: (state) => {
      const map = {}
      // 诊断问题里的模组 id 统一是小写,这里同时挂小写别名,避免名称查不到退回裸 id。
      for (const mod of [...state.activeMods, ...state.inactiveMods]) {
        if (!mod?.packageId) continue
        map[mod.packageId] = mod.name
        map[mod.packageId.toLowerCase()] = mod.name
      }
      return map
    },
    isLive: (state) => state.meta?.mode === 'real',
    isScanning: (state) => state.meta?.scan_state === 'scanning',
    // 启用列表与上次保存/加载的顺序是否不同（驱动保存按钮脉冲提示）
    isDirty: (state) => {
      if (state.lastLoadedIds.length !== state.activeIds.length) return true
      return state.lastLoadedIds.some((id, index) => id !== state.activeIds[index])
    },
  },
  actions: {
    orderedMods(ids) {
      const pool = new Map()
      for (const [pid, mod] of Object.entries(this.modsById)) pool.set(pid, mod)
      for (const mod of this.activeMods) pool.set(mod.packageId, mod)
      for (const mod of this.inactiveMods) pool.set(mod.packageId, mod)
      return ids.map((pid) => pool.get(pid) || { packageId: pid, name: pid })
    },

    // 把后端给过的模组元数据沉淀进持久缓存:扫描进行中(数据目录还没扫完)时
    // workspace 只能给出"只有 packageId 的占位",启用/停用移动这些占位会让
    // 已知的名字/来源(如官方模组的 Ludeon 星标)退化成"本地文件夹"显示
    absorbModMeta(items) {
      for (const mod of items || []) {
        if (mod?.packageId && (mod.name || mod.source)) {
          this.modsById[mod.packageId] = mod
        }
      }
    },
    setMods(mods, activeIds, options = {}) {
      if (options.record !== false) {
        this.undoStack.push([...this.activeIds])
        if (this.undoStack.length > 50) this.undoStack.shift()
        this.redoStack = []
      }
      this.activeMods = mods
      this.activeIds = activeIds
    },
    undo() {
      const previous = this.undoStack.pop()
      if (!previous) {
        toast.info('没有可撤销的操作')
        return
      }
      this.redoStack.push([...this.activeIds])
      this.setMods(this.orderedMods(previous), previous, { record: false })
      toast.success('已撤销')
    },
    redo() {
      const next = this.redoStack.pop()
      if (!next) {
        toast.info('没有可重做的操作')
        return
      }
      this.undoStack.push([...this.activeIds])
      this.setMods(this.orderedMods(next), next, { record: false })
      toast.success('已重做')
    },
    async loadWorkspace() {
      const res = await call('get_workspace')
      if (res && res.items) {
        this.activeMods = res.items
        this.activeIds = res.items.map((item) => item.packageId)
        this.lastLoadedIds = [...this.activeIds]
        this.live = true
        this.absorbModMeta(res.items)
      }
      const inactive = await call('get_inactive_mods')
      if (inactive?.items) {
        this.inactiveMods = inactive.items
        this.absorbModMeta(inactive.items)
      }
      const meta = await call('get_meta')
      if (meta?.mode) this.meta = meta
      if (this.meta?.temp_ids) this.tempIds = this.meta.temp_ids
      await this.loadGroups()
      if (this.meta?.scan_state === 'scanning') this.watchScan()
      await this.loadNameDb()
    },
    watchScan() {
      if (scanTimer) return
      scanTimer = setInterval(async () => {
        const meta = await call('get_meta')
        if (meta) this.meta = meta
        if (meta?.scan_state !== 'scanning') {
          clearInterval(scanTimer)
          scanTimer = null
          await this.loadWorkspace()
          await this.loadIssues()
          toast.success('模组扫描完成')
        }
      }, 800)
    },
    async rescan() {
      const res = await call('rescan')
      if (res?.ok) {
        toast.success(`扫描完成：${res.mods} 个模组，启用 ${res.active} 个${res.broken ? `，${res.broken} 个无法解析` : ''}`)
        await this.loadWorkspace()
        await this.loadIssues()
      } else if (res?.error) {
        toast.error(`扫描失败：${res.error.message}`)
      }
      return res
    },
    async loadMeta() {
      const meta = await call('get_meta')
      // 只接受带 mode 的完整 meta,避免竞态期的 {ok:false} 覆盖掉真值
      if (meta?.mode) this.meta = meta
      return meta
    },
    async pollWatch() {
      const res = await call('watch_state')
      if (res?.changes?.length) {
        this.externalChanges = [...new Set([...this.externalChanges, ...res.changes])]
      }
      return res
    },
    clearExternalChanges() {
      this.externalChanges = []
    },
    async bisectStart() {
      const res = await call('bisect_start')
      if (res?.ok) {
        this.bisect = res
        await this.loadWorkspace()
        toast.success(`二分开始：本轮停用 ${res.disabled.length} 个候选模组`)
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async bisectStep(stillBroken) {
      const res = await call('bisect_step', stillBroken)
      if (res?.found) {
        this.bisect = res
        await this.loadWorkspace()
        toast.warning(`找到嫌疑模组：${res.found}（原列表已恢复）`)
      } else if (res?.ok) {
        this.bisect = res
        await this.loadWorkspace()
      } else if (res?.error) {
        toast.error(res.error.message)
        this.bisect = null
        await this.loadWorkspace()
      }
      return res
    },
    async bisectCancel() {
      const res = await call('bisect_cancel')
      this.bisect = null
      await this.loadWorkspace()
      toast.info('二分已取消，原列表已恢复')
      return res
    },
    async bisectStatus() {
      const res = await call('bisect_status')
      if (res?.active) this.bisect = res
      else this.bisect = null
      return res
    },
    async getModPreview(packageId) {
      return call('get_mod_preview', packageId)
    },
    async applyPaths(overrides) {
      const res = await call('apply_paths', overrides)
      if (res?.ok) {
        toast.success('路径已保存并生效')
        // 后端校验通过但有隐患(如缺 RimWorld 可执行文件)时附带 warnings
        if (res.warnings?.length) toast.warning(res.warnings.join(' '))
        await this.loadWorkspace()
        await this.loadIssues()
        await this.loadSnapshots()
        await this.loadInstances()
      } else if (res?.error) {
        toast.error(res.error.message)
      }
      return res
    },
    async launchGame() {
      const res = await call('launch_game')
      if (res?.ok) toast.success('RimWorld 已启动')
      else if (res?.error) toast.error(`启动失败：${res.error.message}`)
      return res
    },
    async exportOrder(format) {
      const res = await call('export_order', format)
      if (res?.text !== undefined) {
        try {
          await navigator.clipboard.writeText(res.text)
          toast.success(`已复制 ${res.count} 项（${format} 格式）`)
        } catch {
          toast.warning('复制失败，但内容已生成')
        }
      }
      return res
    },
    async importOrder(text) {
      const res = await call('import_order', text)
      if (res?.ok) {
        await this.loadWorkspace()
        toast.success(`已应用 ${res.applied} 项${res.unknown?.length ? `，${res.unknown.length} 项未知已跳过` : ''}`)
      } else if (res?.error) {
        toast.error(`导入失败：${res.error.message}`)
      }
      return res
    },
    resetOrder() {
      this.setMods(this.orderedMods(this.lastLoadedIds), [...this.lastLoadedIds])
      this.sortWarnings = []
    },
    disableMod(packageId, beforeId = null) {
      if (!this.activeIds.includes(packageId)) return
      const mod = this.activeMods.find((item) => item.packageId === packageId)
      const ids = this.activeIds.filter((id) => id !== packageId)
      this.setMods(this.orderedMods(ids), ids)
      if (mod) {
        const list = this.inactiveMods.filter((item) => item.packageId !== packageId)
        const index = beforeId ? list.findIndex((item) => item.packageId === beforeId) : -1
        if (index >= 0) list.splice(index, 0, mod)
        else list.push(mod)
        this.inactiveMods = list
      }
      if (mod) toast.success(`「${mod.name}」已停用，保存后生效`)
    },
    enableMod(packageId) {
      this.enableModAt(packageId, null)
    },
    enableModAt(packageId, beforeId) {
      const mod = this.inactiveMods.find((item) => item.packageId === packageId)
      if (!mod) return
      this.inactiveMods = this.inactiveMods.filter((item) => item.packageId !== packageId)
      const ids = [...this.activeIds]
      const index = beforeId ? ids.indexOf(beforeId) : -1
      if (index >= 0) ids.splice(index, 0, packageId)
      else ids.push(packageId)
      this.setMods(this.orderedMods(ids), ids)
      toast.success(`「${mod.name}」已启用，位置 #${ids.indexOf(packageId) + 1}`)
    },
    // 批量停用：一次 setMods 只留一条撤销记录；beforeId 给定时插到该行之前。
    disableMods(packageIds, beforeId = null) {
      const wanted = new Set(packageIds)
      const removedMods = this.activeMods.filter((mod) => wanted.has(mod.packageId))
      if (!removedMods.length) return 0
      const ids = this.activeIds.filter((id) => !wanted.has(id))
      this.setMods(this.orderedMods(ids), ids)
      const list = this.inactiveMods.filter((mod) => !wanted.has(mod.packageId))
      const index = beforeId ? list.findIndex((mod) => mod.packageId === beforeId) : -1
      if (index >= 0) list.splice(index, 0, ...removedMods)
      else list.push(...removedMods)
      this.inactiveMods = list
      toast.success(`已停用 ${removedMods.length} 个模组，保存后生效`)
      return removedMods.length
    },
    // 批量启用：beforeId 给定时插到该行之前，否则追加到末尾。
    enableMods(packageIds, beforeId = null) {
      const wanted = new Set(packageIds)
      const mods = this.inactiveMods.filter((mod) => wanted.has(mod.packageId))
      if (!mods.length) return 0
      const ids = [...this.activeIds]
      const index = beforeId ? ids.indexOf(beforeId) : -1
      if (index >= 0) ids.splice(index, 0, ...mods.map((mod) => mod.packageId))
      else ids.push(...mods.map((mod) => mod.packageId))
      this.setMods(this.orderedMods(ids), ids)
      this.inactiveMods = this.inactiveMods.filter((mod) => !wanted.has(mod.packageId))
      toast.success(`已启用 ${mods.length} 个模组，位置 #${index >= 0 ? index + 1 : ids.length - mods.length + 1}`)
      return mods.length
    },
    // 列表内拖动：整组移到 beforeId 之前；beforeId 为空表示移到末尾。
    moveActiveManyBefore(packageIds, beforeId) {
      const wanted = new Set(packageIds)
      const moving = this.activeIds.filter((id) => wanted.has(id))
      if (!moving.length) return
      const ids = this.activeIds.filter((id) => !wanted.has(id))
      const index = beforeId ? ids.indexOf(beforeId) : -1
      if (index >= 0) ids.splice(index, 0, ...moving)
      else ids.push(...moving)
      if (ids.join('|') === this.activeIds.join('|')) return
      this.setMods(this.orderedMods(ids), ids)
    },
    moveActiveBefore(packageId, beforeId) {
      this.moveActiveManyBefore([packageId], beforeId)
    },
    // 停用列表只影响显示顺序，不写入 ModsConfig。
    reorderInactiveManyBefore(packageIds, beforeId) {
      const wanted = new Set(packageIds)
      const moving = this.inactiveMods.filter((mod) => wanted.has(mod.packageId))
      if (!moving.length) return
      const list = this.inactiveMods.filter((mod) => !wanted.has(mod.packageId))
      const index = beforeId ? list.findIndex((mod) => mod.packageId === beforeId) : -1
      if (index >= 0) list.splice(index, 0, ...moving)
      else list.push(...moving)
      this.inactiveMods = list
    },
    reorderInactive(packageId, beforeId) {
      this.reorderInactiveManyBefore([packageId], beforeId)
    },
    async autoSort() {
      // 前端实时清单是真相源:拖动/弹窗补依赖都还没落盘,必须显式传给后端,
      // 否则后端按磁盘配置的旧清单排,新启用的模组会被排序结果覆盖掉
      const res = await call('auto_sort', [...this.activeIds])
      if (res && res.sorted_ids) {
        // 游戏内启用后保存的模组(外部修改)被后端并入排序:从停用列表摘掉,
        // 否则同一个模组两区重复显示
        const merged = Array.isArray(res.external_merged) ? res.external_merged : []
        if (merged.length) {
          const mergedSet = new Set(merged)
          this.inactiveMods = this.inactiveMods.filter((mod) => !mergedSet.has(mod.packageId))
          toast.info(`检测到 ModsConfig 在外部被修改，已把外部启用的 ${merged.length} 个模组并入排序`)
        }
        this.setMods(this.orderedMods(res.sorted_ids), res.sorted_ids)
        this.sortWarnings = Array.isArray(res.warnings) ? res.warnings : []
        const moved = res.sorted_ids.length
        const warnings = this.sortWarnings.length
        const cycle = this.sortWarnings.find((item) => item.evidence)
        const detail = cycle ? `，如 ${cycle.evidence}` : ''
        const lpMoved = Array.isArray(res.language_packs_moved) ? res.language_packs_moved.length : 0
        toast.success(
          `自动排序完成：${moved} 个模组${warnings ? `，破环 ${warnings} 次${detail}` : ''}${lpMoved ? `，语言包贴边 ${lpMoved}` : ''}`,
          'success',
          warnings ? 6000 : 3200,
        )
      }
      return res
    },
    // 排序前补货检查:启用区缺的硬依赖清单;无可补项返回 null,调用方直接排序。
    // 传实时清单:弹窗补过的货只在前端没落盘,不传的话同一批会被反复报"未启用"
    async checkMissingDependencies() {
      const res = await call('check_missing_dependencies', [...this.activeIds])
      if (!res?.ok) return null
      const inactive = Array.isArray(res.inactive) ? res.inactive : []
      const uninstalled = Array.isArray(res.uninstalled) ? res.uninstalled : []
      return inactive.length || uninstalled.length ? { inactive, uninstalled } : null
    },
    async applySort() {
      const res = await call('apply_sort', this.activeIds)
      if (res?.ok) {
        this.lastLoadedIds = [...this.activeIds]
        await this.loadWorkspace()
        await this.loadSnapshots()
        toast.success(`已保存并创建快照 ${res.snapshot_id || ''}`)
      } else if (res?.error) {
        toast.error(`保存失败：${res.error.message || res.error.code}`)
      }
      return res
    },
    async restoreSnapshot(snapshotId) {
      const res = await call('restore_snapshot', snapshotId)
      if (res?.ok) {
        await this.loadWorkspace()
        await this.loadSnapshots()
        toast.success(`已恢复快照（当前态已备份为 ${res.safety_snapshot_id || '安全快照'}）`)
      } else if (res?.error) {
        toast.error(`恢复失败：${res.error.message || res.error.code}`)
      }
      return res
    },
    async loadIssues() {
      // 传实时清单:诊断对象必须是屏幕上这份,否则拖动/补货后报的全是幻影错误
      const res = await call('get_issues', [...this.activeIds])
      if (Array.isArray(res)) this.issues = res
    },
    async loadSnapshots() {
      const res = await call('list_snapshots')
      if (res?.items) this.snapshots = res.items
    },
    async loadSaves() {
      const res = await call('list_saves')
      if (res?.items) this.saves = res.items
      if (res?.path) this.savesPath = res.path
      return res
    },
    async getSaveDetails(path) {
      return call('save_details', path)
    },
    async applySaveOrder(path) {
      const res = await call('apply_save_order', path)
      if (res?.ok) {
        await this.loadWorkspace()
        toast.success(`已按存档恢复 ${res.applied} 项，保存后生效`)
      } else if (res?.error) {
        toast.error(res.error.message)
      }
      return res
    },
    async loadLogs() {
      const files = await call('get_log_files')
      if (Array.isArray(files)) this.logFiles = files
    },
    async readLogBlocks(file, levels = []) {
      const res = await call('read_log_blocks', file, levels)
      if (res?.items) this.logBlocks = res.items
    },
    async loadErrorSummary(file) {
      const res = await call('get_error_summary', file)
      if (res) this.errorSummary = res
    },
    async mcpRefreshStatus() {
      const res = await call('mcp_status')
      if (res) this.mcp = res
      return res
    },
    async mcpStart(port) {
      const res = await call('mcp_start_service', port)
      if (res?.ok) toast.success(`MCP 服务已启动：http://127.0.0.1:${res.port}/mcp`)
      else if (res?.error) toast.error(`启动失败：${res.error.message}`)
      // 后端已等待 uvicorn 就绪；再轮询确认，避免按钮状态竞态
      for (let i = 0; i < 5; i++) {
        await this.mcpRefreshStatus()
        if (this.mcp?.running) break
        await new Promise((resolve) => setTimeout(resolve, 200))
      }
      return res
    },
    async mcpStop() {
      const res = await call('mcp_stop_service')
      if (res?.ok) toast.success('MCP 服务已停止')
      await this.mcpRefreshStatus()
      return res
    },
    async mcpListKeys() {
      const res = await call('mcp_list_keys')
      if (res?.items) this.mcpKeys = res.items
      return res
    },
    async mcpCreateKey(name, scope) {
      const res = await call('mcp_create_key', name, scope)
      if (res?.ok) {
        toast.success(`已创建密钥「${name}」，请立即复制保存`)
        await this.mcpListKeys()
        await this.mcpRefreshStatus()
      }
      return res
    },
    async mcpRevokeKey(id) {
      const res = await call('mcp_revoke_key', id)
      if (res?.ok) {
        toast.success('已吊销该密钥')
        await this.mcpListKeys()
        await this.mcpRefreshStatus()
      }
      return res
    },
    async getAudit() {
      const res = await call('mcp_get_audit')
      if (res?.items) this.audit = res.items
      return res
    },
    // 译名查询:一次性把已装模组的中文名拉进内存;库未加载时静默为空
    async loadNameDb() {
      const ids = [...new Set([...this.activeMods, ...this.inactiveMods].map((mod) => mod.packageId))]
      if (!ids.length) return
      const res = await call('mod_names_for', ids)
      if (res?.ok) this.nameDb = res.names || {}
      return res
    },
    // 显示名统一出口:用户别名 > 译名库 > 原名(排序页/模组页共用)
    displayOf(mod) {
      return this.userData?.[mod.packageId]?.alias?.trim() || this.nameDb[mod.packageId] || mod.name
    },
    async loadSettings() {
      const res = await call('get_settings')
      if (res) this.settings = res
      return res
    },
    async saveSetting(key, value) {
      const res = await call('save_settings', { [key]: value })
      if (res?.settings) this.settings = res.settings
      return res
    },
    async setDebugMode(enabled) {
      const res = await call('set_debug_mode', enabled)
      if (res?.ok) {
        await this.loadSettings()
        await this.loadWorkspace()
        await this.loadInstances()
        await this.loadLogs()
        await this.loadIssues()
        toast.success(enabled ? '已进入调试模式：所有内容运行在调试状态' : '已退出调试模式，已恢复原环境')
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async openDebugFolder() {
      const res = await call('open_debug_folder')
      if (res?.error) toast.error(res.error.message)
      return res
    },
    async openDevtools() {
      const res = await call('open_devtools')
      if (res?.ok) toast.success('已打开 DevTools')
      else if (res?.error) toast.error(res.error.message)
      return res
    },
    async loadUserRules() {
      const res = await call('get_user_rules')
      if (res?.items) this.userRules = res.items
      return res
    },
    async addUserRule(owner, type, target, comment = '') {
      const res = await call('add_user_rule', owner, type, target, comment)
      if (res?.ok) {
        toast.success('用户规则已保存')
        await this.loadUserRules()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async setUserRuleMeta(owner, type, target, comment) {
      const res = await call('set_user_rule_meta', owner, type, target, comment)
      if (res?.ok) await this.loadUserRules()
      return res
    },
    async removeUserRule(owner, type, target) {
      const res = await call('remove_user_rule', owner, type, target)
      if (res?.ok) {
        toast.success('用户规则已删除')
        await this.loadUserRules()
      }
      return res
    },
    async loadInstances() {
      const res = await call('list_instances')
      if (res?.items) {
        this.instances = res.items
        this.activeInstanceId = res.active_id
      }
      return res
    },
    async createInstance(name, configPath) {
      const res = await call('create_instance', name, configPath)
      if (res?.ok) {
        toast.success(`已创建环境「${name}」`)
        await this.loadInstances()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async deleteInstance(id) {
      const res = await call('delete_instance', id)
      if (res?.ok) {
        toast.success('环境已删除')
        await this.loadInstances()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async switchInstance(id) {
      const res = await call('switch_instance', id)
      if (res?.ok) {
        toast.success('已切换环境并重新扫描')
        await Promise.all([this.loadWorkspace(), this.loadIssues(), this.loadInstances()])
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    // ---- 分组 ----
    async loadGroups() {
      const res = await call('list_groups')
      if (res?.items) this.groups = res.items
      return res
    },
    async createGroup(name) {
      const res = await call('create_group', name, [...this.activeIds])
      if (res?.ok) {
        this.groups = [...this.groups, res.group]
        toast.success(`已保存分组「${res.group.name}」（${res.group.count} 项）`)
      } else toast.error(res?.error?.message || '保存分组失败')
      return res
    },
    async deleteGroup(id) {
      const res = await call('delete_group', id)
      if (res?.ok) {
        this.groups = this.groups.filter((group) => group.id !== id)
        toast.success('分组已删除')
      } else toast.error(res?.error?.message || '删除分组失败')
      return res
    },
    // ---- 联锁（整组移动） ----
    async loadInterlocks() {
      const res = await call('list_interlocks')
      if (res?.items) this.interlocks = res.items
      return res
    },
    async loadCategories() {
      const res = await call('mod_categories')
      if (res?.items) {
        const map = {}
        for (const item of res.items) map[item.package_id] = item
        this.categories = map
      }
      if (res?.categories) this.categoryLabels = res.categories
      return res
    },
    async createInterlock(name, chain) {
      const res = await call('create_interlock', name, [...chain])
      if (res?.ok) {
        this.interlocks = [...this.interlocks, res.interlock]
        toast.success(`已创建联锁「${res.interlock.name}」（${res.interlock.count} 项）`)
      } else toast.error(res?.error?.message || '创建联锁失败')
      return res
    },
    async deleteInterlock(id) {
      const res = await call('delete_interlock', id)
      if (res?.ok) {
        this.interlocks = this.interlocks.filter((item) => item.id !== id)
        toast.success('联锁已解除')
      } else toast.error(res?.error?.message || '解除联锁失败')
      return res
    },
    async applyGroup(id) {
      const res = await call('apply_group', id)
      if (!res?.ok) {
        toast.error(res?.error?.message || '应用分组失败')
        return res
      }
      const ids = res.ids || []
      this.setMods(this.orderedMods(ids), ids)
      toast.success(`已应用分组「${res.group.name}」：${ids.length} 项，保存后生效`)
      if (res.missing?.length) toast.info(`有 ${res.missing.length} 个模组未安装，已跳过`)
      return res
    },
    // ---- 临时 ----
    async loadTempIds() {
      const res = await call('get_temp_ids')
      if (res?.items) this.tempIds = res.items
      return res
    },
    async toggleTemp(packageId) {
      const has = this.tempIds.includes(packageId)
      const next = has ? this.tempIds.filter((id) => id !== packageId) : [...this.tempIds, packageId]
      const res = await call('set_temp_ids', next)
      if (res?.ok) {
        this.tempIds = res.items
        toast.success(has ? '已取消临时标记' : '已设为临时，下次启动 RimForge 时自动移除')
      } else toast.error('临时标记保存失败')
      return res
    },
    // ---- 工坊浏览 ----
    async loadWorkshopItems() {
      const res = await call('get_workshop_items')
      if (res?.items) this.workshopItems = res.items
      return res
    },
    async openExternal(url) {
      const res = await call('open_external', url)
      if (!res?.ok) toast.error(res?.error?.message || '打开链接失败')
      return res
    },
    // ---- 本地合集 ----
    async loadCollections() {
      const res = await call('list_collections')
      if (res?.items) this.collections = res.items
      return res
    },
    async createCollection(name, description) {
      const res = await call('create_collection', name, description)
      if (res?.ok) {
        this.collections = [...this.collections, res.collection]
        toast.success(`已打包合集「${res.collection.name}」（${res.collection.count} 项）`)
      } else toast.error(res?.error?.message || '打包合集失败')
      return res
    },
    async deleteCollection(id) {
      const res = await call('delete_collection', id)
      if (res?.ok) {
        this.collections = this.collections.filter((collection) => collection.id !== id)
        toast.success('合集已删除')
      } else toast.error(res?.error?.message || '删除合集失败')
      return res
    },
    async applyCollection(id) {
      const res = await call('apply_collection', id)
      if (!res?.ok) {
        toast.error(res?.error?.message || '应用合集失败')
        return res
      }
      const ids = res.ids || []
      this.setMods(this.orderedMods(ids), ids)
      toast.success(`已应用合集「${res.collection.name}」：${ids.length} 项，保存后生效`)
      if (res.missing?.length) toast.info(`有 ${res.missing.length} 个模组未安装，已跳过`)
      return res
    },
    async exportCollection(id) {
      const res = await call('export_collection', id)
      if (res?.ok) toast.success(`已导出到 ${res.path}`)
      else toast.error(res?.error?.message || '导出失败')
      return res
    },
    async importCollection(text) {
      const res = await call('import_collection', text)
      if (res?.ok) {
        this.collections = [...this.collections, res.collection]
        toast.success(`已导入合集「${res.collection.name}」（${res.collection.count} 项）`)
      } else toast.error(res?.error?.message || '导入失败')
      return res
    },
    async openExportsDir() {
      const res = await call('open_exports_dir')
      if (!res?.ok) toast.error(res?.error?.message || '无法打开导出目录')
      return res
    },
    async makeShareCode() {
      return call('make_share_code')
    },    async applyShareCode(code) {
      const res = await call('apply_share_code', code)
      if (res?.ok) {
        toast.success(`已应用分享码：${res.applied} 项${res.unknown?.length ? `，${res.unknown.length} 项未识别` : ''}`)
        await this.loadWorkspace()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async searchFiles(query, pattern) {
      return call('search_files', query, pattern)
    },
    async textureMetrics() {
      return call('texture_metrics')
    },
    async modSettingsInfo() {
      return call('mod_settings_info')
    },
    async modSettingsDelete(owner) {
      return call('mod_settings_delete', owner)
    },
    // ---- AI 草稿(排序页横幅 + 工作台 AI 卡共用,§7.6) ----
    async loadPlans() {
      const res = await call('list_plans')
      if (res?.ok) this.plans = (res.plans || []).filter((plan) => plan.kind === 'sort')
      return res
    },
    sortPlans() {
      return this.plans
    },
    planTouchedIds() {
      const ids = new Set()
      for (const plan of this.plans) {
        for (const change of plan.changes || []) {
          if (change.package_id) ids.add(change.package_id)
        }
      }
      return ids
    },
    async confirmPlan(planId, currentOrder, overwrite = false) {
      const res = await call('confirm_plan', planId, currentOrder || null, overwrite)
      if (res?.applied) {
        await this.loadPlans()
        await this.loadSnapshots()
        await this.loadWorkspace()
      }
      return res
    },
    async rejectPlan(planId) {
      const res = await call('reject_plan', planId)
      if (res?.ok) await this.loadPlans()
      return res
    },
    async undoPlanApply(planId) {
      const res = await call('undo_plan_apply', planId)
      if (res?.ok) {
        await this.loadPlans()
        await this.loadSnapshots()
        await this.loadWorkspace()
      }
      return res
    },
    async createFixPlan(packageId) {
      return call('create_fix_plan', packageId)
    },

    async adoptPlanConstraints(planId) {
      const res = await call('adopt_plan_constraints', planId)
      return res
    },
    // 把当前启用顺序交给 confirm_plan(UI 恒传,含未保存拖拽;§7.6)
    currentOrderForConfirm() {
      return [...this.activeIds]
    },

    // ---- 文件搜索忽略规则(§10:字符串数组,不存在 = 空) ----
    async getSearchIgnore() {
      return call('get_search_ignore')
    },
    async saveSearchIgnore(entries) {
      return call('save_search_ignore', entries)
    },

    async pollDeeplink() {
      return call('take_deeplink')
    },
    async residueList() {
      return call('residue_list')
    },
    async residueDelete(paths) {
      const res = await call('residue_delete', paths)
      if (res?.ok) {
        toast.success(`已清理 ${res.removed.length} 个残留目录`)
        await this.loadWorkspace()
      }
      return res
    },
    async exportModZip(packageId) {
      return call('export_mod_zip', packageId)
    },
    // ---- 批次 B/C/D 新能力 ----
    async loadWorkspaceSummary() {
      const res = await call('get_workspace_summary')
      if (res) this.workspaceSummary = res
      return res
    },
    async rulesDbStatus() {
      return call('rules_db_status')
    },
    async rulesDbUpdate() {
      const res = await call('rules_db_update')
      if (res?.ok) toast.success(`社区规则库已更新：${res.entry_count ?? res.entries_parsed ?? 0} 条`)
      else if (res?.error) toast.error(res.error.message)
      return res
    },
    async loadCommunityRulesDb() {
      const res = await call('get_community_rules_db')
      if (res?.items) this.communityRules = res.items
      return res
    },
    async loadRuleConflicts() {
      const res = await call('get_rule_conflicts')
      if (res?.items) this.ruleConflicts = res.items
      return res
    },
    async getUserData(packageId) {
      return call('get_user_data', packageId)
    },
    async setUserData(packageId, fields) {
      const res = await call('set_user_data', packageId, fields)
      if (res?.ok) {
        this.userData = { ...this.userData, [packageId]: res.record }
        toast.success('已保存')
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async loadUserDataAll() {
      const res = await call('get_user_data_all')
      if (res?.items) this.userData = res.items
      return res
    },
    async searchContentV2(query, scope, extensions, regex, caseSensitive) {
      return call('search_content_v2', query, scope, extensions, regex, caseSensitive)
    },
    async versionCheck() {
      const res = await call('version_check')
      if (res?.items) this.versionReport = res
      return res
    },
    async importOrderV2(fmt, text, apply) {
      const res = await call('import_order_v2', fmt, text, apply)
      if (res?.ok && apply) {
        await this.loadWorkspace()
        toast.success(`已应用 ${res.applied} 项`)
      }
      return res
    },
    async getAppLog(tail = 200) {
      const res = await call('get_app_log', tail)
      if (res) this.appLog = res
      return res
    },
    async auditLog(limit = 50) {
      const res = await call('get_audit_log', limit)
      if (res?.items) this.audit = res.items
      return res
    },
    // ---- 批次 G：Steam / 外部 DB / Git 源 / 实时日志 / 分享 / 实例 ----
    async workshopUpdateCheck() {
      const res = await call('workshop_update_check')
      if (res?.ok) toast.success(`检测完成：${res.checked} 项，${res.update_count} 个有更新`)
      return res
    },
    async externalDbsStatus() {
      const res = await call('external_dbs_status')
      if (res?.items) this.externalDbs = res.items
      return res
    },
    async externalDbUpdate(name) {
      const res = await call('external_db_update', name)
      if (res?.ok) toast.success(`${name} 已更新：${res.entry_count} 条`)
      else if (res?.error) toast.error(res.error.message)
      return res
    },
    async externalDbLookup(name, packageId) {
      return call('external_db_lookup', name, packageId)
    },
    async gitSourceList() {
      const res = await call('git_source_list')
      if (res?.items) this.gitSources = res.items
      return res
    },
    async gitSourceInstall(name, kind, repo, zipUrl) {
      const res = await call('git_source_install', name, kind, repo, zipUrl || '')
      if (res?.ok) {
        toast.success(`已部署「${name}」（${res.source.resolved_tag}），重新扫描后可用`)
        await this.gitSourceList()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async gitSourceRemove(name, deleteFiles) {
      const res = await call('git_source_remove', name, !!deleteFiles)
      if (res?.ok) await this.gitSourceList()
      return res
    },
    async steamcmdStatus() {
      return call('steamcmd_status')
    },
    async steamcmdDownload() {
      const res = await call('steamcmd_download')
      if (res?.ok) toast.success('SteamCMD 已下载就绪')
      else if (res?.error) toast.error(res.error.message)
      return res
    },
    async steamcmdDownloadItems(ids) {
      const res = await call('steamcmd_download_items', ids)
      if (res?.ok) toast.success('SteamCMD 下载任务已执行，可导入')
      else if (res?.error) toast.error(res.error.message)
      return res
    },
    async steamcmdImport() {
      const res = await call('steamcmd_import')
      if (res?.ok) {
        toast.success(`已导入 ${res.moved.length} 个工坊模组`)
        await this.rescan()
      }
      return res
    },
    async logTailStart(name) {
      return call('log_tail_start', name)
    },
    async logTailStop(name) {
      return call('log_tail_stop', name)
    },
    async shareLogToRentry(name) {
      const res = await call('share_log_to_rentry', name)
      if (res?.ok) {
        toast.success(`已上传：${res.url}`)
        try { await navigator.clipboard.writeText(res.url) } catch { /* 剪贴板不可用则忽略 */ }
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async cloneInstance(name, includeLocalMods) {
      const res = await call('clone_instance', name, !!includeLocalMods, true)
      if (res?.ok) {
        toast.success(`已克隆环境「${name}」`)
        await this.loadInstances()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
    async backupData() {
      const res = await call('backup_data')
      if (res?.ok) toast.success(`已备份到 ${res.archive}`)
      return res
    },
    async openLogsDir() {
      const res = await call('open_logs_dir')
      if (!res?.ok) toast.error(res?.error?.message || '无法打开日志目录')
      return res
    },
    async importModZip(zipPath) {
      const res = await call('import_mod_zip', zipPath)
      if (res?.ok) {
        toast.success(`已导入 ${res.files} 个文件`)
        await this.loadWorkspace()
      } else if (res?.error) toast.error(res.error.message)
      return res
    },
  },
})
