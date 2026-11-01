<template>
  <div class="flex h-full w-full flex-col gap-1">
    <PlanBanner />
    <AliasDraftBanner />
    <div class="flex min-h-0 flex-1 gap-1">
      <!-- 左：选中模组详情（缩略图 + 元数据） -->
      <section v-if="ui.sortCols.details" class="flex w-56 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold text-text-dim">模组详情</div>
        <div class="flex-1 overflow-y-auto p-2 text-xs text-text-dim">
          <template v-if="selectedMod">
            <img
              v-if="selectedPreview"
              :src="selectedPreview"
              class="mb-2 w-full rounded-md border border-border-base object-cover"
              loading="lazy"
            />
            <div v-else class="mb-2 flex h-28 items-center justify-center rounded-md border border-dashed border-border-base text-[0.65rem] text-text-subtle">无预览图</div>
            <p class="text-sm font-bold text-text-main">{{ selectedMod.name }}</p>
            <dl class="mt-1.5 space-y-1 text-[0.65rem]">
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">包 ID</dt><dd class="min-w-0 break-all font-mono">{{ selectedMod.packageId }}</dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">作者</dt><dd class="min-w-0 break-all">{{ selectedMod.author || '—' }}</dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">版本</dt><dd>{{ selectedMod.version || '—' }}</dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">来源</dt><dd>
                <span class="rounded bg-bg-active px-1 text-[0.6rem]">{{ selectedMod.source }}</span>
                <span v-if="positionOf(selectedMod.packageId)" class="ml-1 text-text-subtle">#{{ positionOf(selectedMod.packageId) }}</span>
              </dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">标签</dt><dd>
                <span v-if="selectedUserData.tags?.length" class="flex flex-wrap gap-0.5">
                  <span v-for="tag in selectedUserData.tags" :key="tag" class="rounded bg-bg-active px-1">{{ tag }}</span>
                </span>
                <button v-else class="text-accent-cool underline" @click="ui.navigate('inventory')">去添加</button>
              </dd></div>
            </dl>
            <div v-if="userDataNote" class="mt-1.5 rounded bg-bg-muted p-1.5 text-[0.65rem] text-text-subtle">{{ userDataNote }}</div>
            <div class="mt-2 grid grid-cols-2 gap-1">
              <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.rulesOpen = true">规则</button>
              <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('inventory')">模组页</button>
              <button class="col-span-2 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('diagnostics')">依赖与诊断</button>
            </div>
          </template>
          <div v-else class="flex h-full flex-col items-center justify-center gap-2 text-center">
            <p class="text-[0.7rem] text-text-subtle">点击任意模组行查看详情</p>
            <p class="text-[0.6rem] text-text-subtle">拖拽调整顺序 · 右键更多操作 · Ctrl+S 保存</p>
          </div>
        </div>
      </section>

      <!-- 中：停用列表（库） -->
      <section
        v-if="ui.sortCols.inactive"
        class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface"
        @dragover="onSectionDragOver"
        @drop="onSectionDrop('inactive', $event)"
      >
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
          <span class="size-1.5 shrink-0 rounded-full bg-accent-cool"></span>
          <span class="text-xs font-bold text-text-dim">停用列表</span>
          <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ inactiveFiltered.length }} / {{ modStore.inactiveMods.length }} 项</span>
          <div class="ml-auto flex items-center gap-1">
            <div class="relative">
              <AppIcon name="search" :size="11" class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-text-subtle" />
              <input
                v-model="inactiveQuery"
                type="text"
                placeholder="搜索名称 / packageId"
                class="w-32 rounded-md border border-border-base bg-bg-inset py-0.5 pl-6 pr-5 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              />
              <button
                v-if="inactiveQuery"
                type="button"
                class="absolute right-1 top-1/2 -translate-y-1/2 text-text-subtle hover:text-text-main"
                title="清空搜索"
                @click="inactiveQuery = ''"
              ><AppIcon name="x" :size="10" /></button>
            </div>
            <button
              v-for="chip in sourceChips"
              :key="`inactive-${chip.value}`"
              type="button"
              class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
              :class="inactiveSourceFilter === chip.value ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover'"
              @click="inactiveSourceFilter = chip.value"
            >{{ chip.label }}</button>
          </div>
        </div>
        <div class="flex-1 overflow-y-auto">
          <div
            v-for="mod in inactiveFiltered"
            :key="mod.packageId"
            draggable="true"
            class="row-cv flex cursor-pointer items-center gap-2 border-b border-l-2 border-border-base/50 px-3 py-1.5 text-xs"
            :style="{ borderLeftColor: stripeColor(mod) }"
            :class="[
              selectedId === mod.packageId ? 'bg-accent-primary/10 text-text-main' : 'text-text-dim hover:bg-bg-hover',
              dragPid === mod.packageId ? 'opacity-40' : '',
              dropHint.list === 'inactive' && dropHint.pid === mod.packageId
                ? (dropHint.where === 'before' ? 'drop-before' : 'drop-after')
                : '',
            ]"
            :title="rowTitle(mod, '点击查看详情；拖动可调整顺序')"
            @click="select(mod.packageId)"
            @dragstart="startDrag(mod.packageId, 'inactive', $event)"
            @dragover="onRowDragOver(mod.packageId, 'inactive', $event)"
            @drop="onRowDrop(mod.packageId, 'inactive', $event)"
            @dragend="endDrag"
          >
            <span class="cursor-grab select-none text-text-subtle" title="拖动排序">⠿</span>
            <AppIcon :name="sourceIconOf(mod)" :size="13" :title="sourceLabelOf(mod)" :class="sourceClassOf(mod)" />
            <span class="min-w-0 flex-1 truncate font-semibold">{{ aliasOf(mod) }}</span>
            <span
              v-if="lpBadgeOf(mod.packageId)"
              class="flex shrink-0 items-center gap-0.5 rounded bg-accent-primary/15 px-1 text-[0.55rem] font-bold text-accent-primary"
              :title="lpBadgeTitle(mod.packageId)"
            ><AppIcon name="languages" :size="9" />{{ lpBadgeOf(mod.packageId) }}</span>
            <span
              v-if="mpBadgeOf(mod.packageId)"
              class="shrink-0 rounded px-1 text-[0.55rem] font-bold"
              :class="mpBadgeOf(mod.packageId).badge_class"
              :title="mpBadgeTitle(mod.packageId)"
            >MP</span>
            <span
              v-if="aiTouched.has(mod.packageId)"
              class="shrink-0 rounded bg-accent-primary/20 px-1 text-[0.6rem] font-bold text-accent-primary"
              title="AI 草稿建议改动此行(拖拽不受影响)"
            >AI</span>
            <button
              type="button"
              class="flex items-center gap-0.5 rounded px-1 text-[0.6rem] font-bold text-accent-success hover:bg-accent-success/10"
              title="重新启用（追加到列表末尾）"
              @click.stop="modStore.enableMod(mod.packageId)"
            ><AppIcon name="plus" :size="10" />启用</button>
          </div>
          <p v-if="!inactiveFiltered.length" class="p-3 text-center text-[0.65rem] leading-4 text-text-subtle">
            {{ modStore.inactiveMods.length ? '当前筛选/搜索条件下没有模组。' : '把启用列表中的模组拖到这里停用；保存后写入 ModsConfig。' }}
          </p>
        </div>
      </section>

      <!-- 右：启用列表（排序主区） -->
      <section
        class="flex min-w-0 flex-1 flex-col rounded-md border border-border-base bg-bg-surface"
        @dragover="onSectionDragOver"
        @drop="onSectionDrop('active', $event)"
      >
        <div class="border-b border-border-base px-3 py-2">
          <div class="flex items-center gap-2">
            <span class="size-1.5 shrink-0 rounded-full bg-accent-success"></span>
            <span class="text-xs font-bold text-text-dim">启用列表</span>
            <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ activeCount }} 项</span>
            <span
              v-if="dropPosition"
              class="rounded bg-accent-primary/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-primary"
            >插入到 #{{ dropPosition }}</span>
            <button
              v-if="modStore.sortWarnings.length || modStore.issues.length"
              type="button"
              class="flex items-center gap-1 rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn hover:bg-accent-warn/25"
              title="点击查看冲突与问题"
              @click="ui.issuesOpen = true"
            ><AppIcon name="alert" :size="11" />冲突/问题 {{ modStore.sortWarnings.length + modStore.issues.length }}</button>
            <div class="ml-auto flex items-center gap-1">
              <div class="relative">
                <AppIcon name="search" :size="11" class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-text-subtle" />
                <input
                  v-model="query"
                  type="text"
                  placeholder="搜索名称 / packageId"
                  class="w-36 rounded-md border border-border-base bg-bg-inset py-1 pl-6 pr-5 text-xs text-text-main outline-none focus:border-accent-primary/60"
                />
                <button
                  v-if="query"
                  type="button"
                  class="absolute right-1 top-1/2 -translate-y-1/2 text-text-subtle hover:text-text-main"
                  title="清空搜索"
                  @click="query = ''"
                ><AppIcon name="x" :size="10" /></button>
              </div>
              <button
                type="button"
                class="flex items-center rounded-md border border-border-base bg-bg-muted px-1.5 py-1"
                :class="hasActiveFilter ? 'text-accent-primary' : filtersOpen ? 'text-text-main' : 'text-text-subtle hover:text-text-main'"
                :title="filtersOpen ? '隐藏来源/状态筛选行' : '显示来源/状态筛选行'"
                @click="filtersOpen = !filtersOpen"
              ><AppIcon name="filter" :size="12" /></button>
              <div class="relative">
                <button
                  type="button"
                  class="flex items-center rounded-md border border-border-base bg-bg-muted px-1.5 py-1 text-text-subtle hover:bg-bg-hover hover:text-text-main"
                  title="显示/隐藏列"
                  @click="colsOpen = !colsOpen"
                ><AppIcon name="columns" :size="12" /></button>
                <div v-if="colsOpen" class="fixed inset-0 z-30" @click="colsOpen = false"></div>
                <div v-if="colsOpen" class="absolute right-0 top-7 z-40 w-32 rounded-md border border-border-strong bg-bg-elevated p-1 shadow-xl">
                  <label
                    v-for="col in colOptions"
                    :key="col.id"
                    class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-xs text-text-dim hover:bg-bg-hover"
                  >
                    <input
                      type="checkbox"
                      class="accent-accent-primary"
                      :checked="ui.sortCols[col.id]"
                      @change="ui.setSortCol(col.id, $event.target.checked)"
                    />
                    {{ col.label }}
                  </label>
                </div>
              </div>
            </div>
          </div>
          <div v-show="filtersOpen" class="mt-1 flex flex-wrap items-center gap-0.5">
            <span class="mr-1 text-[0.6rem] text-text-subtle">来源</span>
            <button
              v-for="chip in sourceChips"
              :key="`active-${chip.value}`"
              type="button"
              class="rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
              :class="sourceFilter === chip.value ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover'"
              @click="sourceFilter = chip.value"
            >{{ chip.label }}</button>
            <span class="mx-1 h-3 w-px bg-border-base"></span>
            <span class="mr-1 text-[0.6rem] text-text-subtle">状态</span>
            <button
              v-for="chip in filterChips"
              :key="chip.value"
              type="button"
              class="flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[0.6rem] font-bold"
              :class="filter === chip.value ? chip.active : 'text-text-subtle hover:bg-bg-hover'"
              @click="filter = chip.value"
            ><AppIcon v-if="chip.icon" :name="chip.icon" :size="10" />{{ chip.label }}</button>
          </div>
        </div>
        <div data-tour="sorting-active-list" data-explanation="启用列表:当前游戏加载顺序。拖拽跨栏调序,插入线决定落点;右键更多操作" class="flex-1 overflow-y-auto">
          <div v-if="isEmpty && !modStore.isScanning" class="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
            <p class="text-sm font-bold text-text-main">未检测到游戏</p>
            <p class="max-w-[320px] text-xs leading-4 text-text-subtle">请先配置 RimWorld 游戏目录，RimForge 会自动扫描模组与 ModsConfig.xml。</p>
            <button
              type="button"
              class="flex items-center gap-1.5 rounded-md bg-accent-primary px-4 py-2 text-xs font-bold text-on-accent-primary hover:bg-accent-primary/90"
              @click="ui.firstRunOpen = true"
            ><AppIcon name="settings" :size="13" />配置游戏路径</button>
            <button
              type="button"
              class="text-xs text-text-subtle underline hover:text-text-main"
              @click="ui.navigate('settings'); ui.settingsTab = 'paths'"
            >去设置页手动配置 →</button>
          </div>
          <template v-else>
            <div
              v-for="mod in filtered"
              :key="mod.packageId"
              draggable="true"
              class="row-cv flex cursor-pointer items-center gap-2 border-b border-l-2 border-border-base/50 px-3 py-1.5 text-xs"
              :style="{ borderLeftColor: stripeColor(mod) }"
              :class="[
                selectedId === mod.packageId ? 'bg-accent-primary/10 text-text-main' : 'text-text-dim hover:bg-bg-hover',
                dragPid === mod.packageId ? 'opacity-40' : '',
                dropHint.list === 'active' && dropHint.pid === mod.packageId
                  ? (dropHint.where === 'before' ? 'drop-before' : 'drop-after')
                  : '',
              ]"
              :title="rowTitle(mod)"
              @click="select(mod.packageId)"
              @contextmenu.prevent="openCtx(mod, $event)"
              @dragstart="startDrag(mod.packageId, 'active', $event)"
              @dragover="onRowDragOver(mod.packageId, 'active', $event)"
              @drop="onRowDrop(mod.packageId, 'active', $event)"
              @dragend="endDrag"
            >
              <span class="cursor-grab select-none text-text-subtle" title="拖动排序">⠿</span>
              <AppIcon :name="sourceIconOf(mod)" :size="13" :title="sourceLabelOf(mod)" :class="sourceClassOf(mod)" />
              <span class="w-7 text-right font-mono text-text-subtle">{{ positionOf(mod.packageId) }}</span>
              <span class="min-w-0 flex-1 truncate font-semibold">{{ aliasOf(mod) }}</span>
              <span
                v-if="lpBadgeOf(mod.packageId)"
                class="flex shrink-0 items-center gap-0.5 rounded bg-accent-primary/15 px-1 text-[0.55rem] font-bold text-accent-primary"
                :title="lpBadgeTitle(mod.packageId)"
              ><AppIcon name="languages" :size="9" />{{ lpBadgeOf(mod.packageId) }}</span>
              <span
                v-if="mpBadgeOf(mod.packageId)"
                class="shrink-0 rounded px-1 text-[0.55rem] font-bold"
                :class="mpBadgeOf(mod.packageId).badge_class"
                :title="mpBadgeTitle(mod.packageId)"
              >MP</span>
              <span
                v-if="aiTouched.has(mod.packageId)"
                class="shrink-0 rounded bg-accent-primary/20 px-1 text-[0.6rem] font-bold text-accent-primary"
                title="AI 草稿建议改动此行(拖拽不受影响)"
              >AI</span>
              <span
                v-if="severityOf(mod)"
                class="flex h-4 w-4 shrink-0 items-center justify-center"
                :title="issueTooltip(mod)"
              >
                <AppIcon
                  :name="severityOf(mod) === 'error' ? 'x-circle' : 'alert'"
                  :size="12"
                  :class="severityOf(mod) === 'error' ? 'text-accent-danger' : 'text-accent-warn'"
                />
              </span>
            </div>
            <p v-if="!filtered.length && !isEmpty" class="p-4 text-center text-xs text-text-subtle">无匹配项</p>
          </template>
        </div>
      </section>

      <!-- 最右：侧栏（标签 + 操作按钮组） -->
      <section v-if="ui.sortCols.sidebar" class="flex w-64 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex gap-1 border-b border-border-base p-1">
          <TabButton v-for="tab in tabs" :key="tab.id" :active="ui.sidebarTab === tab.id" @click="ui.sidebarTab = tab.id">
            {{ tab.label }}
          </TabButton>
        </div>
        <div class="flex-1 overflow-y-auto p-2 text-xs text-text-subtle">
          <!-- 临时：仅本次会话启用，下次启动 RimForge 自动移除 -->
          <template v-if="ui.sidebarTab === 'temp'">
            <p class="mb-2 text-[0.6rem] leading-4">
              标记为临时的模组会在下次启动 RimForge 时自动从启用列表移除；保存后游戏本次仍会加载。
            </p>
            <p v-if="!tempMods.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
              在启用列表右键选择「设为临时」。
            </p>
            <div
              v-for="mod in tempMods"
              :key="mod.packageId"
              class="mb-1 flex items-center gap-1 rounded-md border border-accent-warn/30 bg-accent-warn/5 px-2 py-1.5"
            >
              <span class="min-w-0 flex-1 truncate font-semibold text-text-dim">{{ mod.name }}</span>
              <button
                type="button"
                class="rounded px-1 text-[0.6rem] font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
                title="取消临时标记"
                @click="modStore.toggleTemp(mod.packageId)"
              >取消</button>
            </div>
          </template>

          <!-- 分组：把当前启用列表存为可复用方案 -->
          <template v-else-if="ui.sidebarTab === 'group'">
            <div class="mb-2 flex gap-1">
              <input
                v-model="groupName"
                type="text"
                placeholder="分组名称"
                class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
                @keyup.enter="saveGroup"
              />
              <button
                type="button"
                class="flex shrink-0 items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="modStore.isScanning"
                :title="modStore.isScanning ? '扫描进行中…' : '把当前启用列表保存为新分组'"
                @click="saveGroup"
              ><AppIcon name="save" :size="12" />保存当前</button>
            </div>
            <p v-if="!modStore.groups.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
              暂无分组。输入名称后把当前 {{ activeCount }} 项保存为分组。
            </p>
            <div
              v-for="group in modStore.groups"
              :key="group.id"
              class="mb-1 rounded-md border border-border-base bg-bg-muted px-2 py-1.5"
            >
              <div class="flex items-center gap-1">
                <span class="min-w-0 flex-1 truncate font-semibold text-text-dim">{{ group.name }}</span>
                <span class="text-[0.6rem]">{{ group.count }} 项</span>
              </div>
              <div class="mt-1 flex gap-1">
                <button
                  type="button"
                  class="flex items-center gap-1 rounded bg-accent-primary/90 px-2 py-0.5 text-[0.6rem] font-bold text-on-accent-primary hover:bg-accent-primary disabled:cursor-not-allowed disabled:opacity-50"
                  :disabled="modStore.isScanning"
                  title="用该分组替换启用列表（保存后写入 ModsConfig）"
                  @click="modStore.applyGroup(group.id)"
                ><AppIcon name="check" :size="10" />应用</button>
                <button
                  type="button"
                  class="flex items-center rounded px-1.5 py-0.5 text-text-subtle hover:bg-bg-hover hover:text-accent-danger"
                  title="删除分组"
                  @click="modStore.deleteGroup(group.id)"
                ><AppIcon name="trash" :size="11" /></button>
              </div>
            </div>
          </template>

          <!-- 备份：快照列表（快照的家,独立页已取消），可直接恢复 -->
          <template v-else>
            <div class="mb-2 flex items-center justify-between">
              <span class="text-[0.65rem] font-bold text-text-subtle">最近快照</span>
              <button
                type="button"
                class="flex items-center rounded p-0.5 text-text-subtle hover:bg-bg-hover hover:text-text-main"
                title="刷新快照列表"
                @click="modStore.loadSnapshots()"
              ><AppIcon name="refresh" :size="11" /></button>
            </div>
            <p v-if="!modStore.snapshots.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
              暂无快照。保存排序后会自动创建。
            </p>
            <div
              v-for="snapshot in modStore.snapshots.slice(0, backupShowAll ? undefined : 8)"
              :key="snapshot.snapshot_id"
              class="mb-1 rounded-md border border-border-base bg-bg-muted px-2 py-1.5"
            >
              <p class="truncate font-mono text-[0.6rem] text-text-dim">{{ snapshot.snapshot_id }}</p>
              <div class="flex items-center gap-1">
                <p class="min-w-0 flex-1 truncate text-[0.6rem]">{{ formatTime(snapshot.created_at) }} · {{ snapshot.reason }}</p>
                <button
                  type="button"
                  class="flex shrink-0 items-center gap-1 rounded px-1 text-[0.6rem] font-bold text-accent-cool hover:bg-bg-hover"
                  title="恢复该快照（恢复前会先备份当前状态）"
                  @click="confirmRestoreSnapshot(snapshot.snapshot_id)"
                ><AppIcon name="history" :size="10" />恢复</button>
              </div>
            </div>
            <button
              v-if="modStore.snapshots.length > 8 || backupShowAll"
              type="button"
              class="mt-1 w-full rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              @click="backupShowAll = !backupShowAll"
            >{{ backupShowAll ? '收起' : `显示全部（${modStore.snapshots.length}）` }}</button>
          </template>
        </div>

        <!-- 操作按钮组（RimCrow 布局：右侧栏底部） -->
        <div class="shrink-0 border-t border-border-base p-2">
          <div class="grid grid-cols-2 gap-1.5">
            <button
              type="button"
              :disabled="!modStore.isLive || modStore.isScanning"
              :title="modStore.isScanning ? '扫描进行中…' : (modStore.isLive ? '重新扫描模组目录与 ModsConfig' : '未检测到游戏，扫描不可用')"
              :class="modStore.isLive && !modStore.isScanning
                ? 'flex items-center justify-center gap-1 rounded-md bg-bg-inset px-2 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main'
                : 'flex cursor-not-allowed items-center justify-center gap-1 rounded-md bg-bg-muted px-2 py-1.5 text-xs font-bold text-text-disabled'"
              @click="modStore.rescan()"
            ><AppIcon name="refresh" :size="12" />{{ modStore.isScanning ? '扫描中…' : '扫描' }}</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 rounded-md bg-accent-primary/90 px-2 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
              @click="onAutoSort"
              data-tour="sorting-autosort"
              data-explanation="自动排序:按规则 + tier 分层一键排;破环时 toast 会给出解释"
            ><AppIcon name="sort" :size="12" />自动排序</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 rounded-md bg-bg-muted px-2 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              @click="modStore.resetOrder()"
            ><AppIcon name="undo" :size="12" />重置</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 rounded-md bg-accent-success px-2 py-1.5 text-xs font-bold text-on-accent-success hover:bg-accent-success/90"
              :class="modStore.isDirty ? 'pulse-unsaved' : ''"
              :title="modStore.isDirty ? '有未保存的更改（Ctrl+S 保存）' : '保存启用列表到 ModsConfig'"
              @click="onSave"
            ><AppIcon name="save" :size="12" />{{ modStore.isDirty ? '保存 *' : '保存' }}</button>
          </div>
          <div class="mt-1.5 grid grid-cols-2 gap-1.5">
            <!-- 只进不出:导入其他软件的排序(传输页折叠,docs/pages-spec.md §11) -->
            <button
              type="button"
              class="flex items-center justify-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              title="导入其他软件的排序清单（八格式自动识别,只进不出）"
              @click="importOpen = true"
            ><AppIcon name="download" :size="11" />导入清单</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              title="复制当前启用顺序为纯文本（对外仅此一种）"
              @click="onCopyOrder"
            ><AppIcon name="copy" :size="11" />复制排序</button>
          </div>
          <div class="mt-1.5 flex items-center gap-1">
            <span class="min-w-0 flex-1 text-center text-[0.6rem] text-text-subtle">保存前自动快照 · Ctrl+S</span>
            <button
              type="button"
              class="flex shrink-0 items-center gap-1 rounded px-1 text-[0.6rem] text-accent-cool underline"
              title="查看与上次保存的差异（Ctrl+D）"
              @click="ui.diffOpen = true"
            ><AppIcon name="eye" :size="10" />查看改动</button>
          </div>
        </div>
      </section>

    <!-- 行右键菜单 -->
    <div
      v-if="ctx.visible"
      class="fixed z-30 w-44 rounded-md border border-border-strong bg-bg-elevated py-1 shadow-xl"
      :style="{ left: ctx.x + 'px', top: ctx.y + 'px' }"
      @click.stop
    >
      <button
        v-for="item in ctxItems"
        :key="item.label"
        type="button"
        class="block w-full px-3 py-1.5 text-left text-xs text-text-dim hover:bg-bg-hover hover:text-text-main"
        @click="item.run()"
      >{{ item.label }}</button>
    </div>

    </div>

    <!-- 导入清单浮层(只进不出) -->
    <ImportOrderOverlay v-if="importOpen" @close="importOpen = false" />
  </div>
</template>

<script setup>
import { confirmRestoreSnapshot } from '../lib/snapshots'
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { toast } from '../lib/toast'
import TabButton from '../components/TabButton.vue'
import ImportOrderOverlay from '../components/ImportOrderOverlay.vue'
import PlanBanner from '../components/PlanBanner.vue'
import AliasDraftBanner from '../components/AliasDraftBanner.vue'
import AppIcon from '../components/AppIcon.vue'

const ui = useUiStore()
const modStore = useModStore()

// 「导入清单」浮层(传输页折叠的家)与备份页签「显示全部」
const importOpen = ref(false)
const backupShowAll = ref(false)

// AI 草稿行内 badge:changes[] 里所有 package_id 都标(不分 op 不分栏,拖拽热区不变)
const aiTouched = computed(() => modStore.planTouchedIds())
const detailAlternatives = ref([])

async function onCopyOrder() {
  // store.exportOrder 自行复制到剪贴板并提示;对外仅保留纯文本一种(只进不出)
  const res = await modStore.exportOrder('text')
  if (res?.error) toast.error(res.error.message)
}

const tabs = [
  { id: 'temp', label: '临时' },
  { id: 'group', label: '分组' },
  { id: 'backup', label: '备份' },
]

const query = ref('')
const selectedId = ref(null)
const filter = ref('all')
const sourceFilter = ref('all')
const inactiveSourceFilter = ref('all')
const dragPid = ref(null)
const dragFrom = ref(null)
// RimSort 的 InternalMove 语义：插入线画在目标行的上半/下半，落点决定最终序号。
const dropHint = reactive({ pid: null, list: null, where: 'before' })
function rowTitle(mod, hint = '') {
  const alias = modStore.userData?.[mod.packageId]?.alias?.trim()
  const base = `${alias ? `${alias}（${mod.name}）` : mod.name} · packageId：${mod.packageId}`
  return hint ? `${base} · ${hint}` : base
}

// RimSort 行语义：别名优先显示，用户颜色做左侧色条
function aliasOf(mod) {
  return modStore.userData?.[mod.packageId]?.alias?.trim() || mod.name
}

// RimSort 行首来源图标语义：工坊=Steam、核心/DLC=Ludeon 星标、本地=文件夹
const SOURCE_ICONS = {
  workshop: { icon: 'steam', cls: 'text-accent-cool', label: 'Steam 创意工坊模组' },
  core: { icon: 'star', cls: 'text-accent-primary', label: 'RimWorld 核心 / DLC' },
  local: { icon: 'folder', cls: 'text-text-subtle', label: '本地模组' },
}

function sourceMeta(mod) {
  return SOURCE_ICONS[mod.source] || { icon: 'box', cls: 'text-text-subtle', label: mod.source || '模组' }
}

function sourceIconOf(mod) {
  return sourceMeta(mod).icon
}

function sourceClassOf(mod) {
  return sourceMeta(mod).cls
}

function sourceLabelOf(mod) {
  return sourceMeta(mod).label
}

// ---- 多人联机兼容徽标(设置开关 + Multiplayer 已装时才有数据) ----
const mpMap = ref({})

async function loadMultiplayerBadges() {
  const res = await call('multiplayer_mods')
  if (res?.enabled) mpMap.value = res.items || {}
  else mpMap.value = {}
}

function normalizeMpId(packageId) {
  return String(packageId || '').toLowerCase().replace(/_(steam|local)$/, '')
}

function mpBadgeOf(packageId) {
  const item = mpMap.value[normalizeMpId(packageId)]
  return item && item.status > 0 ? item : null
}

function mpBadgeTitle(packageId) {
  const item = mpBadgeOf(packageId)
  if (!item) return ''
  const patch = item.has_patch ? '；已装兼容补丁声明' : ''
  return `联机兼容:${item.label} —— ${item.description}(${item.source === 'official' ? '官方表' : item.source === 'xml_only' ? '纯 XML 模组' : '无官方结论'}${patch})`
}

// ---- 翻译语言包徽标(RimCrow language_pack_ownership 语义,识别到语言包就显示) ----
const lpMap = ref({})

async function loadLanguagePacks() {
  const res = await call('language_packs_list')
  const items = Array.isArray(res?.items) ? res.items : []
  const map = {}
  for (const pack of items) map[pack.package_id] = pack
  lpMap.value = map
}

function lpBadgeOf(packageId) {
  const pack = lpMap.value[String(packageId || '').toLowerCase()]
  return pack ? pack.languages.join('/') : ''
}

function lpBadgeTitle(packageId) {
  const pack = lpMap.value[String(packageId || '').toLowerCase()]
  if (!pack) return ''
  const owners = (pack.owners || [])
    .map((owner) => owner.name || owner.package_id)
    .join('、')
  const target = owners || '未识别目标'
  return `翻译语言包 → ${target}(置信度:${pack.summary_confidence};支持语言:${pack.languages.join('/')})`
}

function stripeColor(mod) {
  return modStore.userData?.[mod.packageId]?.color || 'transparent'
}

// 可配置列（RimCrow visibleColumns 语义）：active 恒显
const colsOpen = ref(false)
const colOptions = [
  { id: 'details', label: '模组详情' },
  { id: 'inactive', label: '停用列表' },
  { id: 'sidebar', label: '工具侧栏' },
]

function positionOf(packageId) {
  return modStore.activeIds.indexOf(packageId) + 1
}

const filterChips = [
  { value: 'all', label: '全部', active: 'bg-bg-active text-text-main' },
  { value: 'error', label: '有错误', icon: 'x-circle', active: 'bg-accent-danger/15 text-accent-danger' },
  { value: 'warning', label: '有警告', icon: 'alert', active: 'bg-accent-warn/15 text-accent-warn' },
]

const sourceChips = [
  { value: 'all', label: '全部' },
  { value: 'workshop', label: '工坊' },
  { value: 'local', label: '本地' },
  { value: 'core', label: '核心' },
]

const ctx = reactive({ visible: false, x: 0, y: 0, packageId: '' })

const ctxItems = computed(() => {
  const pid = ctx.packageId
  return [
    {
      label: '复制 packageId',
      run: async () => {
        try {
          await navigator.clipboard.writeText(pid)
          toast.success(`已复制 ${pid}`)
        } catch {
          toast.error('剪贴板不可用')
        }
      },
    },
    { label: '置顶', run: () => moveMod(pid, -modStore.activeIds.indexOf(pid)) },
    { label: '上移', run: () => moveMod(pid, -1) },
    { label: '下移', run: () => moveMod(pid, 1) },
    {
      label: modStore.tempIds.includes(pid) ? '取消临时标记' : '设为临时（下次启动移除）',
      run: () => modStore.toggleTemp(pid),
    },
    { label: '查看规则', run: () => { ui.rulesOpen = true } },
  ]
})

function openCtx(mod, event) {
  select(mod.packageId)
  const menuWidth = 176
  const menuHeight = 220
  ctx.x = Math.min(event.clientX, window.innerWidth - menuWidth - 8)
  ctx.y = Math.min(event.clientY, window.innerHeight - menuHeight - 8)
  ctx.packageId = mod.packageId
  ctx.visible = true
}

function closeCtx() {
  ctx.visible = false
}

function moveMod(pid, offset) {
  const ids = [...modStore.activeIds]
  const from = ids.indexOf(pid)
  const to = Math.min(Math.max(from + offset, 0), ids.length - 1)
  if (from < 0 || from === to) return
  ids.splice(to, 0, ids.splice(from, 1)[0])
  modStore.setMods(modStore.orderedMods(ids), ids)
}

onMounted(() => {
  modStore.loadWorkspace()
  modStore.loadIssues()
  modStore.loadSnapshots()
  void modStore.loadThumbnails()
  void loadMultiplayerBadges()
  void loadLanguagePacks()
  if (ui.selectedModId) {
    selectedId.value = ui.selectedModId
    void loadPreview(ui.selectedModId)
  }
  window.addEventListener('click', closeCtx)
  window.addEventListener('blur', closeCtx)
})

onBeforeUnmount(() => {
  window.removeEventListener('click', closeCtx)
  window.removeEventListener('blur', closeCtx)
})

const filtered = computed(() => {
  const normalized = query.value.trim().toLowerCase()
  let list = modStore.activeMods
  if (sourceFilter.value !== 'all') list = list.filter((mod) => mod.source === sourceFilter.value)
  if (filter.value === 'error') list = list.filter((mod) => mod.errorCount)
  else if (filter.value === 'warning') list = list.filter((mod) => mod.warningCount)
  if (!normalized) return list
  return list.filter(
    (mod) => mod.packageId.toLowerCase().includes(normalized) || mod.name.toLowerCase().includes(normalized)
  )
})
const inactiveQuery = ref('')
const inactiveFiltered = computed(() => {
  let list = inactiveSourceFilter.value === 'all'
    ? modStore.inactiveMods
    : modStore.inactiveMods.filter((mod) => mod.source === inactiveSourceFilter.value)
  const normalized = inactiveQuery.value.trim().toLowerCase()
  if (!normalized) return list
  return list.filter(
    (mod) => mod.packageId.toLowerCase().includes(normalized) || mod.name.toLowerCase().includes(normalized)
  )
})
const filtersOpen = ref(true)
const hasActiveFilter = computed(() => sourceFilter.value !== 'all' || filter.value !== 'all')
const activeCount = computed(() => modStore.activeIds.length)
const isEmpty = computed(() => !modStore.activeMods.length && !modStore.inactiveMods.length)
const dropPosition = computed(() => {
  if (!dropHint.pid || dropHint.list !== 'active') return null
  const index = modStore.activeIds.indexOf(dropHint.pid)
  if (index < 0) return null
  return dropHint.where === 'after' ? index + 2 : index + 1
})
const tempMods = computed(() =>
  modStore.activeMods.filter((mod) => modStore.tempIds.includes(mod.packageId))
)
const groupName = ref('')
async function saveGroup() {
  const name = groupName.value.trim()
  if (!name) {
    toast.info('请先输入分组名称')
    return
  }
  const res = await modStore.createGroup(name)
  if (res?.ok) groupName.value = ''
}

const issuesByMod = computed(() => {
  const map = {}
  for (const issue of modStore.issues) {
    for (const pid of issue.mods || []) {
      if (!map[pid]) map[pid] = []
      map[pid].push(issue)
    }
  }
  return map
})

function issuesFor(packageId) {
  return issuesByMod.value[packageId] || []
}

function severityOf(mod) {
  const issues = issuesFor(mod.packageId)
  if (issues.some((issue) => issue.severity === 'error')) return 'error'
  if (issues.some((issue) => issue.severity === 'warning')) return 'warning'
  if (mod.errorCount) return 'error'
  if (mod.warningCount) return 'warning'
  return ''
}

function issueTooltip(mod) {
  const issues = issuesFor(mod.packageId)
  const lines = issues.map((issue) => {
    const label = issue.severity === 'error' ? '错误' : issue.severity === 'warning' ? '警告' : '提示'
    return `${label}：${issue.message}`
  })
  if (!lines.length) {
    if (mod.errorCount) lines.push(`错误 ${mod.errorCount} 项（打开「诊断」页查看具体原因）`)
    if (mod.warningCount) lines.push(`警告 ${mod.warningCount} 项（打开「诊断」页查看具体原因）`)
  }
  const actions = issues.flatMap((issue) => issue.suggested_actions || [])
  if (actions.length) lines.push(`建议：${actions.slice(0, 3).join('；')}`)
  if (lines.length) lines.push('点击该行可在左侧查看完整详情')
  return lines.join('\n')
}

function select(packageId) {
  selectedId.value = packageId
  ui.selectedModId = packageId
  void loadPreview(packageId)
}

// ---- 详情面板 ----
const selectedMod = computed(() => {
  const pool = [...modStore.activeMods, ...modStore.inactiveMods]
  return pool.find((mod) => mod.packageId === selectedId.value) || null
})
const selectedPreview = ref('')
const selectedUserData = ref({})
const userDataNote = computed(() => selectedUserData.value.note || '')
async function loadPreview(packageId) {
  selectedPreview.value = modStore.thumbnails[packageId] || ''
  if (!selectedPreview.value) {
    const res = await modStore.getModPreview(packageId)
    detailAlternatives.value = res?.alternatives || []
    if (res?.url) selectedPreview.value = res.url
    else if (res?.data_url) selectedPreview.value = res.data_url
  }
  selectedUserData.value = (await modStore.getUserData(packageId)) || {}
}

function startDrag(packageId, from, event) {
  dragPid.value = packageId
  dragFrom.value = from
  dropHint.pid = null
  dropHint.list = null
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move'
    // WebView2 需要真实数据项才会稳定产生拖动影像。
    event.dataTransfer.setData('text/plain', packageId)
    const row = event.currentTarget
    if (row?.getBoundingClientRect) {
      event.dataTransfer.setDragImage(row, 24, row.offsetHeight / 2)
    }
  }
}

function endDrag() {
  dragPid.value = null
  dragFrom.value = null
  dropHint.pid = null
  dropHint.list = null
}

function autoScrollRow(row, clientY) {
  const container = row?.parentElement
  if (!container || container.scrollHeight <= container.clientHeight) return
  const rect = container.getBoundingClientRect()
  const edge = 36
  if (clientY < rect.top + edge) container.scrollTop -= 16
  else if (clientY > rect.bottom - edge) container.scrollTop += 16
}

function onRowDragOver(packageId, list, event) {
  if (!dragPid.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
  autoScrollRow(event.currentTarget, event.clientY)
  if (dragPid.value === packageId) {
    dropHint.pid = null
    dropHint.list = null
    return
  }
  const rect = event.currentTarget.getBoundingClientRect()
  dropHint.pid = packageId
  dropHint.list = list
  dropHint.where = event.clientY < rect.top + rect.height / 2 ? 'before' : 'after'
}

function onSectionDragOver(event) {
  if (!dragPid.value) return
  event.preventDefault()
  if (event.dataTransfer) event.dataTransfer.dropEffect = 'move'
}

function beforeIdFor(list, targetPid, where) {
  const ids = list === 'active'
    ? modStore.activeIds
    : modStore.inactiveMods.map((mod) => mod.packageId)
  const index = ids.indexOf(targetPid)
  if (index < 0) return null
  return where === 'after' ? (ids[index + 1] ?? null) : targetPid
}

function applyDrop(list, targetPid, where) {
  const pid = dragPid.value
  const from = dragFrom.value
  if (!pid) return
  if (list === 'active') {
    const beforeId = targetPid ? beforeIdFor('active', targetPid, where) : null
    if (from === 'active') modStore.moveActiveBefore(pid, beforeId)
    else modStore.enableModAt(pid, beforeId)
    return
  }
  if (from === 'active') modStore.disableMod(pid, targetPid ? beforeIdFor('inactive', targetPid, where) : null)
  else modStore.reorderInactive(pid, targetPid ? beforeIdFor('inactive', targetPid, where) : null)
}

function onRowDrop(packageId, list, event) {
  if (!dragPid.value) return
  event.preventDefault()
  event.stopPropagation()
  const where = dropHint.where
  applyDrop(list, packageId, where)
  endDrag()
}

function onSectionDrop(list, event) {
  if (!dragPid.value) return
  event.preventDefault()
  applyDrop(list, null, 'after')
  endDrag()
}

async function onAutoSort() {
  await modStore.autoSort()
  await modStore.loadIssues()
}

async function onSave() {
  await modStore.applySort()
}

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>
