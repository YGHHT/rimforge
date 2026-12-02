<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton v-for="tab in tabs" :key="tab.id" :active="active === tab.id" :data-tour="tab.tour" @click="active = tab.id">
        {{ tab.label }}
      </TabButton>
      <SegmentedTabs
        v-if="active === 'log'"
        class="ml-2 self-center"
        :options="logSources.map((s) => ({ id: s.value, title: s.label }))"
        :model-value="logSource"
        @update:model-value="setLogSource"
      />
      <span v-if="active === 'log' && logSource === 'game' && activeFile" class="ml-auto self-center pr-2 text-[0.65rem] text-text-subtle">{{ activeFile }}</span>
    </div>

    <!-- 日志：游戏 -->
    <div v-if="active === 'log' && logSource === 'game'" class="flex min-h-0 flex-1">
      <div class="flex w-48 shrink-0 flex-col border-r border-border-base">
        <div class="border-b border-border-base px-3 py-2 text-[0.65rem] font-bold text-text-subtle">{{ t('日志文件') }}</div>
        <div class="flex-1 overflow-y-auto p-1">
          <button
            v-for="file in modStore.logFiles"
            :key="file.name"
            type="button"
            class="mb-0.5 block w-full rounded-md px-2 py-1.5 text-left text-xs"
            :class="activeFile === file.name ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-dim hover:bg-bg-hover'"
            @click="openFile(file.name)"
          >
            {{ file.name }}
            <span class="float-right text-[0.6rem] text-text-subtle">{{ formatSize(file.size_chars) }}</span>
          </button>
          <p v-if="!modStore.logFiles.length" class="p-2 text-[0.65rem] text-text-subtle">{{ modStore.settings?.debug ? t('暂无日志：可将 .log/.txt 放入 data/debug/ 导入') : t('暂无日志') }}</p>
        </div>
      </div>
      <div class="flex min-w-0 flex-1 flex-col">
        <div class="flex items-center gap-1 border-b border-border-base px-2 py-1.5">
          <button
            v-for="level in levels"
            :key="level.value"
            type="button"
            class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
            :class="chosenLevels.includes(level.value) ? level.chip : 'text-text-subtle hover:bg-bg-hover'"
            @click="toggleLevel(level.value)"
          >{{ level.label }}</button>
          <input
            v-model="logQuery"
            type="text"
            :placeholder="t('在错误块中搜索')"
            class="ml-auto w-40 rounded-md border border-border-base bg-bg-inset px-2 py-0.5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
          />
          <span class="text-[0.6rem] text-text-subtle">{{ filteredBlocks.length }} {{ t('块') }}</span>
          <button
            type="button"
            class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
            :class="tailing ? 'bg-accent-success/15 text-accent-success' : 'text-text-subtle hover:bg-bg-hover'"
            :title="tailing ? t('实时监控中，点击停止') : t('实时监控该日志（RimSort watchdog 语义）')"
            @click="toggleTail"
          >{{ tailing ? t('● 实时') : t('实时') }}</button>
          <button
            type="button"
            class="flex items-center gap-1 rounded px-1.5 py-0.5 text-[0.6rem] text-text-subtle hover:bg-bg-hover"
            :title="t('把归因后的日志摘要上传 rentry.org 并复制链接')"
            @click="uploadRentry"
          ><AppIcon name="upload" :size="11" />{{ t('上传') }}</button>
        </div>
        <div class="flex-1 overflow-y-auto p-2">
          <p v-if="!modStore.logBlocks.length" class="p-4 text-center text-xs text-text-subtle">{{ t('选择日志文件查看错误块。') }}</p>
          <p v-else-if="!filteredBlocks.length" class="p-4 text-center text-xs text-text-subtle">{{ t('没有匹配的错误块') }}</p>
          <div v-for="block in filteredBlocks" :key="block.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2">
            <div class="flex items-center gap-1.5">
              <span class="rounded px-1 text-[0.6rem] font-bold" :class="levelClass(block.level)">{{ block.level }}</span>
              <span v-if="block.count > 1" class="rounded bg-bg-active px-1 text-[0.6rem] text-text-dim">×{{ block.count }}</span>
              <span v-if="block.known_pattern" class="rounded bg-accent-cool/15 px-1 text-[0.6rem] text-accent-cool">{{ block.known_pattern }}</span>
              <span class="ml-auto font-mono text-[0.6rem] text-text-subtle">{{ t('行') }} {{ block.target_line }}</span>
              <button
                type="button"
                class="flex items-center rounded px-1 text-[0.6rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                :title="t('复制错误块')"
                @click="copyBlock(block)"
              ><AppIcon name="copy" :size="11" /></button>
            </div>
            <p class="mt-1 break-all text-[0.68rem] leading-4 text-text-main">{{ block.message }}</p>
            <pre
              v-if="block.details"
              class="mt-1 max-w-full min-w-0 overflow-auto whitespace-pre-wrap break-all [overflow-wrap:anywhere] font-mono text-[0.6rem] leading-4 text-text-subtle"
              :class="detailsOpen(block) ? '' : 'max-h-[50vh]'"
            >{{ block.details }}</pre>
            <button
              v-if="block.details && detailsCollapsible(block)"
              type="button"
              class="mt-1 rounded px-1 text-[0.6rem] font-bold text-accent-cool underline hover:bg-bg-hover"
              @click="toggleBlockExpand(block.id)"
            >{{ blockExpanded(block.id) ? t('收起') : t('展开全部') }}</button>
            <div v-if="block.related_mods.length" class="mt-1 flex flex-wrap gap-1">
              <button
                v-for="mod in block.related_mods"
                :key="mod"
                type="button"
                class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
                :title="t('点击在排序页中定位')"
                @click="locate(mod)"
              >[{{ mod }}]</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 错误归因 -->
    <div v-else-if="active === 'attribution'" class="flex-1 overflow-y-auto p-3 text-xs">
      <p v-if="!summary.total_blocks" class="text-text-subtle">{{ t('暂无统计数据，先在「日志」中选择文件。') }}</p>
      <template v-else>
        <div class="grid grid-cols-4 gap-2">
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-text-main">{{ summary.total_blocks }}</p>
            <p class="text-[0.6rem] text-text-subtle">{{ t('错误块') }}</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-text-main">{{ summary.total_repeat_count }}</p>
            <p class="text-[0.6rem] text-text-subtle">{{ t('含重复总计') }}</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-accent-danger">{{ summary.by_level?.ERROR || 0 }}</p>
            <p class="text-[0.6rem] text-text-subtle">ERROR</p>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5 text-center">
            <p class="text-sm font-bold text-accent-warn">{{ (summary.by_level?.WARNING || 0) + (summary.by_level?.EXCEPTION || 0) }}</p>
            <p class="text-[0.6rem] text-text-subtle">WARNING + EXCEPTION</p>
          </div>
        </div>
        <div class="mt-3 grid grid-cols-2 gap-2">
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5">
            <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">{{ t('归因模式') }}</p>
            <p v-if="!patternEntries.length" class="text-[0.65rem] text-text-subtle">{{ t('无') }}</p>
            <div v-for="[pattern, count] in patternEntries" :key="pattern" class="mb-1 flex items-center gap-2 text-[0.65rem]">
              <span class="min-w-0 flex-1 truncate font-mono text-text-dim">{{ pattern }}</span>
              <span class="text-text-subtle">×{{ count }}</span>
            </div>
          </div>
          <div class="rounded-md border border-border-base bg-bg-muted p-2.5">
            <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">{{ t('可疑模组') }}</p>
            <p v-if="!suspectEntries.length" class="text-[0.65rem] text-text-subtle">{{ t('日志中未发现 [package.id] 标记') }}</p>
            <div v-for="[mod, count] in suspectEntries" :key="mod" class="mb-1 flex items-center gap-2 text-[0.65rem]">
              <span class="min-w-0 flex-1 truncate font-mono text-text-dim">{{ mod }}</span>
              <span class="text-text-subtle">×{{ count }}</span>
            </div>
          </div>
        </div>
      </template>
    </div>

    <!-- 故障排除 -->
    <div v-else-if="active === 'troubleshoot'" class="flex-1 overflow-y-auto p-2">
      <p v-if="!modStore.issues.length" class="p-4 text-center text-xs text-text-subtle">{{ t('未发现问题。') }}</p>
        <div v-for="issue in modStore.issues" :key="issue.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-2.5">
          <div class="flex items-center gap-1.5">
            <span class="rounded px-1 text-[0.6rem] font-bold" :class="severityClass(issue)">{{ severityLabel(issue) }}</span>
            <span class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim">{{ issue.type }}</span>
            <button
              v-for="mod in issue.mods"
              :key="mod"
              type="button"
              class="rounded bg-bg-active px-1 font-mono text-[0.6rem] text-text-dim hover:text-accent-primary"
              :title="t('点击在排序页中定位')"
              @click="locate(mod)"
            >{{ mod }}</button>
          </div>
        <p class="mt-1 text-[0.68rem] leading-4 text-text-main">{{ issue.message }}</p>
        <!-- 引导修复(§5 映射表):仅 missing_dependency(已装未启用)可修;其余灰字去向指引 -->
        <div v-if="issue.type === 'missing_dependency'" class="mt-1 flex items-center gap-1.5">
          <button
            v-for="mod in fixableMods(issue)"
            :key="mod"
            type="button"
            class="rounded bg-accent-success px-2 py-0.5 text-[0.6rem] font-bold text-on-accent-success hover:bg-accent-success/90"
            :title="t('启用该模组及其已装依赖(产草稿,就地确认)')"
            @click="startFix(mod, issue)"
          ><span class="flex items-center gap-1"><AppIcon name="wrench" :size="11" />{{ t('修复:启用') }} {{ mod }}</span></button>
          <button
            v-for="mod in unfixableMissing(issue)"
            :key="`m-${mod}`"
            type="button"
            class="cursor-not-allowed rounded bg-bg-muted px-2 py-0.5 text-[0.6rem] text-text-disabled"
            :title="t('依赖未安装,无法引导修复')"
          >{{ t('未安装') }} {{ mod }}{{ t('——去补全页') }}</button>
        </div>
        <p v-else-if="fixHint(issue)" class="mt-1 text-[0.6rem] text-text-disabled">{{ fixHint(issue) }}</p>
        <!-- 内联确认卡(kind=fix,不进排序页横幅) -->
        <div v-if="fixPlan && fixPlan.issueId === issue.id" class="mt-1.5 rounded border border-accent-primary/50 bg-accent-primary/10 p-2 text-[0.65rem]">
          <p class="font-bold">{{ fixPlan.plan.note }}</p>
          <p class="text-text-subtle">{{ t('将启用') }} {{ fixPlan.to_enable.join('、') }}{{ t(';应用后自动重跑诊断。') }}<span v-if="fixPlan.plan.changes.length" class="font-mono">{{ fixPlan.plan.changes.length }} {{ t('处变更') }}</span></p>
          <div class="mt-1 flex gap-1">
            <button type="button" class="flex items-center gap-1 rounded bg-accent-success px-2 py-0.5 font-bold text-on-accent-success hover:bg-accent-success/90" @click="applyFix"><AppIcon name="check" :size="11" />{{ t('应用') }}</button>
            <button type="button" class="rounded bg-bg-muted px-2 py-0.5" @click="fixPlan = null">{{ t('取消') }}</button>
          </div>
        </div>
        <p v-if="issue.evidence" class="mt-0.5 break-all font-mono text-[0.6rem] text-text-subtle">{{ issue.evidence }}</p>
        <ul v-if="issue.suggested_actions?.length" class="mt-1 list-inside list-disc text-[0.65rem] text-text-dim">
          <li v-for="(action, i) in issue.suggested_actions" :key="i">{{ action }}</li>
        </ul>
      </div>
    </div>

    <!-- 日志：应用 -->
    <div v-else-if="active === 'log' && logSource === 'app'" class="flex-1 overflow-y-auto p-2">
      <div class="mb-2 flex items-center gap-2">
        <span class="text-[0.65rem] text-text-subtle">{{ modStore.appLog.path }}</span>
        <button class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-0.5 text-[0.65rem] hover:bg-bg-hover" @click="loadAppLog"><AppIcon name="refresh" :size="11" />{{ t('刷新') }}</button>
      </div>
      <pre class="whitespace-pre-wrap rounded-md bg-bg-deep p-2 font-mono text-[0.6rem] leading-4 text-text-dim">{{ appLogText || t('暂无应用日志') }}</pre>
    </div>

    <!-- 存档：这个存档用过哪些模组 -->
    <div v-else-if="active === 'saves'" class="flex min-h-0 flex-1 gap-1 p-2">
      <div class="flex w-56 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center gap-1 border-b border-border-base px-2 py-1.5">
          <span class="text-[0.65rem] font-bold text-text-subtle">{{ t('存档') }}</span>
          <span class="text-[0.6rem] text-text-subtle">{{ modStore.saves.length }}</span>
          <button type="button" class="ml-auto rounded px-1 text-[0.6rem] text-text-subtle hover:bg-bg-hover" :title="t('刷新存档列表')" @click="loadSaves"><AppIcon name="refresh" :size="10" /></button>
        </div>
        <div class="flex-1 overflow-y-auto p-1">
          <button
            v-for="save in modStore.saves"
            :key="save.path"
            type="button"
            class="mb-0.5 block w-full rounded-md px-2 py-1.5 text-left text-[0.65rem]"
            :class="selectedSave?.path === save.path ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-dim hover:bg-bg-hover'"
            @click="openSave(save)"
          >
            <span class="block truncate font-semibold">{{ save.name }}</span>
            <span class="block text-[0.55rem] text-text-subtle">{{ save.game_version || '—' }} · {{ save.mod_count }} {{ t('模组') }}</span>
          </button>
          <p v-if="!modStore.saves.length" class="p-2 text-[0.6rem] leading-4 text-text-subtle"> {{ t('没找到存档。目录：') }}{{ modStore.savesPath || '—' }}
          </p>
        </div>
      </div>
      <div class="flex min-w-0 flex-1 flex-col overflow-y-auto rounded-md border border-border-base bg-bg-surface p-3">
        <template v-if="saveDetails">
          <div class="flex flex-wrap items-center gap-2">
            <span class="text-sm font-bold text-text-main">{{ saveDetails.name }}</span>
            <span class="text-[0.65rem] text-text-subtle">{{ saveDetails.game_version || '—' }} · {{ saveDetails.mod_ids.length }} {{ t('模组') }}</span>
            <button
              type="button"
              class="ml-auto rounded bg-accent-primary/90 px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary"
              @click="applySave"
            >{{ t('应用该存档顺序') }}</button>
          </div>
          <div class="mt-2 flex flex-wrap gap-1.5 text-[0.65rem]">
            <span class="rounded bg-accent-success/15 px-1.5 py-0.5 text-accent-success">{{ t('已装') }} {{ saveDetails.resolved.length }}</span>
            <span v-if="saveDetails.inactive.length" class="rounded bg-accent-warn/15 px-1.5 py-0.5 text-accent-warn">{{ t('未启用') }} {{ saveDetails.inactive.length }}</span>
            <span v-if="saveDetails.unknown.length" class="rounded bg-accent-danger/15 px-1.5 py-0.5 text-accent-danger">{{ t('缺失/未知') }} {{ saveDetails.unknown.length }}</span>
          </div>
          <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">{{ t('应用会先创建快照，再按这个存档里记录的模组顺序替换当前启用列表；未知模组会被跳过。') }}</p>
          <div v-if="saveDetails.unknown.length" class="mt-2 rounded border border-accent-danger/30 bg-accent-danger/5 p-2">
            <p class="mb-1 text-[0.65rem] font-bold text-accent-danger">{{ t('缺失/未知') }}</p>
            <p class="break-all font-mono text-[0.6rem] leading-4 text-text-subtle">{{ saveDetails.unknown.slice(0, 80).join(' · ') }}</p>
          </div>
          <div class="mt-2 rounded border border-border-base/50 bg-bg-deep/50 p-2">
            <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('存档模组顺序') }}</p>
            <p class="break-all font-mono text-[0.6rem] leading-4 text-text-dim">{{ saveDetails.resolved.slice(0, 120).join(' → ') }}</p>
          </div>
        </template>
        <div v-else class="flex h-full items-center justify-center text-[0.65rem] text-text-subtle"> {{ t('选择左侧存档查看它用过的模组。') }} </div>
      </div>
    </div>

    <!-- 二分找坏模组 -->
    <div v-else-if="active === 'bisect'" class="flex-1 overflow-y-auto p-3">
      <div class="max-w-2xl rounded-md border border-border-base bg-bg-surface p-3 text-xs">
        <div class="flex items-center gap-2">
          <span class="text-sm font-bold">{{ t('二分找坏模组') }}</span>
          <span class="text-[0.65rem] text-text-subtle">{{ t('每轮停用一半候选；你启动游戏确认是否仍报错，直到只剩一个') }}</span>
        </div>
        <template v-if="modStore.bisect?.found">
          <div class="mt-3 rounded-md border border-accent-success/40 bg-accent-success/10 p-3">
            <p class="text-sm font-bold text-accent-success">{{ t('嫌疑模组：') }}{{ modStore.bisect.found }}</p>
            <p class="mt-1 text-[0.65rem] text-text-subtle">{{ t('原启用列表已恢复；可以先看它的日志/依赖，再决定停用或换替代。') }}</p>
          </div>
          <button type="button" class="mt-3 rounded bg-bg-muted px-3 py-1.5 text-[0.7rem] hover:bg-bg-hover" @click="modStore.bisect = null">{{ t('再找一次') }}</button>
        </template>
        <template v-else-if="modStore.bisect">
          <div class="mt-3 grid grid-cols-3 gap-2 text-center">
            <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold">{{ modStore.bisect.round }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('轮次') }}</div></div>
            <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold text-accent-warn">{{ modStore.bisect.remaining }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('剩余候选') }}</div></div>
            <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold text-accent-danger">{{ modStore.bisect.disabled.length }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('本轮停用') }}</div></div>
          </div>
          <p class="mt-2 text-[0.65rem] leading-4 text-text-subtle"> {{ t('本轮已停用：') }}<span class="font-mono">{{ modStore.bisect.disabled.slice(0, 40).join(', ') }}</span>
          </p>
          <div class="mt-3 flex flex-wrap gap-1.5">
            <button type="button" class="rounded bg-accent-primary/90 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="modStore.launchGame()">{{ t('启动游戏测试') }}</button>
            <button type="button" class="rounded bg-accent-danger/90 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-danger hover:bg-accent-danger" @click="modStore.bisectStep(true)">{{ t('仍然报错') }}</button>
            <button type="button" class="rounded bg-accent-success/90 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-success hover:bg-accent-success" @click="modStore.bisectStep(false)">{{ t('正常了') }}</button>
            <button type="button" class="rounded bg-bg-muted px-3 py-1.5 text-[0.7rem] hover:bg-bg-hover" @click="modStore.bisectCancel()">{{ t('取消并恢复原列表') }}</button>
          </div>
          <p class="mt-2 text-[0.6rem] leading-4 text-text-subtle">{{ t('每轮会写 ModsConfig；开始时会自动快照，结束/取消都会把原列表写回去。') }}</p>
        </template>
        <template v-else>
          <p class="mt-3 text-[0.65rem] leading-4 text-text-subtle"> {{ t('开始后 RimForge 会把可二分的启用模组分半停用，并写入 ModsConfig。你启动游戏看是否还报错： 仍报错 → 问题在停用的一半；正常了 → 问题在保留的一半。反复几次即可锁定。') }} </p>
          <button type="button" class="mt-3 rounded bg-accent-primary/90 px-3 py-1.5 text-[0.7rem] font-bold text-on-accent-primary hover:bg-accent-primary" @click="modStore.bisectStart()">{{ t('开始二分') }}</button>
        </template>
      </div>
    </div>

    <!-- Harmony 补丁内省 -->
    <div v-else-if="active === 'harmony'" class="flex-1 overflow-y-auto p-3">
      <div class="max-w-3xl rounded-md border border-border-base bg-bg-surface p-3 text-xs">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-sm font-bold">{{ t('Harmony 补丁内省') }}</span>
          <span class="text-[0.65rem] text-text-subtle">{{ t('只读解析已启用模组的 DLL，不运行模组代码；推断规则以最低优先级参与排序') }}</span>
          <button type="button" class="ml-auto rounded bg-accent-primary/90 px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary disabled:opacity-40" :disabled="harmonyLoading" @click="scanHarmony">{{ harmonyLoading ? t('扫描中…') : t('扫描 DLL') }}</button>
          <button v-if="harmony?.rules?.length" type="button" class="rounded bg-accent-cool/90 px-2.5 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-cool" @click="applyHarmony">{{ t('应用推断规则') }}</button>
          <button v-if="harmony?.applied" type="button" class="rounded bg-bg-muted px-2.5 py-1 text-[0.65rem] hover:bg-bg-hover" @click="clearHarmony">{{ t('清除推断规则') }}</button>
        </div>
        <p v-if="harmonyNotice" class="mt-1 text-[0.6rem]" :class="harmonyNoticeError ? 'text-accent-danger' : 'text-text-subtle'">{{ harmonyNotice }}</p>
        <div v-if="harmony" class="mt-3 grid grid-cols-4 gap-2 text-center">
          <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold">{{ harmony.patch_count ?? harmony.patches?.length ?? 0 }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('补丁') }}</div></div>
          <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold text-accent-danger">{{ harmony.conflicts?.length ?? 0 }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('同方法冲突') }}</div></div>
          <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold text-accent-cool">{{ harmony.rules?.length ?? 0 }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('可推断规则') }}</div></div>
          <div class="rounded bg-bg-muted p-2"><div class="text-lg font-bold">{{ harmony.scanned_dlls ?? 0 }}</div><div class="text-[0.6rem] text-text-subtle">{{ t('扫描 DLL') }}</div></div>
        </div>
        <p v-if="harmony?.error" class="mt-2 rounded border border-accent-danger/30 bg-accent-danger/5 p-2 text-[0.65rem] text-accent-danger">{{ harmony.error.message }}</p>
        <template v-if="harmony?.conflicts?.length">
          <p class="mt-3 mb-1 text-[0.65rem] font-bold text-accent-danger">{{ t('多个模组补同一个方法（') }}{{ harmony.conflicts.length }}）</p>
          <p class="mb-1 text-[0.6rem] leading-4 text-text-subtle"> {{ t('不一定是错误：Harmony 会按加载顺序执行各家的 prefix/postfix；只有功能重叠或游戏里出现异常时，才需要点模组名定位、停用其中一个再测。') }} </p>
          <div class="max-h-40 overflow-auto rounded border border-border-base/50 bg-bg-deep/50 p-1.5 font-mono text-[0.6rem] leading-4">
            <div v-for="item in harmony.conflicts.slice(0, 40)" :key="item.target" class="flex items-center gap-2 border-b border-border-base/20 py-0.5 last:border-0">
              <span class="min-w-0 flex-1">
                <span class="text-text-subtle">{{ item.target }} ← </span>
                <template v-for="(mod, index) in item.mods" :key="mod">
                  <span v-if="index" class="text-text-subtle">, </span>
                  <button
                    type="button"
                    class="text-accent-cool underline hover:text-accent-primary"
                    :title="t('在排序页定位该模组')"
                    @click="locate(mod)"
                  >{{ mod }}</button>
                  <span
                    v-for="kind in item.kinds?.[mod] || []"
                    :key="kind"
                    class="ml-0.5 rounded px-1 text-[0.55rem]"
                    :class="kindClass(kind)"
                    :title="kindTitle(kind)"
                  >{{ kind }}</span>
                </template>
              </span>
              <button
                v-if="item.mods.length > 1"
                type="button"
                class="shrink-0 rounded bg-accent-primary/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-primary hover:bg-accent-primary/25"
                :title="t('在排序页同时选中并显示冲突双方')"
                @click="locateAll(item.mods)"
              >{{ t('定位双方') }}</button>
            </div>
          </div>
        </template>
        <p v-else-if="harmony && !harmony.error" class="mt-2 text-[0.6rem] leading-4 text-accent-success"> {{ t('未发现多个模组补同一个方法。') }} </p>
        <template v-if="harmony?.rules?.length">
          <p class="mt-3 mb-1 text-[0.65rem] font-bold text-accent-cool">{{ t('推断的 loadAfter 规则') }}</p>
          <p class="mb-1 text-[0.6rem] leading-4 text-text-subtle"> {{ t('目标类型属于另一个模组时才会生成；点右上「应用推断规则」后以最低优先级参与排序（本次运行有效，不写 About.xml / 用户规则），需要时再点「清除推断规则」。') }} </p>
          <div class="max-h-40 overflow-auto rounded border border-border-base/50 bg-bg-deep/50 p-1.5 font-mono text-[0.6rem] leading-4">
            <div v-for="item in harmony.rules.slice(0, 60)" :key="`${item.package_id}|${item.target_id}`" class="border-b border-border-base/20 py-0.5 last:border-0">
              {{ item.package_id }} → {{ item.target_id }}
            </div>
          </div>
        </template>
        <p v-if="!harmony" class="mt-3 text-[0.65rem] leading-4 text-text-subtle"> {{ t('点击「扫描 DLL」读取启用模组的 Assemblies；目标类型属于另一个模组时，会生成一条低优先级 loadAfter 提示。冲突表示多个模组补同一个方法，需要人工判断。') }} </p>
      </div>
    </div>

    <!-- 依赖图 -->
    <div v-else class="flex-1 overflow-y-auto p-3">
      <p class="mb-2 text-[0.65rem] text-text-subtle">{{ t('箭头方向：模组 → 其依赖的模组。红色表示依赖未启用。') }}</p>
      <div class="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-1.5">
        <div v-for="edge in edges" :key="edge.key" class="flex items-center gap-1.5 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 text-[0.65rem]">
          <span class="min-w-0 flex-1 truncate text-text-main">{{ edge.from }}</span>
          <span :class="edge.missing ? 'text-accent-danger' : 'text-text-subtle'">─▶</span>
          <span class="min-w-0 flex-1 truncate" :class="edge.missing ? 'text-accent-danger' : 'text-text-dim'">{{ edge.to }}</span>
          <span v-if="edge.missing" class="rounded bg-accent-danger/15 px-1 text-[0.6rem] text-accent-danger">{{ t('缺失') }}</span>
        </div>
      </div>
      <p v-if="!edges.length" class="p-4 text-center text-xs text-text-subtle">{{ t('当前列表没有依赖关系。') }}</p>
    </div>
  </div>
</template>

<script setup>
import { inject, computed, onMounted, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { useConfirmStore } from '../stores/confirm'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import TabButton from '../components/TabButton.vue'
import AppIcon from '../components/AppIcon.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()
const confirm = useConfirmStore()
onMounted(async () => {
  await modStore.loadLogs()
  modStore.loadIssues()
  void modStore.loadSaves()
  void modStore.bisectStatus()
  if (modStore.logFiles.length) openFile(modStore.logFiles[0].name)
})

const tabs = [
  { id: 'log', label: t('日志'), tour: 'diagnostics-tab' },
  { id: 'attribution', label: t('错误归因') },
  { id: 'troubleshoot', label: t('故障排除') },
  { id: 'saves', label: t('存档') },
  { id: 'bisect', label: t('找坏模组') },
  { id: 'harmony', label: t('Harmony 内省') },
  { id: 'graph', label: t('依赖图') },
]
const active = computed({
  get: () => ui.diagnosticsTab,
  set: (value) => { ui.diagnosticsTab = value },
})

const selectedSave = ref(null)
const saveDetails = ref(null)
const harmony = ref(null)
const harmonyLoading = ref(false)
// 扫描结果就地显示,不再用右下角 toast:那里会盖住页脚 MCP 状态/操作区
const harmonyNotice = ref('')
const harmonyNoticeError = ref(false)

async function scanHarmony() {
  harmonyLoading.value = true
  harmonyNoticeError.value = false
  try {
    const report = await call('harmony_scan', false)
    harmony.value = report
    const patches = report?.patch_count ?? report?.patches?.length ?? 0
    const conflicts = report?.conflicts?.length || 0
    const rules = report?.rules?.length || 0
    if (report?.error) {
      harmonyNoticeError.value = true
      harmonyNotice.value = t('扫描失败：{n0}', { n0: report.error.message || t('未知错误') })
    } else {
      harmonyNotice.value = t('上次扫描：{n0} 个补丁 · {n1} 处同方法补丁 · {n2} 条可推断规则 · {n3} 个 DLL', { n0: patches, n1: conflicts, n2: rules, n3: report?.scanned_dlls ?? 0 })
    }
  } catch {
    harmonyNoticeError.value = true
    harmonyNotice.value = t('扫描失败：DLL 读取异常')
  } finally {
    harmonyLoading.value = false
  }
}

async function applyHarmony() {
  const res = await call('harmony_apply_rules')
  if (res?.ok) {
    harmony.value = { ...harmony.value, applied: res.applied }
    toast.success(t('已应用 {n0} 条 Harmony 推断规则', { n0: res.applied }))
  } else if (res?.error) {
    toast.error(res.error.message)
  }
}

async function clearHarmony() {
  await call('harmony_clear_rules')
  harmony.value = { ...harmony.value, applied: 0 }
  toast.info(t('Harmony 推断规则已清除'))
}

async function loadSaves() {
  await modStore.loadSaves()
  if (selectedSave.value) {
    const still = modStore.saves.find((save) => save.path === selectedSave.value.path)
    if (!still) {
      selectedSave.value = null
      saveDetails.value = null
    }
  }
}

async function openSave(save) {
  selectedSave.value = save
  const res = await modStore.getSaveDetails(save.path)
  if (res?.ok) {
    saveDetails.value = res
  } else {
    saveDetails.value = null
    if (res?.error) toast.error(res.error.message)
  }
}

async function applySave() {
  if (!saveDetails.value) return
  const ok = await confirm.ask({
    title: t('按存档「{n0}」恢复顺序？', { n0: saveDetails.value.name }),
    message: t('会用这个存档记录的 {n0} 项模组替换当前启用列表；应用前自动快照，之后仍可回滚。', { n0: saveDetails.value.resolved.length }),
    confirmLabel: t('应用'),
  })
  if (!ok) return
  const res = await modStore.applySaveOrder(saveDetails.value.path)
  if (res?.ok && selectedSave.value) await openSave(selectedSave.value)
}

const activeFile = ref('')
const logSource = ref('game')
const logSources = [
  { value: 'game', label: t('游戏') },
  { value: 'app', label: t('应用') },
]

function setLogSource(value) {
  logSource.value = value
  if (value === 'app') loadAppLog()
}
const chosenLevels = ref([])
const logQuery = ref('')

const filteredBlocks = computed(() => {
  const normalized = logQuery.value.trim().toLowerCase()
  if (!normalized) return modStore.logBlocks
  return modStore.logBlocks.filter(
    (block) =>
      block.message.toLowerCase().includes(normalized) ||
      (block.details || '').toLowerCase().includes(normalized)
  )
})

// 堆栈默认按内容完整展开:旧版 max-h-24 只露六行,大片空白却让日志挤在一条缝里。
// 超长块(>40 行)才收成半屏,给「展开全部」自己决定,避免一屏塞不下多个块。
const expandedBlocks = ref(new Set())
const DETAIL_COLLAPSE_LINES = 40

function detailsCollapsible(block) {
  return (block.details || '').split('\n').length > DETAIL_COLLAPSE_LINES
}

function detailsOpen(block) {
  return !detailsCollapsible(block) || expandedBlocks.value.has(block.id)
}

function blockExpanded(id) {
  return expandedBlocks.value.has(id)
}

function toggleBlockExpand(id) {
  const next = new Set(expandedBlocks.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  expandedBlocks.value = next
}

async function copyBlock(block) {
  const text = [block.message, block.details].filter(Boolean).join('\n')
  try {
    await navigator.clipboard.writeText(text)
    toast.success(t('错误块已复制'))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

// ---- 引导修复(§5):仅 missing_dependency 已装未启用可修;就地内联确认,不进排序页横幅 ----
const fixPlan = ref(null)
const allModsMap = computed(() => {
  const map = new Map()
  for (const mod of [...modStore.activeMods, ...modStore.inactiveMods]) {
    map.set(mod.packageId, mod)
  }
  return map
})

function fixableMods(issue) {
  return (issue.mods || []).filter((pid) => allModsMap.value.has(pid) && !modStore.activeIds.includes(pid))
}

function unfixableMissing(issue) {
  return (issue.mods || []).filter((pid) => !allModsMap.value.has(pid))
}

function fixHint(issue) {
  if (issue.type === 'incompatible') return t('无引导修复:互斥需要你决定禁用哪一个(排序页手动处理)')
  if (issue.type === 'duplicate_package_id') return t('无引导修复:去模组页「残留扫描」清理重复包')
  if (issue.type === 'rule_violation') return t('无引导修复:排序页右栏「规则」页签查看相关规则')
  if (issue.type === 'version_unsupported') return t('无引导修复:找模组更新,或确认游戏版本')
  return ''
}

async function startFix(packageId, issue) {
  const res = await modStore.createFixPlan(packageId)
  if (res?.ok) {
    fixPlan.value = { issueId: issue.id, plan: res.plan, to_enable: res.to_enable }
  } else if (res?.error) {
    toast.error(res.error.message)
  }
}

async function applyFix() {
  const entry = fixPlan.value
  if (!entry) return
  const res = await modStore.confirmPlan(entry.plan.plan_id, modStore.currentOrderForConfirm())
  if (res?.stale) {
    // fix plan 同走 stale 保护:就地二次确认
    const retry = await modStore.confirmPlan(entry.plan.plan_id, modStore.currentOrderForConfirm(), true)
    if (!retry?.applied) {
      toast.error(retry?.error?.message || t('应用失败'))
      return
    }
  } else if (!res?.applied) {
    toast.error(res?.error?.message || t('应用失败'))
    return
  }
  fixPlan.value = null
  toast.success(t('修复已应用,重新诊断中…'))
  await modStore.loadIssues() // 修完自动重跑诊断(MO2 startGuidedFix 语义)
}

function locate(packageId) {
  if (!modStore.activeIds.includes(packageId)) {
    toast.warning(t('{n0} 不在当前启用列表中', { n0: packageId }))
    return
  }
  ui.locateMod(packageId)
}

function kindClass(kind) {
  if (kind === 'transpiler') return 'bg-accent-danger/15 text-accent-danger'
  if (kind === 'prefix') return 'bg-accent-warn/15 text-accent-warn'
  return 'bg-bg-active text-text-subtle'
}

function kindTitle(kind) {
  if (kind === 'prefix') return t('prefix:会在原方法前后插入逻辑，甚至可拦截原方法；多个 prefix 同时存在时需要实测')
  if (kind === 'transpiler') return t('transpiler:直接改写 IL，多个 transpiler 叠加风险最高')
  if (kind === 'finalizer') return t('finalizer:负责异常处理，通常可以共存')
  return t('postfix:原方法执行后追加，多个 postfix 通常可以共存')
}

// 同方法冲突要看双方:一起定位,排序页临时只显示这几条,避免滚到一个看不到另一个
function locateAll(packageIds) {
  const known = (packageIds || []).filter(
    (pid) =>
      modStore.activeIds.includes(pid) ||
      modStore.inactiveMods.some((mod) => mod.packageId === pid)
  )
  if (!known.length) {
    toast.warning(t('冲突模组都不在当前环境中'))
    return
  }
  if (known.length === 1) {
    locate(known[0])
    return
  }
  ui.locateMods(known)
}

const levels = [
  { value: 'ERROR', label: 'ERROR', chip: 'bg-accent-danger/15 text-accent-danger' },
  { value: 'WARNING', label: 'WARNING', chip: 'bg-accent-warn/15 text-accent-warn' },
  { value: 'EXCEPTION', label: 'EXCEPTION', chip: 'bg-accent-cool/15 text-accent-cool' },
]

watch(active, (tab) => {
  if (tab === 'attribution' && activeFile.value) modStore.loadErrorSummary(activeFile.value)
  if (tab === 'log' && logSource.value === 'app') loadAppLog()
})

const appLogText = computed(() => (modStore.appLog?.lines || []).join('\n'))

async function loadAppLog() {
  await modStore.getAppLog(300)
}

const tailing = ref(false)
async function toggleTail() {
  if (!activeFile.value) return
  if (tailing.value) {
    await modStore.logTailStop(activeFile.value)
    tailing.value = false
  } else {
    const res = await modStore.logTailStart(activeFile.value)
    if (res?.ok) {
      tailing.value = true
      toast.success(t('实时监控已开启（每秒轮询增量）'))
    }
  }
}

async function uploadRentry() {
  if (!activeFile.value) return
  await modStore.shareLogToRentry(activeFile.value)
}

async function openFile(name) {
  activeFile.value = name
  tailing.value = false
  await modStore.readLogBlocks(name, chosenLevels.value)
}

async function toggleLevel(value) {
  const index = chosenLevels.value.indexOf(value)
  if (index >= 0) chosenLevels.value.splice(index, 1)
  else chosenLevels.value.push(value)
  if (activeFile.value) await modStore.readLogBlocks(activeFile.value, chosenLevels.value)
}

const summary = computed(() => modStore.errorSummary || {})
const patternEntries = computed(() => Object.entries(summary.value.by_pattern || {}))
const suspectEntries = computed(() => Object.entries(summary.value.suspect_mods || {}))

const edges = computed(() => {
  const list = []
  for (const mod of modStore.activeMods) {
    for (const dep of mod.dependencies || []) {
      list.push({
        key: `${mod.packageId}->${dep}`,
        from: modStore.modNameMap[mod.packageId] || mod.packageId,
        to: modStore.modNameMap[dep] || dep,
        missing: !modStore.activeIds.includes(dep),
      })
    }
  }
  return list
})

function levelClass(level) {
  return {
    ERROR: 'bg-accent-danger/15 text-accent-danger',
    WARNING: 'bg-accent-warn/15 text-accent-warn',
    EXCEPTION: 'bg-accent-cool/15 text-accent-cool',
  }[level] || 'bg-bg-active text-text-dim'
}

// 软警告(Issue.soft):Waylith 1.7 兼容 1.6 模组,低强度展示
function softWarning(issue) {
  return issue.soft === true && issue.severity === 'warning'
}

function severityLabel(issue) {
  if (softWarning(issue)) return t('软警告')
  return { error: t('错误'), warning: t('警告'), info: t('提示') }[issue.severity] || issue.severity
}

function formatSize(chars) {
  const size = Number(chars) || 0
  if (size >= 1024 * 1024) return `${(size / 1024 / 1024).toFixed(1)} MB`
  if (size >= 1024) return `${(size / 1024).toFixed(1)} KB`
  return t('{n0} 字', { n0: size })
}
function severityClass(issue) {
  if (softWarning(issue)) return 'bg-accent-warn/10 text-accent-warn/70'
  return {
    error: 'bg-accent-danger/15 text-accent-danger',
    warning: 'bg-accent-warn/15 text-accent-warn',
    info: 'bg-bg-active text-text-dim',
  }[issue.severity] || 'bg-bg-active text-text-dim'
}
</script>
