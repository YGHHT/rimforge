<template>
  <div class="flex h-full w-full flex-col rounded-md border border-border-base bg-bg-surface">
    <div class="flex gap-1 border-b border-border-base p-1">
      <TabButton
        v-for="tab in tabs"
        :key="tab.id"
        :active="active === tab.id"
        :title="tab.label"
        :aria-label="tab.label"
        @click="active === 'overview' ? (active = tab.id, void loadOverview()) : (active = tab.id)"
      >
        <RsIcon v-if="tab.icon === 'steam'" name="steam" :size="15" />
        <AppIcon v-else :name="tab.icon" :size="14" />
      </TabButton>
      <!-- 残留扫描浮层(残留清理独立页折叠的家,docs/pages-spec.md §8) -->
      <button
        type="button"
        class="ml-auto flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
        :title="t('孤儿目录 / 重复包名 / 共存版本扫描与清理')"
        @click="residueOpen = true"
      ><AppIcon name="scan" :size="12" />{{ t('残留扫描') }}</button>
    </div>

    <div class="flex min-h-0 flex-1">
      <div class="flex min-w-0 flex-1 flex-col">
        <!-- 实例资源总览(SJMCL 实例管理语义):存档/备份/导出/日志/模组/数据库 一次性盘点 -->
        <template v-if="active === 'overview'">
          <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
            <span class="text-xs font-bold text-text-dim">{{ t('实例资源总览') }}</span>
            <span v-if="overview?.game_version" class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ t('游戏') }} {{ overview.game_version }}</span>
            <button type="button" class="ml-auto flex items-center gap-1 rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="loadOverview"><AppIcon name="refresh" :size="11" />{{ t('刷新') }}</button>
          </div>
          <div class="grid grid-cols-2 content-start gap-2 overflow-y-auto p-3 text-xs md:grid-cols-3">
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="sort" :size="12" />{{ t('模组') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.mods?.active ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('启用') }}</span> / {{ overview?.mods?.inactive ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('停用') }}</span></p>
              <p class="mt-0.5 text-[0.6rem] text-text-subtle">{{ t('残留目录') }} {{ overview?.mods?.broken ?? 0 }} {{ t('个 · 顺序页查看') }}</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="save" :size="12" />{{ t('存档') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.saves?.count ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('个 ·') }} {{ formatSize(overview?.saves?.bytes || 0) }}</span></p>
              <p v-if="overview?.saves?.latest" class="mt-0.5 truncate text-[0.6rem] text-text-subtle" :title="overview.saves.latest.name">{{ t('最新：') }}{{ overview.saves.latest.name }}</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="history" :size="12" />{{ t('备份') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.backups?.count ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('个文件 ·') }} {{ formatSize(overview?.backups?.bytes || 0) }}</span></p>
              <p class="mt-0.5 text-[0.6rem] text-text-subtle">{{ t('顺序页保存自动快照，可回滚') }}</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="download" :size="12" />{{ t('导出') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.exports?.count ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('个文件 ·') }} {{ formatSize(overview?.exports?.bytes || 0) }}</span></p>
              <p class="mt-0.5 text-[0.6rem] text-text-subtle">{{ t('工坊库合并 / 清单导出产物') }}</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="clock" :size="12" />{{ t('日志') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.logs?.count ?? '—' }} <span class="text-[0.65rem] font-normal text-text-subtle">{{ t('个文件 ·') }} {{ formatSize(overview?.logs?.bytes || 0) }}</span></p>
              <p class="mt-0.5 text-[0.6rem] text-text-subtle">{{ t('诊断页可实时查看') }}</p>
            </div>
            <div class="rounded-md border border-border-base bg-bg-muted p-3">
              <div class="flex items-center gap-1.5 text-[0.65rem] font-bold text-text-subtle"><AppIcon name="database" :size="12" />{{ t('数据库') }}</div>
              <p class="mt-1 text-lg font-bold leading-6 text-text-main">{{ overview?.databases?.installed ?? '—' }}<span class="text-[0.65rem] font-normal text-text-subtle"> / {{ overview?.databases?.total ?? '—' }} {{ t('已安装') }}</span></p>
              <p class="mt-0.5 text-[0.6rem] text-text-subtle">{{ t('社区规则') }} {{ overview?.databases?.rules_entries ?? 0 }} {{ t('条 · 补全页管理') }}</p>
            </div>
          </div>
        </template>
        <!-- 库存矩阵 -->
        <template v-if="active === 'matrix'">
          <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
            <span class="text-xs font-bold text-text-dim">{{ t('库存矩阵') }}</span>
            <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ filtered.length }} / {{ allMods.length }} {{ t('项') }}</span>
            <div class="flex items-center gap-0.5">
              <button
                v-for="chip in filterChips"
                :key="chip.value"
                type="button"
                class="flex h-5 w-5 shrink-0 items-center justify-center rounded"
                :class="filter === chip.value ? chip.active : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
                :title="chip.label"
                :aria-label="chip.label"
                @click="filter = chip.value"
              ><RsIcon v-if="chip.rs" :name="chip.rs" :size="13" /><AppIcon v-else :name="chip.icon" :size="12" /></button>
            </div>
            <input
              v-model="query"
              type="text"
              :placeholder="t('搜索名称 / packageId')"
              class="ml-auto w-48 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
            />
            <select
              v-model="categoryFilter"
              class="rounded-md border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem] text-text-main outline-none"
              :title="t('按内容自动分类筛选（来自 DLL/Patches/Textures 等实际内容）')"
            >
              <option value="all">{{ t('全部分类') }}</option>
              <option v-for="(label, key) in modStore.categoryLabels" :key="key" :value="key">{{ label }}</option>
            </select>
          </div>
          <div
            v-if="selectedCount > 1"
            class="flex flex-wrap items-center gap-1.5 border-b border-border-base bg-accent-primary/5 px-3 py-1 text-[0.65rem] text-text-dim"
          >
            <span class="font-bold text-text-main">{{ t('已选') }} {{ selectedCount }} {{ t('项') }}</span>
            <span class="text-text-subtle">{{ t('Shift 连选 · Ctrl 点选 · Ctrl+A 全选 · Ctrl+I 反选 · Esc 取消') }}</span>
            <button
              v-if="selectedActiveIds.length"
              type="button"
              class="rounded bg-accent-warn/15 px-2 py-0.5 font-bold text-accent-warn hover:bg-accent-warn/25"
              @click="disableSelected"
            >{{ t('停用所选（') }}{{ selectedActiveIds.length }}）</button>
            <button
              v-if="selectedInactiveIds.length"
              type="button"
              class="rounded bg-accent-success/15 px-2 py-0.5 font-bold text-accent-success hover:bg-accent-success/25"
              @click="enableSelected"
            >{{ t('启用所选（') }}{{ selectedInactiveIds.length }}）</button>
            <button
              type="button"
              class="rounded bg-bg-muted px-2 py-0.5 font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              @click="copySelectedIds"
            >{{ t('复制 ID') }}</button>
            <button
              type="button"
              class="ml-auto rounded px-2 py-0.5 font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
              @click="clearMultiSelection"
            >{{ t('取消选择') }}</button>
          </div>
          <div class="flex-1 overflow-y-auto p-2">
            <p v-if="!filtered.length" class="p-4 text-center text-xs text-text-subtle">{{ t('没有匹配的模组') }}</p>
            <div class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-2">
              <button
                v-for="mod in filtered"
                :key="mod.packageId"
                :data-pid="mod.packageId"
                type="button"
                class="rounded-md border bg-bg-muted p-2.5 text-left hover:border-accent-primary/40"
                :class="[
                  isMultiSelected(mod.packageId)
                    ? (selectedModId === mod.packageId ? 'border-accent-primary/70 ring-1 ring-inset ring-accent-primary/40' : 'border-accent-primary/40')
                    : 'border-border-base',
                ]"
                :title="t('点击查看详情；↑↓ 切换；Shift 连选 / Ctrl 点选 / Ctrl+A / Ctrl+I；双击到排序页定位')"
                @click="onCardSelect(mod, $event)"
                @dblclick="ui.locateMod(mod.packageId)"
              >
                <div class="flex items-center gap-1.5">
                  <p class="min-w-0 flex-1 truncate text-xs font-bold" :class="mod.errorCount ? 'text-accent-danger' : 'text-text-main'" :title="mod.name">{{ modStore.displayOf(mod) }}</p>
                  <span class="rounded px-1 text-[0.6rem]" :class="sourceClass(mod.source)">{{ sourceLabel(mod.source) }}</span>
                  <span v-if="modStore.categories[mod.packageId]" class="rounded bg-bg-active px-1 text-[0.55rem] text-text-subtle">{{ modStore.categories[mod.packageId].label }}</span>
                </div>
                <p class="mt-0.5 truncate font-mono text-[0.6rem] text-text-subtle">{{ mod.packageId }}</p>
                <div class="mt-2 flex items-center gap-1 text-[0.6rem] text-text-subtle">
                  <span>v{{ mod.version || '—' }}</span>
                  <span>{{ t('· 依赖') }} {{ mod.dependencies?.length || 0 }}</span>
                  <span v-if="!isActive(mod.packageId)" class="rounded bg-bg-active px-1">{{ t('未启用') }}</span>
                  <span v-if="mod.errorCount" class="flex items-center gap-0.5 rounded bg-accent-danger/15 px-1 text-accent-danger" :title="t('该模组有错误（打开诊断页查看详情）')"><AppIcon name="x-circle" :size="10" />{{ mod.errorCount }}</span>
                  <span v-if="mod.warningCount" class="flex items-center gap-0.5 rounded bg-accent-warn/15 px-1 text-accent-warn" :title="t('该模组有警告（打开诊断页查看详情）')"><AppIcon name="alert" :size="10" />{{ mod.warningCount }}</span>
                </div>
              </button>
            </div>
          </div>
        </template>

        <!-- 工坊浏览：本地已安装的工坊模组 -->
        <template v-else-if="active === 'workshop'">
          <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
            <span class="text-xs font-bold text-text-dim">{{ t('工坊浏览') }}</span>
            <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ workshopFiltered.length }} / {{ modStore.workshopItems.length }} {{ t('项') }}</span>
            <span v-if="workshopAcf" class="rounded bg-accent-cool/15 px-1 text-[0.6rem] text-accent-cool">{{ t('含工坊更新时间') }}</span>
            <input
              v-model="workshopQuery"
              type="text"
              :placeholder="t('搜索工坊模组')"
              class="ml-auto w-48 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
            />
          </div>
          <div class="border-b border-border-base px-3 py-2">
            <div class="flex items-center gap-2 text-[0.65rem]">
              <span class="font-bold text-text-dim">SteamCMD</span>
              <span :class="steamcmdInfo?.installed ? 'text-accent-success' : 'text-accent-warn'">
                {{ steamcmdInfo?.installed ? t('已安装：{n0}', { n0: steamcmdInfo.path }) : t('未安装') }}
              </span>
              <button
                type="button"
                class="ml-auto flex items-center gap-1 rounded bg-accent-primary/90 px-2 py-0.5 font-bold text-on-accent-primary hover:bg-accent-primary"
                @click="downloadSteamcmd"
              ><AppIcon name="download" :size="11" />{{ steamcmdInfo?.installed ? t('重新下载') : t('下载 SteamCMD') }}</button>
            </div>
            <div class="mt-1.5 flex gap-1.5">
              <input
                v-model="steamIdsInput"
                :placeholder="t('工坊 ID，逗号分隔，如 818773962,2890901044')"
                class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              />
              <button
                type="button"
                class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="downloadSteamItems"
              ><AppIcon name="download" :size="11" />{{ t('下载') }}</button>
              <button
                type="button"
                class="flex items-center gap-1 rounded bg-accent-cool/90 px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-cool"
                @click="importSteamItems"
              ><AppIcon name="upload" :size="11" />{{ t('导入游戏') }}</button>
            </div>
            <p class="mt-1 text-[0.6rem] leading-4 text-text-subtle"> {{ t('匿名登录下载工坊内容，多数可用，需登录的内容不行。导入会把内容搬进游戏 Workshop 目录并重新扫描。') }} </p>
            <!-- 模组 zip 导入(传输页折叠的家,docs/pages-spec.md §16) -->
            <div class="mt-1.5 flex gap-1.5">
              <input
                v-model="zipPath"
                type="text"
                :placeholder="t('模组 zip 完整路径')"
                class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              />
              <button
                type="button"
                class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                :title="t('解压到本地 Mods 目录并重新扫描')"
                @click="onImportModZip"
              ><AppIcon name="upload" :size="11" />{{ t('导入 zip') }}</button>
            </div>
          </div>
          <div class="flex-1 overflow-y-auto p-2">
            <p v-if="!workshopFiltered.length" class="p-4 text-center text-xs text-text-subtle">
              {{ modStore.workshopItems.length ? t('没有匹配的工坊模组') : t('未检测到已安装的工坊模组。') }}
            </p>
            <div class="grid grid-cols-[repeat(auto-fill,minmax(240px,1fr))] gap-2">
              <div
                v-for="mod in workshopFiltered"
                :key="mod.packageId"
                class="cursor-pointer rounded-md border bg-bg-muted p-2.5 text-left hover:border-accent-primary/40"
                :class="selectedModId === mod.packageId ? 'border-accent-primary/60' : 'border-border-base'"
                @click="selectedModId = mod.packageId"
                @dblclick="ui.locateMod(mod.packageId)"
              >
                <div class="flex items-center gap-1.5">
                  <p class="min-w-0 flex-1 truncate text-xs font-bold text-text-main">{{ mod.name }}</p>
                  <span class="rounded bg-accent-cool/15 px-1 text-[0.6rem] text-accent-cool">{{ t('工坊') }}</span>
                </div>
                <p class="mt-0.5 truncate font-mono text-[0.6rem] text-text-subtle">{{ mod.packageId }}</p>
                <div class="mt-2 flex items-center gap-1 text-[0.6rem] text-text-subtle">
                  <span>ID {{ mod.workshopId || '—' }}</span>
                  <span>· {{ formatSize(mod.size) }}</span>
                  <span v-if="mod.updatedAt">· {{ formatDate(mod.updatedAt) }}</span>
                  <span v-if="!isActive(mod.packageId)" class="rounded bg-bg-active px-1">{{ t('未启用') }}</span>
                </div>
              </div>
            </div>
          </div>
        </template>

        <!-- 本地合集：用户自行打包，与保存排序无关 -->
        <template v-else-if="active === 'collection'">
          <div class="flex flex-wrap items-center gap-2 border-b border-border-base px-3 py-2">
            <span class="text-xs font-bold text-text-dim">{{ t('本地合集') }}</span>
            <span class="rounded-md bg-bg-muted px-1.5 py-0.5 text-[0.65rem] text-text-subtle">{{ modStore.collections.length }} {{ t('个') }}</span>
            <input
              v-model="collectionName"
              type="text"
              :placeholder="t('合集名称')"
              class="w-36 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
            />
            <input
              v-model="collectionDesc"
              type="text"
              :placeholder="t('说明（可选）')"
              class="w-48 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
            />
            <button
              type="button"
              class="flex items-center gap-1 rounded-md bg-accent-primary/90 px-2 py-1 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
              :title="t('把当前启用列表打包成本地合集')"
              @click="saveCollection"
            ><AppIcon name="box" :size="12" />{{ t('打包当前启用列表') }}</button>
            <button
              type="button"
              class="flex items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              :title="t('打开 data/exports 目录')"
              @click="modStore.openExportsDir()"
            ><AppIcon name="folder-open" :size="12" />{{ t('导出目录') }}</button>
          </div>
          <div class="flex-1 overflow-y-auto p-2">
            <p class="mb-2 rounded-md border border-dashed border-border-base px-2 py-1.5 text-[0.65rem] leading-4 text-text-subtle"> {{ t('合集只保存模组清单（packageId、名称、工坊 ID），不会改动 ModsConfig；应用后仍需点「保存」才写入游戏。导出的') }} <span class="font-mono">.rfcollection.json</span> {{ t('可直接分享或导入。') }} </p>
            <p v-if="!modStore.collections.length" class="p-4 text-center text-xs text-text-subtle"> {{ t('还没有本地合集。输入名称后点「打包当前启用列表」。') }} </p>
            <div
              v-for="collection in modStore.collections"
              :key="collection.id"
              class="mb-2 cursor-pointer rounded-md border bg-bg-muted px-2.5 py-2"
              :class="selectedCollectionId === collection.id ? 'border-accent-primary/60' : 'border-border-base'"
              @click="selectedCollectionId = collection.id"
            >
              <div class="flex items-center gap-2">
                <span class="min-w-0 flex-1 truncate text-xs font-bold text-text-main">{{ collection.name }}</span>
                <span class="text-[0.6rem] text-text-subtle">{{ collection.count }} {{ t('项 ·') }} {{ formatTime(collection.created_at) }}</span>
              </div>
              <p v-if="collection.description" class="mt-0.5 truncate text-[0.6rem] text-text-subtle">{{ collection.description }}</p>
              <div class="mt-1.5 flex gap-1">
                <button
                  type="button"
                  class="flex items-center rounded px-1.5 py-0.5 text-[0.6rem] font-bold text-text-subtle hover:bg-bg-hover hover:text-accent-danger"
                  :title="t('删除合集')"
                  @click.stop="modStore.deleteCollection(collection.id)"
                ><AppIcon name="trash" :size="11" /></button>
              </div>
            </div>

            <div class="mt-3 rounded-md border border-border-base bg-bg-muted p-2">
              <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('导入合集') }}</p>
              <input
                type="file"
                accept=".json,application/json"
                class="mb-1 text-[0.65rem] text-text-subtle file:mr-2 file:rounded file:border-0 file:bg-bg-inset file:px-2 file:py-1 file:text-[0.65rem] file:text-text-dim"
                @change="onImportFile"
              />
              <textarea
                v-model="importText"
                rows="3"
                :placeholder="t('或直接粘贴 .rfcollection.json 内容')"
                class="w-full rounded-md border border-border-base bg-bg-inset px-2 py-1 font-mono text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"
              ></textarea>
              <button
                type="button"
                class="mt-1 flex items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="importFromText"
              ><AppIcon name="download" :size="12" />{{ t('导入') }}</button>
            </div>
          </div>
        </template>
      </div>

      <!-- 右侧详情 -->
      <aside class="flex w-80 shrink-0 flex-col border-l border-border-base">
        <div class="border-b border-border-base px-3 py-2 text-xs font-bold text-text-dim">
          {{ active === 'collection' ? t('合集详情') : t('模组详情') }}
        </div>
        <div class="flex-1 overflow-y-auto p-3 text-xs text-text-dim">
          <!-- 合集详情 -->
          <template v-if="active === 'collection'">
            <p v-if="!selectedCollection" class="text-text-subtle">{{ t('在左侧选择一个合集查看内容。') }}</p>
            <div v-else>
              <h3 class="mb-1 text-sm font-bold text-text-main">{{ selectedCollection.name }}</h3>
              <p class="mb-2 text-[0.65rem] text-text-subtle">
                {{ selectedCollection.count }} {{ t('项 · 创建于') }} {{ formatTime(selectedCollection.created_at) }}
              </p>
              <p v-if="selectedCollection.description" class="mb-2 leading-4">{{ selectedCollection.description }}</p>
              <div class="mb-2 flex gap-1">
                <button
                  type="button"
                  class="flex items-center gap-1 rounded bg-accent-primary/90 px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary"
                  @click="confirmApplyCollection(selectedCollection)"
                ><AppIcon name="check" :size="11" />{{ t('应用合集') }}</button>
                <button
                  type="button"
                  class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                  @click="modStore.exportCollection(selectedCollection.id)"
                ><AppIcon name="download" :size="11" />{{ t('导出 JSON') }}</button>
              </div>
              <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('模组清单（') }}{{ selectedCollection.mods?.length || 0 }}）</p>
              <div
                v-for="item in selectedCollection.mods"
                :key="item.package_id"
                class="mb-1 rounded-md border border-border-base bg-bg-muted px-2 py-1"
              >
                <p class="truncate font-semibold text-text-dim">{{ item.name || item.package_id }}</p>
                <p class="truncate font-mono text-[0.6rem] text-text-subtle">{{ item.package_id }}</p>
              </div>
            </div>
          </template>

          <!-- 模组详情 -->
          <template v-else>
            <p v-if="!selectedMod" class="text-text-subtle">{{ t('在左侧选择一个模组查看详情。') }}</p>
            <div v-else>
              <div class="mb-2 overflow-hidden rounded-md border border-border-base bg-bg-deep">
                <button
                  v-if="previewUrl"
                  type="button"
                  class="group relative block w-full cursor-zoom-in"
                  :title="t('点击查看原图')"
                  @click="previewZoomOpen = true"
                >
                  <img
                    :src="previewUrl"
                    class="block aspect-video w-full object-contain"
                    :alt="t('模组预览图')"
                    @load="previewLoading = false"
                  />
                  <span class="pointer-events-none absolute bottom-1 right-1 rounded bg-black/55 px-1 py-0.5 text-[0.55rem] text-white opacity-0 transition-opacity group-hover:opacity-100">{{ t('点击放大') }}</span>
                </button>
                <div v-else class="flex aspect-video items-center justify-center px-3 text-center text-[0.6rem] leading-4 text-text-subtle">
                  {{ previewLoading ? t('加载预览…') : (previewNote || t('无预览图')) }}
                </div>
              </div>
              <h3 class="mb-1 text-sm font-bold" :class="selectedMod.errorCount ? 'text-accent-danger' : 'text-text-main'">{{ selectedMod.name }}</h3>
              <p class="mb-3 break-all font-mono text-[0.65rem] text-text-subtle select-text" :title="t('点击可选中复制')">{{ selectedMod.packageId }}</p>
              <dl class="space-y-1.5">
                <div class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('作者') }}</dt><dd class="min-w-0 break-all">{{ selectedMod.author || '—' }}</dd></div>
                <div class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('版本') }}</dt><dd>{{ selectedMod.version || '—' }}</dd></div>
                <div class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('来源') }}</dt><dd>{{ sourceLabel(selectedMod.source) }}</dd></div>
                <div class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('状态') }}</dt>
                  <dd :class="isActive(selectedMod.packageId) ? 'text-accent-success' : 'text-accent-warn'">
                    {{ isActive(selectedMod.packageId) ? t('启用中 · #{n0}', { n0: positionOf(selectedMod.packageId) }) : t('未启用') }}
                  </dd>
                </div>
                <div v-if="selectedMod.workshopId" class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('工坊 ID') }}</dt><dd class="font-mono text-[0.65rem]">{{ selectedMod.workshopId }}</dd></div>
                <div v-if="selectedMod.size" class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('大小') }}</dt><dd>{{ formatSize(selectedMod.size) }}</dd></div>
                <div v-if="selectedMod.updatedAt" class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('更新') }}</dt><dd>{{ formatDate(selectedMod.updatedAt) }}</dd></div>
                <div class="flex"><dt class="w-14 shrink-0 text-text-subtle">{{ t('路径') }}</dt><dd class="min-w-0 break-all font-mono text-[0.6rem]" :title="selectedMod.path">{{ selectedMod.path || '—' }}</dd></div>
              </dl>

              <!-- use-this-instead 替代卡(有建议才显示,条件显示) -->
              <div v-if="alternatives.length" class="mt-3 rounded-md border border-accent-cool/40 bg-accent-cool/5 p-2">
                <p class="mb-1 text-[0.65rem] font-bold text-accent-cool">{{ t('替代建议(Use This Instead)') }}</p>
                <div v-for="(alt, index) in alternatives" :key="index" class="mb-1 flex items-center gap-2 text-[0.65rem] last:mb-0">
                  <span class="min-w-0 flex-1 truncate">{{ alt.name }}</span>
                  <span v-if="altInstalled(alt)" class="shrink-0 rounded bg-accent-success/15 px-1 text-[0.6rem] text-accent-success">{{ t('已装') }}</span>
                  <button
                    v-if="altInstalled(alt)"
                    type="button"
                    class="flex shrink-0 items-center gap-1 rounded bg-bg-muted px-1.5 py-0.5 text-[0.6rem] hover:bg-bg-hover"
                    :title="t('在排序页定位该模组')"
                    @click="ui.locateMod(alt.name)"
                  ><AppIcon name="pin" :size="10" />{{ t('定位') }}</button>
                  <button
                    v-else-if="alt.workshop_id || alt.url"
                    type="button"
                    class="flex shrink-0 items-center gap-1 rounded bg-bg-inset px-1.5 py-0.5 text-[0.6rem] text-accent-cool hover:bg-bg-hover"
                    @click="openAlt(alt)"
                  ><AppIcon name="external-link" :size="10" />{{ t('去工坊安装') }}</button>
                </div>
              </div>

              <div class="mt-3">
                <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('依赖（') }}{{ selectedMod.dependencies?.length || 0 }}）</p>
                <p v-if="!selectedMod.dependencies?.length" class="text-text-subtle">{{ t('无') }}</p>
                <p v-for="dep in selectedMod.dependencies" :key="dep" class="break-all">
                  <button type="button" class="font-mono text-[0.65rem] hover:text-accent-primary" :title="dep" @click="selectedModId = dep">
                    {{ modStore.modNameMap[dep] || dep }}
                  </button>
                  <span v-if="depStatus(dep) === 'inactive'" class="text-accent-warn">{{ t('（未启用）') }}</span>
                  <span v-else-if="depStatus(dep) === 'missing'" class="text-accent-danger">{{ t('（缺失）') }}</span>
                </p>
              </div>

              <div v-if="selectedIssues.length" class="mt-3">
                <p class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('问题（') }}{{ selectedIssues.length }}）</p>
                <div v-for="issue in selectedIssues" :key="issue.id" class="mb-1.5 rounded-md border border-border-base bg-bg-muted p-1.5">
                  <span class="mr-1 rounded px-1 text-[0.6rem]" :class="severityClass(issue)">{{ severityLabel(issue) }}</span>
                  <span class="text-[0.65rem] leading-4">{{ issue.message }}</span>
                  <p v-for="(action, i) in issue.suggested_actions" :key="i" class="mt-0.5 text-[0.65rem] text-text-subtle">{{ t('建议：') }}{{ action }}</p>
                </div>
              </div>

              <!-- 用户数据：别名/标签/颜色/备注 -->
              <div class="mt-3 rounded-md border border-border-base bg-bg-muted p-2">
                <p class="mb-1.5 text-[0.65rem] font-bold text-text-subtle">{{ t('用户数据（别名 / 标签 / 颜色 / 备注）') }}</p>
                <div class="grid grid-cols-2 gap-1">
                  <input v-model="udForm.alias" :placeholder="t('别名')" class="rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
                  <input v-model="udForm.color" :placeholder="t('颜色（如 #4ade80）')" class="rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
                  <input v-model="tagsText" :placeholder="t('标签（逗号分隔）')" class="col-span-2 rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60" />
                  <textarea v-model="udForm.note" rows="2" :placeholder="t('备注')" class="col-span-2 rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem] text-text-main outline-none focus:border-accent-primary/60"></textarea>
                </div>
                <label class="mt-1 flex items-center gap-1.5 text-[0.6rem] text-text-subtle" :title="t('别名同时写入译名库覆盖层，其他环境/重装后也能显示')">
                  <input v-model="backfillName" type="checkbox" /> {{ t('别名同步写入译名库') }} </label>
                <button
                  type="button"
                  class="mt-1 flex w-full items-center justify-center gap-1 rounded bg-accent-primary/90 px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary"
                  @click="saveUserData"
                ><AppIcon name="save" :size="11" />{{ t('保存用户数据') }}</button>
              </div>

              <div class="mt-3 flex flex-wrap gap-1">
                <button
                  type="button"
                  class="flex items-center gap-1 rounded bg-accent-primary/90 px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary"
                  @click="ui.locateMod(selectedMod.packageId)"
                ><AppIcon name="pin" :size="11" />{{ t('在排序页定位') }}</button>
                <button
                  v-if="workshopUrl(selectedMod)"
                  type="button"
                  class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-accent-cool hover:bg-bg-hover"
                  @click="modStore.openExternal(workshopUrl(selectedMod))"
                ><AppIcon name="external-link" :size="11" />{{ t('打开工坊页面') }}</button>
                <button
                  type="button"
                  class="flex items-center gap-1 rounded bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                  :title="t('打包模组目录为 zip 写入 data/exports/(备件用途)')"
                  @click="onExportModZip(selectedMod.packageId)"
                ><AppIcon name="download" :size="11" />{{ t('导出 zip') }}</button>
              </div>
            </div>
          </template>
        </div>
      </aside>
    </div>

    <!-- 残留扫描浮层 -->
    <ResidueOverlay v-if="residueOpen" @close="residueOpen = false" />
    <ImageZoomViewer
      :open="previewZoomOpen && !!previewUrl"
      :src="previewUrl"
      :title="selectedMod?.name || t('模组预览图')"
      @close="previewZoomOpen = false"
    />
  </div>
</template>

<script setup>
import { inject, computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useModStore } from '../stores/mods'
import { useUiStore } from '../stores/ui'
import { toast } from '../lib/toast'
import { nextSelection, selectAll, invertSelection, stepSelection } from '../lib/selection'
import TabButton from '../components/TabButton.vue'
import ResidueOverlay from '../components/ResidueOverlay.vue'
import { call } from '../lib/bridge'
import AppIcon from '../components/AppIcon.vue'
import RsIcon from '../components/RsIcon.vue'
import ImageZoomViewer from '../components/ImageZoomViewer.vue'
import { useConfirmStore } from '../stores/confirm'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const modStore = useModStore()
const ui = useUiStore()
const confirm = useConfirmStore()

const residueOpen = ref(false)
// 实例资源总览(SJMCL 实例管理语义):一次性盘点,进页签时拉取
const overview = ref(null)

async function loadOverview() {
  const res = await call('resource_overview')
  if (res?.ok) overview.value = res
}

// ---- 模组 zip(传输页折叠迁入:导出在详情栏,导入在工坊 tab) ----
const zipPath = ref('')

async function onImportModZip() {
  const path = zipPath.value.trim()
  if (!path) {
    toast.warning(t('请填写 zip 路径'))
    return
  }
  // store.importModZip 自行提示结果并刷新
  await modStore.importModZip(path)
}

async function onExportModZip(packageId) {
  const res = await modStore.exportModZip(packageId)
  if (res?.ok) toast.success(t('已导出：{n0}（{n1}）', { n0: res.path, n1: formatSize(res.bytes) }))
  else if (res?.error) toast.error(res.error.message)
}

// 页签图标化(RimSort 列头语义):悬浮看全名;工坊 = Steam 原版资产
const tabs = [
  { id: 'overview', label: t('资源总览'), icon: 'database' },
  { id: 'matrix', label: t('库存矩阵'), icon: 'grid' },
  { id: 'workshop', label: t('工坊浏览'), icon: 'steam' },
  { id: 'collection', label: t('合集'), icon: 'box' },
]
const active = ref('matrix')
const query = ref('')
const workshopQuery = ref('')
const filter = ref('all')
const categoryFilter = ref('all')
const selectedModId = ref(null)
const selectedModIds = ref([])
const selectionAnchor = ref(null)
const selectedCollectionId = ref(null)
const workshopAcf = ref(false)

// 图标化芯片(排序页同构):rs = RimSort 原版资产,lucide 兜底
const filterChips = [
  { value: 'all', label: t('全部'), icon: 'layers', active: 'bg-bg-active text-text-main' },
  { value: 'core', label: t('核心 / DLC'), rs: 'ludeon', active: 'bg-bg-active text-text-main' },
  { value: 'workshop', label: t('工坊模组'), rs: 'steam', active: 'bg-accent-cool/15 text-accent-cool' },
  { value: 'local', label: t('本地模组'), rs: 'local', active: 'bg-accent-primary/15 text-accent-primary' },
  { value: 'error', label: t('有错误'), rs: 'error', active: 'bg-accent-danger/15 text-accent-danger' },
  { value: 'warning', label: t('有警告'), rs: 'warning', active: 'bg-accent-warn/15 text-accent-warn' },
  { value: 'duplicate', label: t('重复包名'), icon: 'copy', active: 'bg-accent-warn/15 text-accent-warn' },
  { value: 'inactive', label: t('未启用'), icon: 'eye-off', active: 'bg-bg-active text-text-main' },
]

const duplicateIds = computed(() => {
  const seen = new Map()
  for (const mod of [...modStore.activeMods, ...modStore.inactiveMods]) {
    const key = mod.packageId.toLowerCase()
    seen.set(key, (seen.get(key) || 0) + 1)
  }
  return new Set([...seen.entries()].filter(([, count]) => count > 1).map(([pid]) => pid))
})

const allMods = computed(() => {
  const map = new Map()
  for (const mod of [...modStore.activeMods, ...modStore.inactiveMods]) map.set(mod.packageId, mod)
  return [...map.values()]
})

const filtered = computed(() => {
  const normalized = query.value.trim().toLowerCase()
  let list = allMods.value
  if (['core', 'workshop', 'local'].includes(filter.value)) {
    list = list.filter((mod) => mod.source === filter.value)
  } else if (filter.value === 'error') {
    list = list.filter((mod) => mod.errorCount)
  } else if (filter.value === 'warning') {
    list = list.filter((mod) => mod.warningCount)
  } else if (filter.value === 'duplicate') {
    list = list.filter((mod) => duplicateIds.value.has(mod.packageId.toLowerCase()))
  } else if (filter.value === 'inactive') {
    list = list.filter((mod) => !isActive(mod.packageId))
  }
  if (categoryFilter.value !== 'all') {
    list = list.filter((mod) => modStore.categories[mod.packageId]?.category === categoryFilter.value)
  }
  if (!normalized) return list
  return list.filter(
    (mod) => mod.packageId.toLowerCase().includes(normalized) || mod.name.toLowerCase().includes(normalized)
  )
})

// ---- 多选（Shift 连选 / Ctrl 点选） ----
const selectedModSet = computed(() => new Set(selectedModIds.value))
const selectedCount = computed(() => selectedModIds.value.length)
const selectedActiveIds = computed(() => modStore.activeIds.filter((id) => selectedModSet.value.has(id)))
const selectedInactiveIds = computed(() =>
  modStore.inactiveMods.filter((mod) => selectedModSet.value.has(mod.packageId)).map((mod) => mod.packageId)
)

function isMultiSelected(packageId) {
  return selectedModSet.value.has(packageId)
}

function onCardSelect(mod, event) {
  const result = nextSelection(
    selectedModIds.value,
    filtered.value.map((item) => item.packageId),
    mod.packageId,
    selectionAnchor.value,
    { shift: event.shiftKey, toggle: event.ctrlKey || event.metaKey }
  )
  selectedModIds.value = result.ids
  selectionAnchor.value = result.anchor
  selectedModId.value = mod.packageId
}

function clearMultiSelection() {
  selectedModIds.value = []
  selectionAnchor.value = null
}

function disableSelected() {
  const ids = selectedActiveIds.value
  if (!ids.length) return
  modStore.disableMods(ids)
  clearMultiSelection()
}

function enableSelected() {
  const ids = selectedInactiveIds.value
  if (!ids.length) return
  modStore.enableMods(ids)
  clearMultiSelection()
}

async function copySelectedIds() {
  try {
    await navigator.clipboard.writeText(selectedModIds.value.join('\n'))
    toast.success(t('已复制 {n0} 个 ID', { n0: selectedModIds.value.length }))
  } catch {
    toast.error(t('剪贴板不可用'))
  }
}

function isTypingTarget(target) {
  const tag = target?.tagName
  return !!target?.isContentEditable || tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT'
}

function scrollToCard(packageId) {
  document.querySelector(`[data-pid="${CSS.escape(packageId)}"]`)?.scrollIntoView({ block: 'nearest' })
}

function onWindowKeydown(event) {
  if (event.key === 'Escape' && previewZoomOpen.value) {
    previewZoomOpen.value = false
    return
  }
  if (event.key === 'Escape' && selectedModIds.value.length) {
    clearMultiSelection()
    return
  }
  if (isTypingTarget(event.target) || active.value !== 'matrix') return
  const withMod = event.ctrlKey || event.metaKey
  const ids = filtered.value.map((mod) => mod.packageId)
  if (!ids.length) return
  if (withMod && event.key.toLowerCase() === 'a') {
    event.preventDefault()
    const result = selectAll(ids)
    selectedModIds.value = result.ids
    selectionAnchor.value = result.anchor
    if (result.anchor) selectedModId.value = result.anchor
    return
  }
  if (withMod && event.key.toLowerCase() === 'i') {
    event.preventDefault()
    const result = invertSelection(selectedModIds.value, ids)
    selectedModIds.value = result.ids
    selectionAnchor.value = result.anchor
    if (result.anchor) selectedModId.value = result.anchor
    return
  }
  if (!withMod && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) {
    event.preventDefault()
    const result = stepSelection(
      ids,
      selectedModId.value || selectionAnchor.value,
      event.key === 'ArrowDown' ? 1 : -1,
      { extend: event.shiftKey, anchorId: selectionAnchor.value, current: selectedModIds.value }
    )
    if (!result) return
    selectedModIds.value = result.ids
    selectionAnchor.value = result.anchor
    selectedModId.value = result.focus
    scrollToCard(result.focus)
  }
}

watch(active, () => clearMultiSelection())
watch(
  [() => modStore.activeIds, () => modStore.inactiveMods],
  () => {
    const alive = new Set([
      ...modStore.activeIds,
      ...modStore.inactiveMods.map((mod) => mod.packageId),
    ])
    const next = selectedModIds.value.filter((id) => alive.has(id))
    if (next.length !== selectedModIds.value.length) selectedModIds.value = next
    if (selectionAnchor.value && !alive.has(selectionAnchor.value)) selectionAnchor.value = null
  }
)

const workshopFiltered = computed(() => {
  const normalized = workshopQuery.value.trim().toLowerCase()
  if (!normalized) return modStore.workshopItems
  return modStore.workshopItems.filter(
    (mod) =>
      mod.packageId.toLowerCase().includes(normalized) ||
      mod.name.toLowerCase().includes(normalized) ||
      String(mod.workshopId || '').includes(normalized)
  )
})

const selectedMod = computed(() => {
  if (!selectedModId.value) return null
  return (
    allMods.value.find((mod) => mod.packageId === selectedModId.value) ||
    modStore.workshopItems.find((mod) => mod.packageId === selectedModId.value) ||
    null
  )
})
const selectedCollection = computed(
  () => modStore.collections.find((collection) => collection.id === selectedCollectionId.value) || null
)

const selectedIssues = computed(() =>
  selectedMod.value
    ? modStore.issues.filter((issue) => (issue.mods || []).includes(selectedMod.value.packageId))
    : []
)

const previewUrl = ref('')
const previewNote = ref('')
const previewLoading = ref(false)
const previewZoomOpen = ref(false)
const udForm = ref({ alias: '', color: '', note: '' })
const backfillName = ref(true)
const tagsText = ref('')
let previewRequest = 0
watch(selectedMod, async (mod) => {
  const request = ++previewRequest
  previewUrl.value = ''
  previewNote.value = ''
  previewLoading.value = false
  previewZoomOpen.value = false
  if (!mod) {
    udForm.value = { alias: '', color: '', note: '' }
    tagsText.value = ''
    return
  }
  const ud = (await modStore.getUserData(mod.packageId)) || {}
  if (request !== previewRequest) return
  udForm.value = { alias: ud.alias || '', color: ud.color || '', note: ud.note || '' }
  tagsText.value = (ud.tags || []).join(', ')
  previewLoading.value = true
  const res = await modStore.getModPreview(mod.packageId)
  if (request !== previewRequest) return
  previewLoading.value = false
  if (res?.ok && res.data_url) previewUrl.value = res.data_url
  else previewNote.value = res?.note || t('无预览图')
  // use-this-instead 替代建议(独立小卡,不进诊断 Issue;§3 拍板)
  alternatives.value = res?.alternatives || []
})

const alternatives = ref([])

function altInstalled(alt) {
  const pid = (alt.name || '').toLowerCase()
  return !!pid && [...modStore.activeMods, ...modStore.inactiveMods].some(
    (mod) => mod.packageId.toLowerCase() === pid || (alt.workshop_id && String(mod.workshopId || '') === alt.workshop_id)
  )
}

function openAlt(alt) {
  const url = alt.url || (alt.workshop_id ? `https://steamcommunity.com/sharedfiles/filedetails/?id=${alt.workshop_id}` : '')
  if (url) void modStore.openExternal(url)
  else toast.info(t('该替代没有可用链接'))
}

async function saveUserData() {
  if (!selectedMod.value) return
  const fields = {
    alias: udForm.value.alias,
    color: udForm.value.color,
    note: udForm.value.note,
    tags: tagsText.value.split(/[,，]/).map((tag) => tag.trim()).filter(Boolean),
  }
  await modStore.setUserData(selectedMod.value.packageId, fields)
  // 回填译名库覆盖层:别名非空且勾选时写入,清空别名则同步删除条目
  if (backfillName.value) {
    const res = await call('mod_names_put', selectedMod.value.packageId, udForm.value.alias.trim())
    if (res?.ok) {
      modStore.nameDb[selectedMod.value.packageId] = udForm.value.alias.trim()
      if (res.count !== undefined) toast.info(t('译名库已更新（共 {n0} 条个人译名）', { n0: res.count }))
    } else if (res?.error) toast.error(res.error.message)
  }
}

onMounted(async () => {
  await modStore.loadWorkspace()
  const workshop = await modStore.loadWorkshopItems()
  workshopAcf.value = !!workshop?.has_acf
  await modStore.loadCollections()
  void modStore.loadCategories()
  window.addEventListener('keydown', onWindowKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onWindowKeydown)
})

const collectionName = ref('')
const collectionDesc = ref('')
const importText = ref('')

async function confirmApplyCollection(collection) {
  const ok = await confirm.ask({
    title: t('应用合集「{n0}」？', { n0: collection.name }),
    message: t('将用这个合集（{n0} 项）替换当前启用列表。修改要点「保存」后才会写入 ModsConfig。', { n0: collection.count }),
    confirmLabel: t('应用'),
  })
  if (!ok) return
  await modStore.applyCollection(collection.id)
}

async function saveCollection() {
  const name = collectionName.value.trim()
  if (!name) {
    toast.info(t('请先输入合集名称'))
    return
  }
  const res = await modStore.createCollection(name, collectionDesc.value.trim())
  if (res?.ok) {
    collectionName.value = ''
    collectionDesc.value = ''
  }
}

async function importFromText() {
  const text = importText.value.trim()
  if (!text) return
  const res = await modStore.importCollection(text)
  if (res?.ok) importText.value = ''
}

function onImportFile(event) {
  const file = event.target.files?.[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = async () => {
    const res = await modStore.importCollection(String(reader.result || ''))
    if (res?.ok) importText.value = ''
  }
  reader.readAsText(file, 'utf-8')
  event.target.value = ''
}

// ---- SteamCMD（原工具页迁入工坊浏览）----
const steamcmdInfo = ref(null)
const steamIdsInput = ref('')

async function loadSteamcmd() {
  steamcmdInfo.value = await modStore.steamcmdStatus()
}
async function downloadSteamcmd() {
  await modStore.steamcmdDownload()
  await loadSteamcmd()
}
async function downloadSteamItems() {
  const ids = steamIdsInput.value.split(/[ ,，;；]/).map((s) => s.trim()).filter((s) => /^\d+$/.test(s))
  if (!ids.length) {
    toast.warning(t('请填入工坊 ID（数字，逗号分隔）'))
    return
  }
  await modStore.steamcmdDownloadItems(ids)
}
async function importSteamItems() {
  await modStore.steamcmdImport()
}
watch(active, (tab) => {
  if (tab === 'workshop' && !steamcmdInfo.value) void loadSteamcmd()
})

function isActive(packageId) {
  return modStore.activeIds.includes(packageId)
}
function positionOf(packageId) {
  return modStore.activeIds.indexOf(packageId) + 1
}
function depStatus(packageId) {
  const key = String(packageId).toLowerCase()
  if (modStore.activeIds.some((id) => String(id).toLowerCase() === key)) return ''
  if (modStore.inactiveMods.some((mod) => String(mod.packageId).toLowerCase() === key)) return 'inactive'
  return 'missing'
}
function workshopUrl(mod) {
  if (mod?.url) return mod.url
  if (mod?.workshopId) return `https://steamcommunity.com/sharedfiles/filedetails/?id=${mod.workshopId}`
  return ''
}

function sourceLabel(source) {
  return { core: t('核心'), workshop: t('工坊'), local: t('本地'), self: t('自身') }[source] || source
}
function sourceClass(source) {
  return {
    core: 'bg-bg-active text-text-dim',
    workshop: 'bg-accent-cool/15 text-accent-cool',
    local: 'bg-accent-primary/15 text-accent-primary',
  }[source] || 'bg-bg-active text-text-dim'
}
function severityLabel(issue) {
  // 软警告(Issue.soft):Waylith 1.7 兼容 1.6 模组,低强度展示
  if (issue.soft && issue.severity === 'warning') return t('软警告')
  return { error: t('错误'), warning: t('警告'), info: t('提示') }[issue.severity] || issue.severity
}
function severityClass(issue) {
  if (issue.soft && issue.severity === 'warning') return 'bg-accent-warn/10 text-accent-warn/70'
  return {
    error: 'bg-accent-danger/15 text-accent-danger',
    warning: 'bg-accent-warn/15 text-accent-warn',
    info: 'bg-bg-active text-text-dim',
  }[issue.severity] || 'bg-bg-active text-text-dim'
}
function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
function formatDate(seconds) {
  if (!seconds) return '—'
  const date = new Date(seconds * 1000)
  if (Number.isNaN(date.getTime())) return '—'
  return date.toISOString().slice(0, 10)
}
function formatSize(bytes) {
  const value = Number(bytes) || 0
  if (!value) return '—'
  if (value >= 1024 ** 3) return `${(value / 1024 ** 3).toFixed(1)} GB`
  if (value >= 1024 ** 2) return `${(value / 1024 ** 2).toFixed(1)} MB`
  return `${Math.round(value / 1024)} KB`
}
</script>
