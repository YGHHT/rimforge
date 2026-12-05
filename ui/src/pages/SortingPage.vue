<template>
  <div class="flex h-full w-full flex-col gap-1">
    <PlanBanner />
    <AliasDraftBanner />
    <div
      v-if="focusIds.length"
      class="flex flex-wrap items-center gap-2 rounded-md border border-accent-primary/40 bg-accent-primary/10 px-2 py-1 text-[0.65rem] text-accent-primary"
    >
      <AppIcon name="search" :size="11" />
      <span class="min-w-0 flex-1 truncate">{{ t('sortingPage.focused', { count: focusIds.length, names: focusNames }) }}</span>
      <button type="button" class="rounded bg-accent-primary/20 px-2 py-0.5 font-bold hover:bg-accent-primary/30" @click="clearFocus">{{ t('sortingPage.showAll') }}</button>
    </div>
    <Transition name="sel-island">
      <div
        v-if="selectedCount > 1"
        role="toolbar"
        :aria-label="t('sortingPage.multiSelect')"
        class="sel-island fixed left-1/2 top-14 z-40 flex max-w-[min(96vw,68rem)] flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-accent-primary/40 bg-bg-elevated px-3 py-1.5 text-[0.65rem] text-text-dim shadow-xl"
      >
        <span
          class="shrink-0 rounded-full bg-accent-primary/15 px-2 py-0.5 font-bold text-accent-primary"
          :title="t('sortingPage.selectHint')"
        >{{ t('sortingPage.selected', { count: selectedCount }) }}</span>
        <span class="hidden shrink-0 text-text-subtle md:inline">{{ t('sortingPage.selectHint') }}</span>
        <button
          v-if="selectedActiveIds.length"
          type="button"
          class="shrink-0 rounded-full bg-accent-warn/15 px-2.5 py-0.5 font-bold text-accent-warn hover:bg-accent-warn/25"
          @click="disableSelected"
        >{{ t('sortingPage.disableSelected', { count: selectedActiveIds.length }) }}</button>
        <button
          v-if="selectedInactiveIds.length"
          type="button"
          class="shrink-0 rounded-full bg-accent-success/15 px-2.5 py-0.5 font-bold text-accent-success hover:bg-accent-success/25"
          @click="enableSelected"
        >{{ t('sortingPage.enableSelected', { count: selectedInactiveIds.length }) }}</button>
        <button
          v-if="selectedActiveIds.length >= 2"
          type="button"
          class="shrink-0 rounded-full bg-accent-cool/15 px-2.5 py-0.5 font-bold text-accent-cool hover:bg-accent-cool/25"
          :title="t('sortingPage.interlockTip')"
          @click="createInterlockFromSelection"
        >{{ t('sortingPage.createInterlock') }}</button>
        <button
          type="button"
          class="shrink-0 rounded-full bg-bg-muted px-2.5 py-0.5 font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
          @click="copySelectedIds"
        >{{ t('sortingPage.copyId') }}</button>
        <button
          type="button"
          class="ml-auto shrink-0 rounded-full px-2.5 py-0.5 font-bold text-text-subtle hover:bg-bg-hover hover:text-text-main"
          @click="clearSelection"
        >{{ t('sortingPage.clearSelection') }}</button>
      </div>
    </Transition>
    <div ref="panesRow" class="h-scroll flex min-h-0 flex-1 gap-1 overflow-x-auto overflow-y-hidden">
      <!-- 左：选中模组详情（缩略图 + 元数据 + 描述/依赖/问题） -->
      <section v-if="ui.sortCols.details" class="flex min-h-0 w-72 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <div class="flex items-center gap-2 border-b border-border-base px-3 py-2">
          <span class="text-xs font-bold text-text-dim">{{ t('sortingPage.modDetails') }}</span>
          <span
            v-if="selectedMod"
            class="ml-auto rounded bg-bg-muted px-1.5 py-0.5 text-[0.55rem] text-text-subtle"
            :title="sourceMeta(selectedMod).label"
          >{{ sourceLabelOf(selectedMod) }}</span>
        </div>
        <div class="min-h-0 flex-1 overflow-y-auto p-2 text-xs text-text-dim">
          <p
            v-if="selectedCount > 1"
            class="mb-1.5 rounded bg-accent-primary/10 px-1.5 py-1 text-[0.6rem] font-bold text-accent-primary"
          >{{ t('sortingPage.detailLast', { count: selectedCount }) }}</p>
          <template v-if="selectedMod">
            <div class="mb-2 overflow-hidden rounded-md border border-border-base bg-bg-deep">
              <button
                type="button"
                class="group relative block w-full"
                :class="selectedPreview ? 'cursor-zoom-in' : 'cursor-default'"
                :title="selectedPreview ? t('sortingPage.viewOriginal') : ''"
                @click="openPreviewZoom"
              >
                <img
                  v-if="selectedPreview"
                  :src="selectedPreview"
                  :alt="t('sortingPage.previewImage')"
                  class="block aspect-video w-full bg-bg-deep object-contain transition-opacity"
                  :class="previewLoading ? 'opacity-60' : 'opacity-100'"
                  @load="previewLoading = false"
                  @error="onPreviewError"
                />
                <div v-else class="flex aspect-video items-center justify-center px-4 text-center text-[0.65rem] leading-4 text-text-subtle">
                  {{ previewLoading ? t('sortingPage.loadingPreview') : (previewNote || t('sortingPage.noPreview')) }}
                </div>
                <div v-if="selectedPreview && previewLoading" class="pointer-events-none absolute inset-0 flex items-center justify-center">
                  <span class="size-4 animate-spin rounded-full border-2 border-text-subtle/30 border-t-accent-primary"></span>
                </div>
                <span
                  v-if="selectedPreview && !previewLoading"
                  class="pointer-events-none absolute bottom-1 right-1 rounded bg-black/55 px-1 py-0.5 text-[0.55rem] text-white opacity-0 transition-opacity group-hover:opacity-100"
                >{{ t('sortingPage.clickZoom') }}</span>
              </button>
            </div>
            <div class="flex items-start gap-1.5">
              <p class="min-w-0 flex-1 text-sm font-bold leading-5" :class="severityOf(selectedMod) === 'error' ? 'text-accent-danger' : 'text-text-main'">{{ selectedMod.name }}</p>
              <span
                v-if="positionOf(selectedMod.packageId)"
                class="shrink-0 rounded bg-bg-muted px-1 py-0.5 font-mono text-[0.55rem] text-text-subtle tabular-nums"
              >#{{ positionOf(selectedMod.packageId) }}</span>
            </div>
            <p class="mt-0.5 break-all font-mono text-[0.6rem] text-text-subtle select-text" :title="t('sortingPage.clickToCopy')">{{ selectedMod.packageId }}</p>
            <div class="mt-1.5 flex flex-wrap gap-1">
              <span class="rounded bg-bg-active px-1.5 py-0.5 text-[0.55rem] font-bold text-text-dim">{{ selectedMod.source }}</span>
              <span v-if="selectedCategory" class="rounded bg-accent-cool/15 px-1.5 py-0.5 text-[0.55rem] font-bold text-accent-cool">{{ selectedCategory.label }}</span>
              <span v-if="interlockOf(selectedMod.packageId)" class="rounded bg-accent-cool/15 px-1.5 py-0.5 text-[0.55rem] font-bold text-accent-cool" :title="interlockTitle(selectedMod.packageId)">{{ t('sortingPage.interlock') }}</span>
              <span v-if="lpBadgeOf(selectedMod.packageId)" class="rounded bg-accent-primary/15 px-1.5 py-0.5 text-[0.55rem] font-bold text-accent-primary" :title="lpBadgeTitle(selectedMod.packageId)">{{ t('sortingPage.languagePack') }}</span>
              <span v-if="mpBadgeOf(selectedMod.packageId)" class="rounded px-1.5 py-0.5 text-[0.55rem] font-bold" :class="mpBadgeOf(selectedMod.packageId).badge_class" :title="mpBadgeTitle(selectedMod.packageId)">MP</span>
            </div>

            <dl class="mt-2 space-y-1 text-[0.65rem]">
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.author') }}</dt><dd class="min-w-0 break-all">{{ selectedMod.author || '—' }}</dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.version') }}</dt><dd>{{ selectedMod.version || '—' }}</dd></div>
              <div v-if="selectedMod.workshopId" class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.workshop') }}</dt><dd class="font-mono">{{ selectedMod.workshopId }}</dd></div>
              <div v-if="selectedMod.size" class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.size') }}</dt><dd>{{ formatSize(selectedMod.size) }}</dd></div>
              <div v-if="selectedMod.updatedAt" class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.update') }}</dt><dd>{{ formatDate(selectedMod.updatedAt) }}</dd></div>
              <div class="flex"><dt class="w-12 shrink-0 text-text-subtle">{{ t('sortingPage.path') }}</dt><dd class="min-w-0 break-all font-mono text-[0.55rem]" :title="selectedMod.path">{{ selectedMod.path || '—' }}</dd></div>
            </dl>

            <section class="mt-2 rounded-md border border-border-base bg-bg-muted/60 p-1.5">
              <div class="flex items-center gap-1">
                <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('sortingPage.description') }}</span>
                <button
                  v-if="selectedDescription.length > 220"
                  type="button"
                  class="ml-auto text-[0.55rem] text-accent-cool underline"
                  @click="descriptionOpen = !descriptionOpen"
                >{{ descriptionOpen ? t('sortingPage.collapse') : t('sortingPage.expand') }}</button>
              </div>
              <p
                class="mt-1 whitespace-pre-wrap break-words text-[0.62rem] leading-4 text-text-dim select-text"
                :style="descriptionOpen ? '' : 'max-height: 6.5rem; overflow: hidden'"
              >{{ selectedDescription || t('sortingPage.noDescription') }}</p>
            </section>

            <section v-if="selectedDependencies.length" class="mt-2">
              <p class="mb-1 text-[0.6rem] font-bold text-text-subtle">{{ t('sortingPage.dependencies', { count: selectedDependencies.length }) }}</p>
              <div class="space-y-0.5">
                <button
                  v-for="dep in dependencyPreview"
                  :key="dep.pid"
                  type="button"
                  class="flex w-full items-center gap-1 rounded px-1 py-0.5 text-left text-[0.62rem] hover:bg-bg-hover"
                  :title="dep.pid"
                  @click="selectDependency(dep.pid)"
                >
                  <span class="min-w-0 flex-1 truncate" :class="dep.status === 'missing' ? 'text-accent-danger' : 'text-text-dim'">{{ dep.name }}</span>
                  <span v-if="dep.status === 'inactive'" class="shrink-0 text-[0.55rem] text-accent-warn">{{ t('sortingPage.inactive') }}</span>
                  <span v-else-if="dep.status === 'missing'" class="shrink-0 text-[0.55rem] text-accent-danger">{{ t('sortingPage.missing') }}</span>
                </button>
              </div>
              <p v-if="selectedDependencies.length > 10" class="mt-0.5 text-[0.55rem] text-text-subtle">{{ t('sortingPage.moreDeps', { count: selectedDependencies.length - 10 }) }}</p>
            </section>

            <section v-if="loadAfterPreview.length || loadBeforePreview.length || incompatiblePreview.length" class="mt-2">
              <div v-if="loadAfterPreview.length" class="mb-1">
                <p class="text-[0.55rem] font-bold text-text-subtle">{{ t('sortingPage.loadAfter') }}</p>
                <div class="mt-0.5 flex flex-wrap gap-0.5">
                  <button v-for="pid in loadAfterPreview" :key="pid" type="button" class="rounded bg-bg-active px-1 py-0.5 text-[0.55rem] hover:bg-bg-hover" :title="`${pid} | ${t('sortingPage.clickSetName')}`" @click="onRelationChip(pid)">{{ dependencyLabel(pid) }}</button>
                </div>
              </div>
              <div v-if="loadBeforePreview.length" class="mb-1">
                <p class="text-[0.55rem] font-bold text-text-subtle">{{ t('sortingPage.loadBefore') }}</p>
                <div class="mt-0.5 flex flex-wrap gap-0.5">
                  <button v-for="pid in loadBeforePreview" :key="pid" type="button" class="rounded bg-bg-active px-1 py-0.5 text-[0.55rem] hover:bg-bg-hover" :title="`${pid} | ${t('sortingPage.clickSetName')}`" @click="onRelationChip(pid)">{{ dependencyLabel(pid) }}</button>
                </div>
              </div>
              <div v-if="incompatiblePreview.length">
                <p class="text-[0.55rem] font-bold text-accent-danger">{{ t('sortingPage.incompatible') }}</p>
                <div class="mt-0.5 flex flex-wrap gap-0.5">
                  <button v-for="pid in incompatiblePreview" :key="pid" type="button" class="rounded bg-accent-danger/15 px-1 py-0.5 text-[0.55rem] text-accent-danger hover:bg-accent-danger/25" :title="`${pid} | ${t('sortingPage.clickSetName')}`" @click="onRelationChip(pid)">{{ dependencyLabel(pid) }}</button>
                </div>
              </div>
            </section>

            <section v-if="selectedIssues.length" class="mt-2">
              <p class="mb-1 text-[0.6rem] font-bold text-text-subtle">{{ t('sortingPage.issues', { count: selectedIssues.length }) }}</p>
              <div v-for="issue in selectedIssues.slice(0, 3)" :key="issue.id" class="mb-1 rounded border border-border-base bg-bg-muted p-1.5 text-[0.6rem] leading-4">
                <span class="mr-1 rounded px-1 text-[0.55rem]" :class="issue.soft && issue.severity === 'warning' ? 'bg-accent-warn/10 text-accent-warn/70' : issue.severity === 'error' ? 'bg-accent-danger/15 text-accent-danger' : 'bg-accent-warn/15 text-accent-warn'">{{ severityLabel(issue) }}</span>
                {{ issue.message }}
                <p v-if="issue.suggested_actions?.length" class="mt-0.5 text-text-subtle">{{ t('sortingPage.suggest') }} {{ issue.suggested_actions.join('; ') }}</p>
                <div v-if="issue.type === 'missing_dependency'" class="mt-1 flex flex-wrap gap-1">
                  <button
                    v-for="dep in missingDepLinks(issue)"
                    :key="dep.id"
                    type="button"
                    class="rounded bg-bg-active px-1.5 py-0.5 text-[0.55rem]"
                    :class="dep.url ? 'text-accent-cool hover:underline' : 'text-text-subtle'"
                    :disabled="!dep.url"
                    :title="dep.id"
                    @click="openDep(dep.url)"
                  >{{ dep.url ? t('sortingPage.goWorkshop') : '' }}{{ dep.name }}</button>
                </div>
              </div>
            </section>

            <section v-if="detailAlternatives.length" class="mt-2 rounded-md border border-accent-cool/40 bg-accent-cool/5 p-1.5">
              <p class="mb-1 text-[0.6rem] font-bold text-accent-cool">{{ t('sortingPage.alternatives') }}</p>
              <div v-for="(alt, index) in detailAlternatives.slice(0, 4)" :key="index" class="flex items-center gap-1 text-[0.6rem]">
                <span class="min-w-0 flex-1 truncate">{{ alt.name }}</span>
                <button
                  v-if="alt.workshop_id || alt.url"
                  type="button"
                  class="shrink-0 text-accent-cool underline"
                  @click="modStore.openExternal(alt.url || `https://steamcommunity.com/sharedfiles/filedetails/?id=${alt.workshop_id}`)"
                >{{ t('sortingPage.workshop') }}</button>
              </div>
            </section>

            <section class="mt-2">
              <div class="flex items-center gap-1">
                <span class="text-[0.6rem] font-bold text-text-subtle">{{ t('sortingPage.tags') }}</span>
                <button type="button" class="ml-auto text-[0.55rem] text-accent-cool underline" @click="ui.navigate('inventory')">{{ t('sortingPage.edit') }}</button>
              </div>
              <div class="mt-0.5 flex flex-wrap gap-0.5">
                <template v-if="selectedUserData.tags?.length">
                  <span v-for="tag in selectedUserData.tags" :key="tag" class="rounded bg-bg-active px-1 py-0.5 text-[0.55rem]">{{ tag }}</span>
                </template>
                <span v-else class="text-[0.55rem] text-text-subtle">{{ t('sortingPage.none') }}</span>
              </div>
              <p v-if="userDataNote" class="mt-1 rounded bg-bg-muted p-1.5 text-[0.6rem] leading-4 text-text-subtle">{{ userDataNote }}</p>
            </section>

            <div class="mt-2 grid grid-cols-2 gap-1">
              <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.sidebarTab = 'rules'">{{ t('sortingPage.rules') }}</button>
              <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('inventory')">{{ t('sortingPage.modsPage') }}</button>
              <button class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] hover:bg-bg-hover" @click="ui.navigate('diagnostics')">{{ t('sortingPage.depsDiag') }}</button>
              <button
                v-if="workshopUrlOf(selectedMod)"
                class="rounded bg-bg-muted px-2 py-1 text-[0.65rem] text-accent-cool hover:bg-bg-hover"
                @click="modStore.openExternal(workshopUrlOf(selectedMod))"
              >{{ t('sortingPage.openWorkshop') }}</button>
            </div>
          </template>
          <div v-else class="flex h-full flex-col items-center justify-center gap-2 text-center">
            <p class="text-[0.7rem] text-text-subtle">{{ t('sortingPage.clickRow') }}</p>
            <p class="text-[0.6rem] text-text-subtle">{{ t('sortingPage.dragHint') }}</p>
          </div>
        </div>
      </section>

      <!-- 中：停用列表（库） -->
      <section
        v-if="ui.sortCols.inactive"
        ref="inactivePane"
        class="flex min-h-0 min-w-[300px] flex-1 flex-col rounded-md border border-border-base bg-bg-surface"
        :style="{ flexGrow: 1 - listSplit }"
      >
        <div class="border-b border-border-base px-3 py-2">
          <div class="flex min-w-0 items-center gap-1.5">
            <span class="size-1.5 shrink-0 rounded-full bg-accent-cool"></span>
            <span class="shrink-0 whitespace-nowrap text-xs font-bold text-text-dim">{{ t('sortingPage.inactiveList') }}</span>
            <span class="shrink-0 whitespace-nowrap rounded-md bg-bg-muted px-1 py-0.5 text-[0.65rem] text-text-subtle" :title="t('sortingPage.showOfTotal', { shown: inactiveFiltered.length, total: modStore.inactiveMods.length })">{{ inactiveFiltered.length }}/{{ modStore.inactiveMods.length }}</span>
            <div class="ml-auto flex min-w-0 flex-1 items-center justify-end gap-1">
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 items-center justify-center rounded"
                :class="inactiveSearchVisible ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
                :title="t('sortingPage.searchPlaceholder')"
                @click="toggleSearchVisible('inactive')"
              ><AppIcon name="search" :size="12" /></button>
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 items-center justify-center rounded"
                :class="inactiveSortBy === 'mtime' ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
                :title="inactiveSortBy === 'mtime' ? t('sortingPage.sortMtimeReset') : t('sortingPage.sortMtime')"
                @click="inactiveSortBy = inactiveSortBy === 'mtime' ? null : 'mtime'"
              ><AppIcon name="clock" :size="12" /></button>
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 items-center justify-center rounded"
                :class="inactiveDesc ? 'bg-accent-primary/15 text-accent-primary' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
                :title="t('sortingPage.descending')"
                @click="inactiveDesc = !inactiveDesc"
              ><AppIcon name="sort" :size="12" /></button>
              <div v-show="inactiveSearchVisible" class="relative min-w-0 max-w-36 flex-1">
                <AppIcon name="search" :size="11" class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-text-subtle" />
                <input
                  v-model="inactiveQuery"
                  type="text"
                  :placeholder="t('sortingPage.searchPlaceholder')"
                  class="w-full min-w-0 rounded-md border border-border-base bg-bg-inset py-1 pl-6 pr-5 text-xs text-text-main outline-none focus:border-accent-primary/60"
                />
                <button
                  v-if="inactiveQuery"
                  type="button"
                  class="absolute right-1 top-1/2 -translate-y-1/2 text-text-subtle hover:text-text-main"
                  :title="t('sortingPage.clearSearch')"
                  @click="inactiveQuery = ''"
                ><AppIcon name="x" :size="10" /></button>
              </div>
              <button
                type="button"
                class="flex shrink-0 items-center rounded-md border border-border-base bg-bg-muted px-1 py-1"
                :class="inactiveHasFilter ? 'text-accent-primary' : inactiveFiltersOpen ? 'text-text-main' : 'text-text-subtle hover:text-text-main'"
                :title="inactiveFiltersOpen ? t('sortingPage.hideSourceFilters') : t('sortingPage.showSourceFilters')"
                @click="inactiveFiltersOpen = !inactiveFiltersOpen"
              ><RsIcon :name="inactiveFiltersOpen ? 'filter' : 'nofilter'" :size="13" /></button>
            </div>
          </div>
          <div v-show="inactiveFiltersOpen" class="no-scrollbar mt-1 flex h-6 items-center gap-0.5 overflow-x-auto overflow-y-hidden">
            <span class="mr-1 shrink-0 text-[0.6rem] text-text-subtle">{{ t('sortingPage.source') }}</span>
            <button
              v-for="chip in sourceChips"
              :key="`inactive-${chip.value}`"
              type="button"
              class="flex h-5 w-5 shrink-0 items-center justify-center rounded"
              :class="inactiveSourceFilter === chip.value ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
              :title="chip.label"
              :aria-label="chip.label"
              @click="inactiveSourceFilter = chip.value"
            ><RsIcon v-if="chip.rs" :name="chip.rs" :size="13" /><AppIcon v-else :name="chip.icon" :size="12" /></button>
          </div>
        </div>
        <div class="flex min-h-0 flex-1 flex-col">
          <VirtualDragList
            ref="inactiveListRef"
            v-model="inactiveFiltered"
            data-key="packageId"
            :size="30"
            class="min-h-0 flex-1"
            :group="{ name: 'mods', put: true }"
            :get-drag-meta="inactiveDragMeta"
            data-tour="sorting-inactive-list"
            @drag="vdlDragStart('inactive', $event)"
            @drop="vdlDrop('inactive', $event)"
            @dragend="endDrag"
          >
            <template #item="{ record: mod }">
              <div
                class="select-trigger flex h-full cursor-pointer items-center gap-2 overflow-hidden border-b border-l-2 border-border-base/50 px-3 text-xs"
                :style="{ borderLeftColor: stripeColor(mod) }"
                :data-pid="mod.packageId"
                :class="[
                  isSelected(mod.packageId)
                    ? (selectedId === mod.packageId ? 'bg-accent-primary/20 text-text-main ring-1 ring-inset ring-accent-primary/40' : 'bg-accent-primary/10 text-text-main')
                    : 'text-text-dim hover:bg-bg-hover',
                  dragPids.includes(mod.packageId) ? 'opacity-40' : '',
                ]"
                :title="rowTitle(mod, t('sortingPage.rowTitle'))"
                @click="onRowSelect(mod, 'inactive', $event)"
                @contextmenu.prevent="openCtx(mod, $event, 'inactive')"
              >
                <span class="cursor-grab select-none text-text-subtle" :title="t('sortingPage.dragSort')">⠿</span>
                <RsIcon :name="sourceIconOf(mod)" :size="14" :title="sourceLabelOf(mod)" />
                <span class="min-w-0 flex-1 truncate font-semibold" :class="severityOf(mod) === 'error' ? 'text-accent-danger' : ''">{{ aliasOf(mod) }}</span>
            <span
              v-if="lpBadgeOf(mod.packageId)"
              class="flex max-w-[9rem] shrink-0 items-center gap-0.5 rounded bg-accent-primary/15 px-1 text-[0.55rem] font-bold text-accent-primary"
              :title="lpBadgeTitle(mod.packageId)"
            ><AppIcon name="languages" :size="9" /><span class="min-w-0 truncate">{{ lpBadgeOf(mod.packageId) }}</span></span>
            <span
              v-if="mpBadgeOf(mod.packageId)"
              class="shrink-0 rounded px-1 text-[0.55rem] font-bold"
              :class="mpBadgeOf(mod.packageId).badge_class"
              :title="mpBadgeTitle(mod.packageId)"
            >MP</span>
            <span
              v-if="aiTouched.has(mod.packageId)"
              class="shrink-0 rounded bg-accent-primary/20 px-1 text-[0.6rem] font-bold text-accent-primary"
              :title="t('sortingPage.aiDraft')"
            >AI</span>
              </div>
            </template>
          </VirtualDragList>
          <p v-if="!inactiveFiltered.length" class="p-3 text-center text-[0.65rem] leading-4 text-text-subtle">
            {{ inactiveQuery || inactiveSourceFilter !== 'all'
              ? t('sortingPage.noMatchFor', { query: inactiveQuery || t('sortingPage.currentFilter') })
              : modStore.inactiveMods.length
                ? t('sortingPage.noModsFilter')
                : t('sortingPage.dropDisable') }}
          </p>
        </div>
      </section>

      <!-- 两列表之间的分隔条：左右拖动分配宽度，双击恢复 50/50 -->
      <div
        v-if="ui.sortCols.inactive"
        class="group relative w-2 shrink-0 cursor-col-resize touch-none rounded bg-bg-inset/40 hover:bg-accent-primary/10"
        role="separator"
        aria-orientation="vertical"
        :title="t('sortingPage.resizeHint')"
        @pointerdown="startListSplit"
        @dblclick="resetListSplit"
      >
        <span class="pointer-events-none absolute left-1/2 top-1/2 h-10 w-0.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-border-strong transition-colors group-hover:bg-accent-primary"></span>
      </div>

      <!-- 右：启用列表（排序主区） -->
      <section
        class="flex min-h-0 min-w-[300px] flex-1 flex-col rounded-md border border-border-base bg-bg-surface"
        :style="{ flexGrow: listSplit }"
      >
        <div class="border-b border-border-base px-3 py-2">
          <div class="flex min-w-0 items-center gap-1.5">
            <span class="size-1.5 shrink-0 rounded-full bg-accent-success"></span>
            <span class="shrink-0 whitespace-nowrap text-xs font-bold text-text-dim">{{ t('sortingPage.activeList') }}</span>
            <span class="shrink-0 whitespace-nowrap rounded-md bg-bg-muted px-1 py-0.5 text-[0.65rem] text-text-subtle" :title="t('sortingPage.showOfTotal', { shown: filtered.length, total: modStore.activeMods.length })">{{ filtered.length }}/{{ modStore.activeMods.length }}</span>
            <button
              v-if="modStore.sortWarnings.length || modStore.issues.length"
              type="button"
              class="flex shrink-0 items-center gap-1 whitespace-nowrap rounded bg-accent-warn/15 px-1.5 py-0.5 text-[0.6rem] font-bold text-accent-warn hover:bg-accent-warn/25"
              :title="t('sortingPage.issuesCount', { count: modStore.sortWarnings.length + modStore.issues.length })"
              @click="ui.issuesOpen = true"
            ><AppIcon name="alert" :size="11" />{{ modStore.sortWarnings.length + modStore.issues.length }}</button>
            <div class="ml-auto flex min-w-0 flex-1 items-center justify-end gap-1">
              <button
                type="button"
                class="flex h-6 w-6 shrink-0 items-center justify-center rounded"
                :class="activeSearchVisible ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
                :title="t('sortingPage.searchPlaceholder')"
                @click="toggleSearchVisible('active')"
              ><AppIcon name="search" :size="12" /></button>
              <div v-show="activeSearchVisible" class="relative min-w-0 max-w-36 flex-1">
                <AppIcon name="search" :size="11" class="pointer-events-none absolute left-1.5 top-1/2 -translate-y-1/2 text-text-subtle" />
                <input
                  v-model="query"
                  type="text"
                  :placeholder="t('sortingPage.searchPlaceholder')"
                  class="w-full min-w-0 rounded-md border border-border-base bg-bg-inset py-1 pl-6 pr-5 text-xs text-text-main outline-none focus:border-accent-primary/60"
                />
                <button
                  v-if="query"
                  type="button"
                  class="absolute right-1 top-1/2 -translate-y-1/2 text-text-subtle hover:text-text-main"
                  :title="t('sortingPage.clearSearch')"
                  @click="query = ''"
                ><AppIcon name="x" :size="10" /></button>
              </div>
              <button
                type="button"
                class="flex shrink-0 items-center rounded-md border border-border-base bg-bg-muted px-1 py-1"
                :class="hasActiveFilter ? 'text-accent-primary' : filtersOpen ? 'text-text-main' : 'text-text-subtle hover:text-text-main'"
                :title="filtersOpen ? t('sortingPage.hideFilters') : t('sortingPage.showFilters')"
                @click="filtersOpen = !filtersOpen"
              ><RsIcon :name="filtersOpen ? 'filter' : 'nofilter'" :size="13" /></button>
              <div class="relative shrink-0">
                <button
                  type="button"
                  class="flex items-center rounded-md border border-border-base bg-bg-muted px-1 py-1 text-text-subtle hover:bg-bg-hover hover:text-text-main"
                  :title="t('sortingPage.toggleColumns')"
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
          <div v-show="filtersOpen" class="no-scrollbar mt-1 flex h-6 items-center gap-0.5 overflow-x-auto overflow-y-hidden">
            <span class="mr-1 shrink-0 text-[0.6rem] text-text-subtle">{{ t('sortingPage.source') }}</span>
            <button
              v-for="chip in sourceChips"
              :key="`active-${chip.value}`"
              type="button"
              class="flex h-5 w-5 shrink-0 items-center justify-center rounded"
              :class="sourceFilter === chip.value ? 'bg-bg-active text-text-main' : 'text-text-subtle hover:bg-bg-hover hover:text-text-main'"
              :title="chip.label"
              :aria-label="chip.label"
              @click="sourceFilter = chip.value"
            ><RsIcon v-if="chip.rs" :name="chip.rs" :size="13" /><AppIcon v-else :name="chip.icon" :size="12" /></button>
            <span class="mx-1 h-3 w-px shrink-0 bg-border-base"></span>
            <span class="mr-1 shrink-0 text-[0.6rem] text-text-subtle">{{ t('sortingPage.status') }}</span>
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
        </div>
        <div class="flex min-h-0 flex-1 flex-col">
          <div v-if="isEmpty && !modStore.isScanning" class="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
            <p class="text-sm font-bold text-text-main">{{ t('sortingPage.noGame') }}</p>
            <p class="max-w-[320px] text-xs leading-4 text-text-subtle">{{ t('sortingPage.noGameDesc') }}</p>
            <button
              type="button"
              class="flex items-center gap-1.5 rounded-md bg-accent-primary px-4 py-2 text-xs font-bold text-on-accent-primary hover:bg-accent-primary/90"
              @click="ui.firstRunOpen = true"
            ><AppIcon name="settings" :size="13" />{{ t('sortingPage.configPaths') }}</button>
            <button
              type="button"
              class="text-xs text-text-subtle underline hover:text-text-main"
              @click="ui.navigate('settings'); ui.settingsTab = 'paths'"
            >{{ t('sortingPage.goSettings') }}</button>
          </div>
          <template v-else>
            <VirtualDragList
              ref="activeListRef"
              v-model="filtered"
              data-key="packageId"
              :size="30"
              class="min-h-0 flex-1"
              :group="{ name: 'mods', put: true }"
              :get-drag-meta="activeDragMeta"
              data-tour="sorting-active-list"
              :data-explanation="t('启用列表:当前游戏加载顺序。拖拽调序,插入线决定落点;右键更多操作')"
              @drag="vdlDragStart('active', $event)"
              @drop="vdlDrop('active', $event)"
              @dragend="endDrag"
            >
              <template #item="{ record: mod }">
                <div
                  class="select-trigger flex h-full cursor-pointer items-center gap-2 overflow-hidden border-b border-l-2 border-border-base/50 px-3 text-xs"
                  :style="{ borderLeftColor: stripeColor(mod) }"
                  :data-pid="mod.packageId"
                  :class="[
                    isSelected(mod.packageId)
                      ? (selectedId === mod.packageId ? 'bg-accent-primary/20 text-text-main ring-1 ring-inset ring-accent-primary/40' : 'bg-accent-primary/10 text-text-main')
                      : 'text-text-dim hover:bg-bg-hover',
                    dragPids.includes(mod.packageId) ? 'opacity-40' : '',
                  ]"
                  :title="rowTitle(mod, t('sortingPage.rowTitle'))"
                  @click="onRowSelect(mod, 'active', $event)"
                  @contextmenu.prevent="openCtx(mod, $event, 'active')"
                >
                  <span class="cursor-grab select-none text-text-subtle" :title="t('sortingPage.dragSort')">⠿</span>
                  <RsIcon :name="sourceIconOf(mod)" :size="14" :title="sourceLabelOf(mod)" />
              <span class="w-7 text-right font-mono text-text-subtle tabular-nums">{{ positionOf(mod.packageId) }}</span>
              <span class="min-w-0 flex-1 truncate font-semibold" :class="severityOf(mod) === 'error' ? 'text-accent-danger' : ''">{{ aliasOf(mod) }}</span>
              <span
                v-if="lpBadgeOf(mod.packageId)"
                class="flex max-w-[9rem] shrink-0 items-center gap-0.5 rounded bg-accent-primary/15 px-1 text-[0.55rem] font-bold text-accent-primary"
                :title="lpBadgeTitle(mod.packageId)"
              ><AppIcon name="languages" :size="9" /><span class="min-w-0 truncate">{{ lpBadgeOf(mod.packageId) }}</span></span>
              <span
                v-if="mpBadgeOf(mod.packageId)"
                class="shrink-0 rounded px-1 text-[0.55rem] font-bold"
                :class="mpBadgeOf(mod.packageId).badge_class"
                :title="mpBadgeTitle(mod.packageId)"
              >MP</span>
              <span
                v-if="aiTouched.has(mod.packageId)"
                class="shrink-0 rounded bg-accent-primary/20 px-1 text-[0.6rem] font-bold text-accent-primary"
                :title="t('sortingPage.aiDraft')"
              >AI</span>
              <span
                v-if="interlockOf(mod.packageId)"
                class="shrink-0 rounded bg-accent-cool/15 px-1 text-[0.55rem] font-bold text-accent-cool"
                :title="interlockTitle(mod.packageId)"
              >{{ t('sortingPage.chain') }}</span>
              <span
                v-if="severityOf(mod)"
                class="flex h-4 w-4 shrink-0 items-center justify-center"
                :title="issueTooltip(mod)"
              >
                  <RsIcon :name="severityOf(mod) === 'error' ? 'error' : 'warning'" :size="13" />
              </span>
                </div>
              </template>
            </VirtualDragList>
            <p v-if="!filtered.length && !isEmpty" class="p-4 text-center text-xs text-text-subtle">
              {{ query || sourceFilter !== 'all' || filter !== 'all'
                ? t('sortingPage.noMatchFor', { query: query || t('sortingPage.currentFilter') })
                : t('sortingPage.noMatch') }}
            </p>
          </template>
        </div>
      </section>

      <!-- 最右：侧栏（标签 + 操作按钮组） -->
      <section v-if="ui.sortCols.sidebar" ref="sidebarPane" class="flex min-h-0 w-72 shrink-0 flex-col rounded-md border border-border-base bg-bg-surface">
        <!-- 页签紧凑排布:英文标签较长,缩小字号/内边距保证 5 个一行放下(依赖 w-72) -->
        <div class="flex flex-nowrap gap-0.5 border-b border-border-base p-1 [&>button]:min-w-0 [&>button]:flex-1 [&>button]:truncate [&>button]:px-0.5 [&>button]:text-[0.6rem]">
          <TabButton
            v-for="tab in tabs"
            :key="tab.id"
            :active="ui.sidebarTab === tab.id"
            :data-tour="tab.tour"
            @click="ui.sidebarTab = tab.id"
          >
            {{ tab.label }}
          </TabButton>
        </div>
        <div class="flex-1 overflow-y-auto p-2 text-xs text-text-subtle">
          <!-- 临时：仅本次会话启用，下次启动 RimForge 自动移除 -->
          <template v-if="ui.sidebarTab === 'temp'">
            <p class="mb-2 text-[0.6rem] leading-4">
              {{ t('sortingPage.tempDesc') }}
            </p>
            <p v-if="!tempMods.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
              {{ t('sortingPage.tempEmpty') }}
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
                :title="t('sortingPage.cancelTemp')"
                @click="modStore.toggleTemp(mod.packageId)"
              >{{ t('sortingPage.cancel') }}</button>
            </div>
          </template>

          <!-- 分组：把当前启用列表存为可复用方案 -->
          <template v-else-if="ui.sidebarTab === 'group'">
            <div class="mb-1 flex items-center gap-1 text-[0.6rem] text-text-subtle">
              <span class="min-w-0 flex-1">{{ t('sortingPage.groupDesc') }}</span>
              <GuideLink tutorial="groups" />
            </div>
            <div class="mb-2 flex gap-1">
              <input
                v-model="groupName"
                type="text"
                :placeholder="t('sortingPage.groupName')"
                class="min-w-0 flex-1 rounded-md border border-border-base bg-bg-inset px-2 py-1 text-xs text-text-main outline-none focus:border-accent-primary/60"
                @keyup.enter="saveGroup"
              />
              <button
                type="button"
                data-tour="sorting-group-save"
                class="flex shrink-0 items-center gap-1 rounded-md bg-bg-inset px-2 py-1 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="modStore.isScanning"
                :title="modStore.isScanning ? t('sortingPage.scanning') : t('sortingPage.saveGroup')"
                @click="saveGroup"
              ><AppIcon name="save" :size="12" />{{ t('sortingPage.saveCurrent') }}</button>
            </div>
            <div data-tour="sorting-group-list">
              <p v-if="!modStore.groups.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
                {{ t('sortingPage.noGroups', { count: activeCount }) }}
              </p>
              <div
                v-for="group in modStore.groups"
                :key="group.id"
                class="mb-1 rounded-md border border-border-base bg-bg-muted px-2 py-1.5"
              >
                <div class="flex items-center gap-1">
                  <span class="min-w-0 flex-1 truncate font-semibold text-text-dim">{{ group.name }}</span>
                  <span class="text-[0.6rem]">{{ t('sortingPage.countItems', { count: group.count }) }}</span>
                </div>
                <div class="mt-1 flex gap-1">
                  <button
                    type="button"
                    class="flex items-center gap-1 rounded bg-accent-primary/90 px-2 py-0.5 text-[0.6rem] font-bold text-on-accent-primary hover:bg-accent-primary disabled:cursor-not-allowed disabled:opacity-50"
                    :disabled="modStore.isScanning"
                    :title="t('sortingPage.applyGroup')"
                    @click="modStore.applyGroup(group.id)"
                  ><AppIcon name="check" :size="10" />{{ t('sortingPage.apply') }}</button>
                  <button
                    type="button"
                    class="flex items-center gap-1 rounded bg-bg-inset px-2 py-0.5 text-[0.6rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                    :title="t('sortingPage.compareGroup')"
                    @click="compareWith({ kind: 'group', title: group.name, ids: group.ids })"
                  ><AppIcon name="columns" :size="10" />{{ t('sortingPage.compare') }}</button>
                  <button
                    type="button"
                    class="flex items-center rounded px-1.5 py-0.5 text-text-subtle hover:bg-bg-hover hover:text-accent-danger"
                    :title="t('sortingPage.deleteGroup')"
                    @click="modStore.deleteGroup(group.id)"
                  ><AppIcon name="trash" :size="11" /></button>
                </div>
              </div>
            </div>
          </template>

          <!-- 联锁：整组移动 -->
          <template v-else-if="ui.sidebarTab === 'interlock'">
            <p class="mb-2 text-[0.6rem] leading-4">
              {{ t('sortingPage.interlockDesc') }}
              <GuideLink tutorial="interlocks" class="ml-1" />
            </p>
            <p v-if="!modStore.interlocks.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
              {{ t('sortingPage.interlockEmpty') }}
            </p>
            <div
              v-for="item in modStore.interlocks"
              :key="item.id"
              class="mb-1 rounded-md border border-border-base bg-bg-muted px-2 py-1.5"
            >
              <div class="flex items-center gap-1">
                <span class="min-w-0 flex-1 truncate font-semibold text-text-dim">
                  {{ item.name }} · {{ t('sortingPage.countItems', { count: item.count }) }}
                  <span v-if="item.missing?.length" class="text-accent-danger">{{ t('sortingPage.missingCount', { count: item.missing.length }) }}</span>
                  <span v-if="item.replaced?.length" class="text-accent-warn">{{ t('sortingPage.replacedCount', { count: item.replaced.length }) }}</span>
                </span>
                <button
                  v-if="item.replaced?.length"
                  type="button"
                  class="rounded px-1.5 py-0.5 text-[0.6rem] text-accent-warn hover:bg-bg-hover"
                  :title="t('sortingPage.confirmReplaceTitle')"
                  @click="modStore.acceptInterlockSources(item.id)"
                >{{ t('sortingPage.confirmReplace') }}</button>
                <button
                  v-if="item.missing?.length"
                  type="button"
                  class="rounded px-1.5 py-0.5 text-[0.6rem] text-accent-warn hover:bg-bg-hover"
                  :title="t('sortingPage.pruneTitle2')"
                  @click="modStore.pruneInterlock(item.id)"
                >{{ t('sortingPage.prune') }}</button>
                <button
                  type="button"
                  class="rounded px-1.5 py-0.5 text-[0.6rem] text-accent-danger hover:bg-bg-hover"
                  :title="t('sortingPage.deleteInterlock')"
                  @click="modStore.deleteInterlock(item.id)"
                >{{ t('sortingPage.remove') }}</button>
              </div>
              <p class="mt-0.5 break-words text-[0.6rem] leading-4 text-text-subtle">
                <template v-for="(pid, index) in item.chain" :key="pid">
                  <span v-if="index" class="text-text-disabled"> → </span>
                  <span
                    :class="interlockMemberState(item, pid) === 'missing'
                      ? 'text-accent-danger line-through'
                      : interlockMemberState(item, pid) === 'replaced'
                        ? 'text-accent-warn underline decoration-dotted'
                        : ''"
                    :title="interlockMemberTitle(item, pid)"
                  >{{ modStore.modNameMap[pid] || pid }}</span>
                </template>
              </p>
            </div>
          </template>

          <template v-else-if="ui.sidebarTab === 'rules'">
            <!-- 规则随模组走(RimSort 语义)+ RimCrow ModRuleEditor 能力;独立规则页已并入此页签 -->
            <div class="mb-1 flex items-center gap-1">
              <span class="min-w-0 flex-1 truncate text-[0.6rem] text-text-subtle">{{ t('sortingPage.ruleMerge') }}</span>
              <GuideLink tutorial="conflicts" :title="t('sortingPage.ruleGuide')" />
            </div>
            <template v-if="selectedMod">
              <div class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('sortingPage.activeRules', { count: modRules.length }) }}</div>
              <div class="mb-2 max-h-56 overflow-auto rounded-md border border-border-base">
                <div v-for="(rule, index) in modRules" :key="index" class="border-b border-border-base/40 px-2 py-1 text-[0.65rem]">
                  <div class="flex items-center gap-1.5">
                    <span class="rounded px-1" :class="ruleTypeClass(rule.type)">{{ rule.type }}</span>
                    <span class="min-w-0 flex-1 truncate text-text-dim" :title="`packageId：${rule.owner}`">{{ modLabelOf(rule.owner) }}</span>
                    <span class="text-text-subtle">→</span>
                    <span class="min-w-0 flex-1 truncate text-text-subtle" :title="`packageId：${rule.target}`">{{ modLabelOf(rule.target) }}</span>
                  </div>
                  <div class="mt-0.5 flex items-center gap-1">
                    <span class="rounded bg-bg-active px-1 text-[0.55rem] text-text-subtle" :title="ruleOriginTitle(rule.origin)">{{ rule.origin }}</span>
                    <span v-if="rule.reason || rule.comment" class="min-w-0 flex-1 truncate text-[0.55rem] text-text-subtle" :title="rule.reason || rule.comment">{{ rule.reason || rule.comment }}</span>
                    <button
                      v-if="rule.origin === 'user'"
                      type="button"
                      class="shrink-0 rounded px-1 text-accent-danger hover:bg-bg-hover hover:underline"
                      :title="t('sortingPage.delRule')"
                      @click="modStore.removeUserRule(rule.owner, rule.type, rule.target)"
                    >{{ t('sortingPage.del') }}</button>
                  </div>
                </div>
                <p v-if="!modRules.length" class="p-2 text-center text-[0.65rem] text-text-subtle">{{ t('sortingPage.noRules') }}</p>
              </div>
              <div class="rounded-md border border-border-base bg-bg-muted p-2">
                <div class="mb-1 text-[0.65rem] font-bold text-text-subtle">{{ t('sortingPage.addRuleFor', { name: aliasOf(selectedMod) }) }}</div>
                <select v-model="ruleForm.type" class="mb-1 w-full rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem]">
                  <option value="loadAfter">{{ t('sortingPage.loadAfterOpt') }}</option>
                  <option value="loadBefore">{{ t('sortingPage.loadBeforeOpt') }}</option>
                  <option value="incompatibleWith">{{ t('sortingPage.incompatOpt') }}</option>
                </select>
                <div ref="ruleTargetBox" class="relative mb-1">
                  <input
                    v-model="ruleForm.target"
                    type="text"
                    :placeholder="t('sortingPage.searchTarget')"
                    class="w-full rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem]"
                    autocomplete="off"
                    @focus="openRuleTargetOptions"
                    @input="onRuleTargetInput"
                    @keydown.down.prevent="moveRuleTargetCursor(1)"
                    @keydown.up.prevent="moveRuleTargetCursor(-1)"
                    @keydown.enter.prevent="onRuleTargetEnter"
                    @keydown.esc.prevent="closeRuleTargetOptions"
                  />
                  <!-- 规则目标选择器：原生 datalist 只能按 packageId 匹配，这里按名称 + ID 双匹配 -->
                  <div
                    v-if="ruleTargetOpen"
                    class="absolute bottom-full left-0 z-30 mb-1 max-h-56 w-full overflow-y-auto rounded-md border border-border-base bg-bg-elevated py-0.5 shadow-xl"
                  >
                    <button
                      v-for="(option, index) in ruleTargetOptions"
                      :key="option.pid"
                      type="button"
                      data-rule-target-option
                      class="block w-full px-1.5 py-1 text-left hover:bg-bg-hover"
                      :class="index === ruleTargetCursor ? 'bg-bg-active' : ''"
                      :title="`${option.label} · packageId：${option.pid}`"
                      @mousedown.prevent="pickRuleTarget(option)"
                      @mouseenter="ruleTargetCursor = index; ruleTargetNavigated = true"
                    >
                      <span class="flex items-center gap-1 text-[0.62rem] text-text-dim">
                        <span class="min-w-0 flex-1 truncate">{{ option.label }}</span>
                        <span v-if="!option.active" class="shrink-0 rounded bg-bg-inset px-1 text-[0.52rem] text-text-subtle">{{ t('sortingPage.inactive') }}</span>
                      </span>
                      <span class="block truncate font-mono text-[0.52rem] text-text-subtle">{{ option.pid }}</span>
                    </button>
                    <p v-if="!ruleTargetOptions.length" class="px-1.5 py-1 text-[0.6rem] leading-4 text-text-subtle">{{ t('sortingPage.noTarget') }}</p>
                  </div>
                </div>
                <p v-if="ruleForm.target && !ruleTargetMatch" class="mb-1 text-[0.55rem] leading-4 text-accent-warn">{{ t('sortingPage.notInstalled') }}</p>
                <p v-else-if="ruleTargetMatch" class="mb-1 truncate text-[0.55rem] leading-4 text-text-subtle" :title="ruleTargetMatch.pid">→ {{ ruleTargetMatch.label }}</p>
                <input v-model="ruleForm.comment" type="text" :placeholder="t('sortingPage.comment')" class="mb-1 w-full rounded border border-border-base bg-bg-inset px-1.5 py-1 text-[0.65rem]" />
                <button type="button" class="flex w-full items-center justify-center gap-1 rounded bg-accent-primary px-2 py-1 text-[0.65rem] font-bold text-on-accent-primary hover:bg-accent-primary/90" @click="addModRule"><AppIcon name="plus" :size="11" />{{ t('sortingPage.addRule') }}</button>
                <p class="mt-1 text-[0.6rem] leading-4 text-text-subtle">{{ t('sortingPage.userRuleHint') }}</p>
              </div>
            </template>
            <p v-else class="text-[0.65rem] text-text-subtle">{{ t('sortingPage.ruleEmpty') }}</p>
            <div class="mt-2 flex items-center gap-1 rounded-md border border-border-base bg-bg-muted px-2 py-1.5 text-[0.6rem]">
              <span class="min-w-0 flex-1 truncate text-text-subtle">{{ rulesDbSummary }}</span>
              <button type="button" class="flex shrink-0 items-center gap-0.5 rounded bg-bg-active px-1.5 py-0.5 font-bold text-text-dim hover:bg-bg-hover hover:text-text-main" @click="updateRulesDb"><AppIcon name="download" :size="10" />{{ rulesDbInfo?.installed ? t('sortingPage.update') : t('sortingPage.download') }}</button>
            </div>
            <div v-if="ruleConflicts.length" data-tour="rules-conflicts" :data-explanation="t('规则冲突面板:两层规则互相矛盾时列在这里;点「刷新」重算')" class="mt-2 rounded-md border border-accent-danger/30 bg-accent-danger/5 p-2 text-[0.6rem]">
              <div class="mb-1 flex items-center gap-1">
                <span class="font-bold text-accent-danger">{{ t('sortingPage.ruleConflicts', { count: ruleConflicts.length }) }}</span>
                <button class="ml-auto rounded bg-bg-muted p-0.5 hover:bg-bg-hover" :title="t('sortingPage.recalc')" @click="modStore.loadRuleConflicts()"><AppIcon name="refresh" :size="10" /></button>
              </div>
              <div v-for="conflict in ruleConflicts" :key="conflict.id" class="mb-1">
                <span class="rounded bg-accent-danger/15 px-1 font-bold">{{ conflict.type }}</span>
                <span class="ml-1 text-text-dim">{{ conflict.message }}</span>
              </div>
            </div>
          </template>
          <!-- 备份：快照列表（快照的家,独立页已取消），可直接恢复 -->
          <template v-else>
            <div class="mb-2 flex items-center gap-1">
              <span class="text-[0.65rem] font-bold text-text-subtle">{{ t('sortingPage.recentSnapshots') }}</span>
              <GuideLink tutorial="backup" :title="t('sortingPage.saveGuide')" />
              <button
                type="button"
                class="ml-auto flex items-center rounded p-0.5 text-text-subtle hover:bg-bg-hover hover:text-text-main"
                :title="t('sortingPage.refreshSnapshots')"
                @click="modStore.loadSnapshots()"
              ><AppIcon name="refresh" :size="11" /></button>
            </div>
            <div data-tour="sorting-backup-list">
              <p v-if="!modStore.snapshots.length" class="rounded-md border border-dashed border-border-base px-2 py-3 text-center text-[0.65rem]">
                {{ t('sortingPage.noSnapshots') }}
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
                    class="flex shrink-0 items-center gap-1 rounded px-1 text-[0.6rem] text-text-subtle hover:bg-bg-hover hover:text-text-main"
                    :title="t('sortingPage.compareSnapshot')"
                    @click="compareWith({ kind: 'snapshot', title: t('sortingPage.snapshotTitle', { time: formatTime(snapshot.created_at) }), ids: snapshot.active_ids })"
                  ><AppIcon name="columns" :size="10" />{{ t('sortingPage.compare') }}</button>
                  <button
                    type="button"
                    class="flex shrink-0 items-center gap-1 rounded px-1 text-[0.6rem] font-bold text-accent-cool hover:bg-bg-hover"
                    :title="t('sortingPage.restoreTitle')"
                    @click="confirmRestoreSnapshot(snapshot.snapshot_id)"
                  ><AppIcon name="history" :size="10" />{{ t('sortingPage.restore') }}</button>
                </div>
              </div>
              <button
                v-if="modStore.snapshots.length > 8 || backupShowAll"
                type="button"
                class="mt-1 w-full rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
                @click="backupShowAll = !backupShowAll"
              >{{ backupShowAll ? t('sortingPage.collapse') : t('sortingPage.showAllCount', { count: modStore.snapshots.length }) }}</button>
            </div>
          </template>
        </div>

        <!-- 操作按钮组（RimCrow 布局：右侧栏底部） -->
        <div class="shrink-0 border-t border-border-base p-2">
          <div class="grid grid-cols-2 gap-1.5">
            <button
              type="button"
              :disabled="!modStore.isLive || modStore.isScanning"
              :title="modStore.isScanning ? t('sortingPage.scanning') : (modStore.isLive ? t('sortingPage.rescan') : t('sortingPage.scanDisabled'))"
              :class="modStore.isLive && !modStore.isScanning
                ? 'flex items-center justify-center gap-1 whitespace-nowrap rounded-md bg-bg-inset px-2 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main'
                : 'flex cursor-not-allowed items-center justify-center gap-1 whitespace-nowrap rounded-md bg-bg-muted px-2 py-1.5 text-xs font-bold text-text-disabled'"
              @click="modStore.rescan()"
            ><AppIcon name="refresh" :size="12" />{{ modStore.isScanning ? t('sortingPage.scanning') : t('sortingPage.scan') }}</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 whitespace-nowrap rounded-md bg-accent-primary/90 px-2 py-1.5 text-xs font-bold text-on-accent-primary hover:bg-accent-primary"
              @click="onAutoSort"
              data-tour="sorting-autosort"
              :data-explanation="t('自动排序:按规则 + tier 分层一键排;破环时 toast 会给出解释')"
            ><AppIcon name="sort" :size="12" />{{ t('sortingPage.autoSort') }}</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 whitespace-nowrap rounded-md bg-bg-muted px-2 py-1.5 text-xs font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              @click="modStore.resetOrder()"
            ><AppIcon name="undo" :size="12" />{{ t('sortingPage.reset') }}</button>
            <button
              type="button"
              data-tour="sorting-save-button"
              class="flex items-center justify-center gap-1 whitespace-nowrap rounded-md px-2 py-1.5 text-xs font-bold"
              :class="modStore.isDirty
                ? 'pulse-unsaved bg-accent-warn text-on-accent-warn hover:bg-accent-warn/90'
                : 'bg-accent-success text-on-accent-success hover:bg-accent-success/90'"
              :title="modStore.isDirty ? t('sortingPage.unsaved') : t('sortingPage.saveToConfig')"
              @click="onSave"
            ><AppIcon name="save" :size="12" />{{ modStore.isDirty ? t('sortingPage.saveDirty') : t('sortingPage.save') }}</button>
          </div>
          <div class="mt-1.5 grid grid-cols-2 gap-1.5">
            <!-- 只进不出:导入其他软件的排序(传输页折叠,docs/pages-spec.md §11) -->
            <button
              type="button"
              class="flex items-center justify-center gap-1 whitespace-nowrap rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              :title="t('sortingPage.importTitle')"
              @click="ui.importOpen = true"
            ><AppIcon name="download" :size="11" />{{ t('sortingPage.import') }}</button>
            <button
              type="button"
              class="flex items-center justify-center gap-1 whitespace-nowrap rounded-md bg-bg-inset px-2 py-1 text-[0.65rem] font-bold text-text-dim hover:bg-bg-hover hover:text-text-main"
              :title="t('sortingPage.copyTitle')"
              @click="onCopyOrder"
            ><AppIcon name="copy" :size="11" />{{ t('sortingPage.copyOrder') }}</button>
          </div>
          <div class="mt-1.5 flex flex-wrap items-center justify-center gap-x-1.5 gap-y-0.5">
            <span class="min-w-0 flex-1 text-center text-[0.6rem] leading-4 text-text-subtle">{{ t('sortingPage.saveSnapshot') }}</span>
            <GuideLink tutorial="sorting" class="shrink-0" :label="t('sortingPage.sortGuide')" />
            <button
              type="button"
              class="flex shrink-0 items-center gap-1 rounded px-1 text-[0.6rem] text-accent-cool underline"
              :title="t('sortingPage.viewChangesTitle')"
              @click="ui.diffBaseline = null; ui.diffOpen = true"
            ><AppIcon name="eye" :size="10" />{{ t('sortingPage.viewChanges') }}</button>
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
        @click="item.run(); closeCtx()"
      >{{ item.label }}</button>
    </div>

    </div>

    <ImageZoomViewer
      :open="previewZoomOpen && !!selectedPreview"
      :src="selectedPreview || ''"
      :title="selectedMod?.name || t('sortingPage.previewImage')"
      @close="previewZoomOpen = false"
    />

    <DependencyCheckDialog
      :open="depCheckOpen"
      :report="depReport"
      @update:open="depCheckOpen = $event"
      @apply="onDepApply"
      @skip="onDepSkip"
    />
  </div>
</template>

<script setup>
import { confirmRestoreSnapshot } from '../lib/snapshots'
import { useConfirmStore } from '../stores/confirm'
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch, inject } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { call } from '../lib/bridge'
import { nextSelection, selectAll, invertSelection, stepSelection } from '../lib/selection'
import { toast, toastAction, dismiss, toasts } from '../lib/toast'
import TabButton from '../components/TabButton.vue'
import PlanBanner from '../components/PlanBanner.vue'
import AliasDraftBanner from '../components/AliasDraftBanner.vue'
import DependencyCheckDialog from '../components/DependencyCheckDialog.vue'
import AppIcon from '../components/AppIcon.vue'
import GuideLink from '../components/GuideLink.vue'
import RsIcon from '../components/RsIcon.vue'
import VirtualDragList from '../components/VirtualDragList.vue'
import ImageZoomViewer from '../components/ImageZoomViewer.vue'

const ui = useUiStore()
const t = inject('t', (k) => k)
const modStore = useModStore()
const confirm = useConfirmStore()

// 「导入清单」浮层(传输页折叠的家)与备份页签「显示全部」
const backupShowAll = ref(false)

// AI 草稿行内 badge:changes[] 里所有 package_id 都标(不分 op 不分栏,拖拽热区不变)
const aiTouched = computed(() => modStore.planTouchedIds())
const detailAlternatives = ref([])

async function onCopyOrder() {
  // store.exportOrder 自行复制到剪贴板并提示;对外仅保留纯文本一种(只进不出)
  const res = await modStore.exportOrder('text')
  if (res?.error) toast.error(res.error.message)
}

const EXTERNAL_LABELS = {
  mods_config: 'ModsConfig.xml',
  mods: t('sortingPage.localModsDir'),
  workshop: t('sortingPage.workshopDir'),
}

// 目录级变化(本地 Mods / 工坊)意味着模组库本身变了:Steam 新下载、手动丢包、
// 删目录都只有重扫才能进库存;只重新载入工作区会拿旧扫描结果,横幅却消失,
// 新模组永远不出现。ModsConfig 变化才是纯启用清单变化,重新载入即可。
const LIBRARY_CHANGE_KEYS = new Set(['mods', 'workshop'])

const externalLabel = computed(() =>
  modStore.externalChanges.map((key) => EXTERNAL_LABELS[key] || key).join(' / ')
)

const externalNeedsRescan = computed(() =>
  modStore.externalChanges.some((key) => LIBRARY_CHANGE_KEYS.has(key))
)

const externalActionLabel = computed(() => (externalNeedsRescan.value ? t('sortingPage.rescan') : t('sortingPage.reload')))

// 外部变化提示走全局 toast 灵动岛(与成功/告警提示同一容器),不单独造岛。
// 用持久条目(message 带变化摘要)跟随 externalChanges 同步,避免多页重复弹。
let externalToastId = null
function publishExternalToast() {
  if (!modStore.externalChanges.length) {
    if (externalToastId) {
      dismiss(externalToastId)
      externalToastId = null
    }
    return
  }
  const message = t('sortingPage.externalChange', { what: externalLabel.value })
  const existing = externalToastId && toasts.find((item) => item.id === externalToastId)
  if (existing) {
    if (existing.message !== message) existing.message = message
    return
  }
  externalToastId = toastAction(
    message,
    {
      label: externalActionLabel.value,
      run: () => void reloadExternal(),
      // 点主体关闭 = 忽略,清掉哨兵;点动作(重扫/重载)或超时淘汰交给流程自己处理
      onDismiss: (_item, reason) => {
        externalToastId = null
        if (reason === 'manual') modStore.clearExternalChanges()
      },
    },
    Number.POSITIVE_INFINITY,
    'warning'
  )
}

async function reloadExternal() {
  // 动作按钮会先关掉 toast;若中途放弃(扫描中/用户取消/扫描失败),把提示重新弹出
  const republish = () => {
    if (modStore.externalChanges.length) publishExternalToast()
  }
  if (modStore.isScanning) return republish()
  if (modStore.isDirty) {
    const ok = await confirm.ask({
      title: t('sortingPage.externalConfirmTitle', { action: externalActionLabel.value }),
      message: t('sortingPage.externalConfirmMsg', { action: externalActionLabel.value }),
      confirmLabel: t('sortingPage.continueAnyway'),
      danger: true,
    })
    if (!ok) return republish()
  }
  if (externalNeedsRescan.value) {
    const res = await modStore.rescan()
    if (!res?.ok) return republish()
  } else {
    await modStore.loadWorkspace()
    await modStore.loadIssues()
  }
  await modStore.loadSnapshots()
  await modStore.loadInterlocks()
  modStore.clearExternalChanges()
}

const tabs = [
  { id: 'temp', label: t('sortingPage.temp') },
  { id: 'group', label: t('sortingPage.groups'), tour: 'sorting-group-tab' },
  { id: 'interlock', label: t('sortingPage.interlock'), tour: 'sorting-interlock-tab' },
  { id: 'rules', label: t('sortingPage.rules') },
  { id: 'backup', label: t('sortingPage.backup'), tour: 'sorting-backup-tab' },
]

const query = ref('')
const selectedId = ref(null)
const selectedIds = ref([])
const selectionAnchor = ref(null)
const selectionScope = ref(null)
const filter = ref('all')
const sourceFilter = ref('all')
const inactiveSourceFilter = ref('all')
const dragPid = ref(null)
const dragPids = ref([])
const dragFrom = ref(null)
function rowTitle(mod, hint = '') {
  const alias = modStore.userData?.[mod.packageId]?.alias?.trim()
  const base = `${alias ? `${alias}（${mod.name}）` : mod.name} · packageId：${mod.packageId}`
  return hint ? `${base} · ${hint}` : base
}

// RimSort 行语义：别名优先显示，用户颜色做左侧色条
function aliasOf(mod) {
  return modStore.displayOf(mod)
}

// RimSort 行首来源图标语义：工坊=Steam、核心/DLC=Ludeon 星标、本地=文件夹
// RimSort ModListIcons 资产语义(已获授权):工坊=Steam、核心/DLC=Ludeon、本地=文件夹
const SOURCE_ICONS = {
  workshop: { icon: 'steam', label: t('sortingPage.workshopMods') },
  core: { icon: 'ludeon', label: t('sortingPage.coreDlc') },
  local: { icon: 'local', label: t('sortingPage.localMods') },
}

function sourceMeta(mod) {
  return SOURCE_ICONS[mod.source] || { icon: 'local', label: mod.source || t('sortingPage.mod') }
}

// 来源短标签:详情头徽标 + 行来源图标 tooltip 同口径,workshop/core/local → 中文
const SOURCE_BADGE_LABELS = { workshop: t('sortingPage.workshop'), core: t('sortingPage.coreDlc'), local: t('sortingPage.local') }

function sourceLabelOf(mod) {
  return SOURCE_BADGE_LABELS[mod.source] || mod.source || t('sortingPage.mod')
}

function sourceIconOf(mod) {
  return sourceMeta(mod).icon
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
  const patch = item.has_patch ? t('sortingPage.hasPatch') : ''
  return t('sortingPage.mpCompat', { label: item.label, desc: item.description, source: item.source === 'official' ? t('sortingPage.officialTable') : item.source === 'xml_only' ? t('sortingPage.xmlOnly') : t('sortingPage.noOfficial'), patch })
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

// 语言码 → 原生显示名;labels 与 codes 平行,长度不符时退回码列表(旧载荷兼容)
function lpLabelList(pack) {
  const codes = (pack.languages || []).filter(Boolean)
  const labels = (pack.language_labels || []).filter(Boolean)
  return { codes, list: labels.length === codes.length ? labels : codes }
}

function lpBadgeOf(packageId) {
  const pack = lpMap.value[String(packageId || '').toLowerCase()]
  if (!pack) return ''
  const { codes, list } = lpLabelList(pack)
  if (!codes.length) return t('sortingPage.languagePack')
  if (codes.length <= 3) return list.join('/')
  const index = codes.findIndex((item) => /^zh/i.test(item))
  return t('sortingPage.langsMore', { first: list[index] || list[0], count: codes.length })
}

function lpBadgeTitle(packageId) {
  const pack = lpMap.value[String(packageId || '').toLowerCase()]
  if (!pack) return ''
  const owners = (pack.owners || [])
    .map((owner) => owner.name || owner.package_id)
    .join('、')
  const target = owners || t('sortingPage.unknownTarget')
  const { codes, list } = lpLabelList(pack)
  const pairs = codes.map((code, i) => (list[i] && list[i] !== code ? `${list[i]}(${code})` : code))
  const shown = pairs.length > 12
    ? t('sortingPage.langsMore', { first: pairs.slice(0, 12).join(', '), count: pairs.length })
    : pairs.join('、')
  return t('sortingPage.lpBadgeTitle', { target, confidence: pack.summary_confidence, langs: shown })
}

function stripeColor(mod) {
  return modStore.userData?.[mod.packageId]?.color || 'transparent'
}

// 可配置列（RimCrow visibleColumns 语义）：active 恒显
const colsOpen = ref(false)
const colOptions = [
  { id: 'details', label: t('sortingPage.modDetails') },
  { id: 'inactive', label: t('sortingPage.inactiveList') },
  { id: 'sidebar', label: t('sortingPage.sidebar') },
]

function positionOf(packageId) {
  return modStore.activeIds.indexOf(packageId) + 1
}

function interlockOf(packageId) {
  return modStore.interlocks.find((item) => item.chain.includes(packageId)) || null
}

function interlockMemberState(item, pid) {
  if (item.missing?.includes(pid)) return 'missing'
  if (item.replaced?.some((row) => row.package_id === pid)) return 'replaced'
  return 'ok'
}

function identityLabel(value) {
  if (value?.startsWith('workshop:')) return t('sortingPage.workshopId', { id: value.slice('workshop:'.length) })
  if (value?.startsWith('local:')) return t('sortingPage.localId', { id: value.slice('local:'.length) })
  return value || t('sortingPage.unknown')
}

function interlockMemberTitle(item, pid) {
  const row = item.replaced?.find((entry) => entry.package_id === pid)
  if (row) return t('sortingPage.sourceChanged', { from: identityLabel(row.from), to: identityLabel(row.to) })
  if (item.missing?.includes(pid)) return t('sortingPage.notInstalledLong')
  return ''
}

function interlockTitle(packageId) {
  const item = interlockOf(packageId)
  if (!item) return ''
  const names = item.chain
    .map((pid) => {
      const state = interlockMemberState(item, pid)
      const suffix = state === 'missing' ? t('sortingPage.inactiveSuffix') : state === 'replaced' ? t('sortingPage.replacedSuffix') : ''
      return `${modStore.modNameMap[pid] || pid}${suffix}`
    })
    .join(' → ')
  return t('sortingPage.interlockTitle', { name: item.name, names })
}

function chainForDrag(packageId, list = 'active') {
  if (isSelected(packageId) && selectionScope.value === list && selectedIds.value.length > 1) {
    const pool = list === 'active'
      ? modStore.activeIds
      : modStore.inactiveMods.map((mod) => mod.packageId)
    const wanted = new Set(selectedIds.value)
    if (list === 'active') {
      for (const id of selectedIds.value) {
        const item = interlockOf(id)
        if (item) for (const member of item.chain) wanted.add(member)
      }
    }
    return pool.filter((id) => wanted.has(id))
  }
  if (list === 'active') {
    const item = interlockOf(packageId)
    if (item) {
      const members = modStore.activeIds.filter((id) => item.chain.includes(id))
      if (members.length > 1) return members
    }
  }
  return [packageId]
}

const filterChips = [
  { value: 'all', label: t('sortingPage.allStatus'), icon: 'layers', active: 'bg-bg-active text-text-main' },
  { value: 'error', label: t('sortingPage.hasError'), rs: 'error', active: 'bg-accent-danger/15 text-accent-danger' },
  { value: 'warning', label: t('sortingPage.hasWarning'), rs: 'warning', active: 'bg-accent-warn/15 text-accent-warn' },
]

// RimSort 列头语义:筛选芯片图标化;rs = RimSort 原版资产(ModListIcons 语义,已获授权)
const sourceChips = [
  { value: 'all', label: t('sortingPage.allSources'), icon: 'layers' },
  { value: 'workshop', label: t('sortingPage.workshopMods'), rs: 'steam' },
  { value: 'local', label: t('sortingPage.localMods'), rs: 'local' },
  { value: 'core', label: t('sortingPage.coreDlc'), rs: 'ludeon' },
]

const ctx = reactive({ visible: false, x: 0, y: 0, packageId: '', list: 'active' })

const ctxItems = computed(() => {
  if (selectedCount.value > 1) {
    const items = []
    if (selectedActiveIds.value.length) {
      items.push({ label: t('sortingPage.disableSelected', { count: selectedActiveIds.value.length }), run: disableSelected })
    }
    if (selectedInactiveIds.value.length) {
      items.push({ label: t('sortingPage.enableSelected', { count: selectedInactiveIds.value.length }), run: enableSelected })
    }
    items.push({ label: t('sortingPage.copiedIds', { count: selectedCount.value.length }), run: copySelectedIds })
    items.push({ label: t('sortingPage.clearSelection'), run: clearSelection })
    return items
  }
  const pid = ctx.packageId
  const copyItem = {
    label: t('sortingPage.copyId'),
    run: async () => {
      try {
        await navigator.clipboard.writeText(pid)
        toast.success(t('sortingPage.copied', { name: pid }))
      } catch {
        toast.error(t('sortingPage.clipboardFail'))
      }
    },
  }
  // 右键直接开资源管理器:RimSort/RimCrow 都有,查 About.xml、贴图、日志时最常用
  const openFolderItem = {
    label: t('sortingPage.openFolder'),
    run: async () => {
      const mod = [...modStore.activeMods, ...modStore.inactiveMods].find(
        (item) => item.packageId === pid
      )
      if (!mod?.path) {
        toast.error(t('sortingPage.noFolder'))
        return
      }
      const res = await call('open_path', mod.path)
      if (res?.error) toast.error(res.error.message)
    },
  }
  if (ctx.list === 'inactive') {
    return [
      copyItem,
      openFolderItem,
      { label: t('sortingPage.enableAppend'), run: () => modStore.enableMod(pid) },
      { label: t('sortingPage.viewRules'), run: () => { ui.sidebarTab = 'rules' } },
    ]
  }
  return [
    copyItem,
    openFolderItem,
    { label: t('sortingPage.toTop'), run: () => moveMod(pid, -modStore.activeIds.length) },
    { label: t('sortingPage.moveUp'), run: () => moveMod(pid, -1) },
    { label: t('sortingPage.moveDown'), run: () => moveMod(pid, 1) },
    {
      label: modStore.tempIds.includes(pid) ? t('sortingPage.cancelTemp') : t('sortingPage.setTemp'),
      run: () => modStore.toggleTemp(pid),
    },
    ...(interlockOf(pid)
      ? [{ label: t('sortingPage.removeInterlock'), run: () => modStore.deleteInterlock(interlockOf(pid).id) }]
      : []),
    { label: t('sortingPage.viewRules'), run: () => { ui.sidebarTab = 'rules' } },
  ]
})

function openCtx(mod, event, list = 'active') {
  if (!isSelected(mod.packageId)) {
    selectedIds.value = [mod.packageId]
    selectionAnchor.value = mod.packageId
  }
  select(mod.packageId)
  ctx.packageId = mod.packageId
  ctx.list = list
  const menuWidth = 176
  const menuHeight = Math.min(56 + ctxItems.value.length * 30, 360)
  ctx.x = Math.min(event.clientX, window.innerWidth - menuWidth - 8)
  ctx.y = Math.min(event.clientY, window.innerHeight - menuHeight - 8)
  ctx.visible = true
}

function closeCtx() {
  ctx.visible = false
}

function moveMod(pid, offset) {
  const members = chainForDrag(pid, 'active')
  const ids = modStore.activeIds
  const memberSet = new Set(members)
  const positions = members.map((id) => ids.indexOf(id)).filter((index) => index >= 0)
  if (!positions.length) return
  const first = Math.min(...positions)
  const remaining = ids.filter((id) => !memberSet.has(id))
  const beforeIndex = ids.slice(0, first).filter((id) => !memberSet.has(id)).length
  const target = Math.min(Math.max(beforeIndex + offset, 0), remaining.length)
  const beforeId = target < remaining.length ? remaining[target] : null
  modStore.moveActiveManyBefore(members, beforeId)
}

onMounted(async () => {
  // 先等工作区数据落地:跨页定位信号必须等列表有数据/有高度后再消费,
  // 否则会在挂载首帧静默滚空。
  await modStore.loadWorkspace()
  modStore.loadIssues()
  modStore.loadSnapshots()
  void modStore.loadInterlocks()
  void modStore.loadCategories()
  void loadMultiplayerBadges()
  // 规则页签数据(原规则页迁入) + 深链支持 sidebarTab(教程冲突主题直达)
  modStore.loadUserRules()
  modStore.loadCommunityRulesDb()
  modStore.loadRuleConflicts()
  void loadRulesDbInfo()
  const pendingParams = ui.takePendingParams()
  if (pendingParams?.sidebarTab) ui.sidebarTab = pendingParams.sidebarTab
  void loadLanguagePacks()
  publishExternalToast()
  if (ui.pendingLocateMany?.length) {
    const ids = [...ui.pendingLocateMany]
    ui.pendingLocateMany = []
    await focusLocate(ids)
  } else if (ui.pendingLocate) {
    const pid = ui.pendingLocate
    ui.pendingLocate = null
    await revealMod(pid)
  } else if (ui.selectedModId && selectedId.value !== ui.selectedModId) {
    selectedId.value = ui.selectedModId
    void loadPreview(ui.selectedModId)
  }
  window.addEventListener('click', closeCtx)
  window.addEventListener('blur', closeCtx)
  window.addEventListener('keydown', onWindowKeydown)
  window.addEventListener('resize', clampListSplit)
  // 差异浮层(分组/快照对比)点行 → 选中该模组并滚动到它,左侧详情同步显示
  window.addEventListener('rimforge-inspect-mod', onInspectMod)
  document.addEventListener('mousedown', onDocumentMousedown)
  // 字体/面板显隐会改变 rem 宽度：用 ResizeObserver 在布局稳定后重新夹取比例，
  // 否则 150% 缩放 + 18px 字号会把启用列表顶出可视区。
  void nextTick(() => {
    clampListSplit()
    if (typeof ResizeObserver === 'undefined') return
    splitObserver = new ResizeObserver(() => clampListSplit())
    if (panesRow.value) splitObserver.observe(panesRow.value)
    if (inactivePane.value) splitObserver.observe(inactivePane.value)
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('click', closeCtx)
  window.removeEventListener('blur', closeCtx)
  window.removeEventListener('keydown', onWindowKeydown)
  window.removeEventListener('resize', clampListSplit)
  window.removeEventListener('rimforge-inspect-mod', onInspectMod)
  document.removeEventListener('mousedown', onDocumentMousedown)
  // 灵动岛是全局容器:离开排序页时收走自己那条,别挂到别的页上
  if (externalToastId) {
    const item = toasts.find((entry) => entry.id === externalToastId)
    if (item) {
      item.onDismiss = null // 卸载不再清哨兵,别的页还能重新弹
      dismiss(externalToastId)
    }
    externalToastId = null
  }
  if (splitObserver) {
    splitObserver.disconnect()
    splitObserver = null
  }
})

// 冲突定位:临时只显示选中的几条,让同方法冲突的双方同屏出现;「显示全部」清除
const focusIds = ref([])
const focusNames = computed(() =>
  focusIds.value.map((pid) => modStore.modNameMap[pid] || pid).join('、')
)

const filtered = computed(() => {
  const normalized = query.value.trim().toLowerCase()
  let list = modStore.activeMods
  if (focusIds.value.length) list = list.filter((mod) => focusIds.value.includes(mod.packageId))
  if (sourceFilter.value !== 'all') list = list.filter((mod) => mod.source === sourceFilter.value)
  // 状态筛选与角标/行图标同源(issues);errorCount/warningCount 是历史死字段,仅兜底
  if (filter.value === 'error') list = list.filter((mod) => hasSeverityIssue(mod, 'error'))
  else if (filter.value === 'warning') list = list.filter((mod) => hasSeverityIssue(mod, 'warning'))
  if (!normalized) return list
  return list.filter(
    (mod) => mod.packageId.toLowerCase().includes(normalized) || mod.name.toLowerCase().includes(normalized)
  )
})
const inactiveQuery = ref('')
const inactiveFiltered = computed(() => {
  let list = modStore.inactiveMods
  if (focusIds.value.length) list = list.filter((mod) => focusIds.value.includes(mod.packageId))
  if (inactiveSourceFilter.value !== 'all') list = list.filter((mod) => mod.source === inactiveSourceFilter.value)
  if (inactiveSortBy.value === 'mtime') {
    list = [...list].sort((a, b) => (a.updatedAt || 0) - (b.updatedAt || 0))
  }
  if (inactiveDesc.value) list = [...list].reverse()
  const normalized = inactiveQuery.value.trim().toLowerCase()
  if (!normalized) return list
  return list.filter(
    (mod) => mod.packageId.toLowerCase().includes(normalized) || mod.name.toLowerCase().includes(normalized)
  )
})
const filtersOpen = ref(true)
const inactiveFiltersOpen = ref(true)
// RimSort 列头语义:🔍 收合搜索框;🕐 按修改时间排序;降序切换作用于当前顺序
// 搜索框开合状态记忆在 localStorage(与 ui.js 的字体/密度持久化同惯例),默认开
const searchVisKey = { active: 'rimforge.sorting.search.active', inactive: 'rimforge.sorting.search.inactive' }
const searchVisiblePref = (key) => {
  try {
    return localStorage.getItem(key) !== '0'
  } catch {
    return true
  }
}
const activeSearchVisible = ref(searchVisiblePref(searchVisKey.active))
const inactiveSearchVisible = ref(searchVisiblePref(searchVisKey.inactive))
function toggleSearchVisible(which) {
  const target = which === 'active' ? activeSearchVisible : inactiveSearchVisible
  target.value = !target.value
  try {
    localStorage.setItem(searchVisKey[which], target.value ? '1' : '0')
  } catch {
    /* ignore */
  }
}
const inactiveSortBy = ref(null)
const inactiveDesc = ref(false)
const hasActiveFilter = computed(() => sourceFilter.value !== 'all' || filter.value !== 'all')
const inactiveHasFilter = computed(() => inactiveSourceFilter.value !== 'all')

// 两列表宽度：flex-grow 比例，拖动分隔条调整；双击恢复 50/50
const SPLIT_DEFAULT = 0.5
const MIN_PANE_WIDTH = 300
function storedListSplit() {
  try {
    const value = Number(localStorage.getItem('rimforge.sortSplit'))
    if (Number.isFinite(value) && value >= 0.28 && value <= 0.72) return value
  } catch {
    /* localStorage 不可用时用默认值 */
  }
  return SPLIT_DEFAULT
}
const listSplit = ref(storedListSplit())
const inactivePane = ref(null)
const panesRow = ref(null)
const sidebarPane = ref(null)
// 虚拟滚动列表的定位必须走 scrollToKey:未渲染的行不在 DOM 里,
// 旧 querySelector 只能滚到“已经在视口附近”的行。
const activeListRef = ref(null)
const inactiveListRef = ref(null)
let splitObserver = null

function splitBounds() {
  const row = panesRow.value
  const inactive = inactivePane.value
  if (!row || !inactive) return null
  const left = inactive.getBoundingClientRect().left
  const sidebarWidth = sidebarPane.value
    ? sidebarPane.value.getBoundingClientRect().width + 4
    : 0
  const right = row.getBoundingClientRect().right - sidebarWidth
  const total = right - left
  if (total <= 0) return null
  return { left, right, total }
}

function clampListSplit() {
  const bounds = splitBounds()
  if (!bounds || bounds.total < MIN_PANE_WIDTH * 2) return
  const minRatio = MIN_PANE_WIDTH / bounds.total
  const maxRatio = 1 - minRatio
  listSplit.value = Math.min(maxRatio, Math.max(minRatio, listSplit.value))
}

function saveListSplit() {
  try {
    localStorage.setItem('rimforge.sortSplit', listSplit.value.toFixed(3))
  } catch {
    /* ignore */
  }
}

function startListSplit(event) {
  const bounds = splitBounds()
  if (!bounds) return
  event.preventDefault()
  const { right, total } = bounds
  const minRatio = MIN_PANE_WIDTH / total
  const maxRatio = 1 - minRatio
  if (minRatio >= maxRatio) return
  document.body.style.cursor = 'col-resize'
  document.body.style.userSelect = 'none'
  const onMove = (moveEvent) => {
    const ratio = (right - moveEvent.clientX) / total
    listSplit.value = Math.min(maxRatio, Math.max(minRatio, ratio))
  }
  const onEnd = () => {
    window.removeEventListener('pointermove', onMove)
    window.removeEventListener('pointerup', onEnd)
    window.removeEventListener('pointercancel', onEnd)
    document.body.style.cursor = ''
    document.body.style.userSelect = ''
    saveListSplit()
  }
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onEnd)
  window.addEventListener('pointercancel', onEnd)
}

watch(
  () => [ui.sortCols.details, ui.sortCols.inactive, ui.sortCols.sidebar],
  () => void nextTick(clampListSplit)
)

function resetListSplit() {
  listSplit.value = SPLIT_DEFAULT
  saveListSplit()
}
const activeCount = computed(() => modStore.activeIds.length)
const isEmpty = computed(() => !modStore.activeMods.length && !modStore.inactiveMods.length)
const tempMods = computed(() =>
  modStore.activeMods.filter((mod) => modStore.tempIds.includes(mod.packageId))
)
const groupName = ref('')
async function saveGroup() {
  const name = groupName.value.trim()
  if (!name) {
    toast.info(t('sortingPage.needGroupName'))
    return
  }
  const res = await modStore.createGroup(name)
  if (res?.ok) groupName.value = ''
}

// 分组/快照页签的「对比」:把已存清单作为 DiffOverlay 基线打开,纯预览不动当前排序
function compareWith(baseline) {
  ui.diffBaseline = baseline
  ui.diffOpen = true
}

// 差异面板点行 → 左侧详情联动:选中 + 滚动到该行
function onInspectMod(event) {
  const pid = event.detail
  if (!pid) return
  void revealMod(pid)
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

// 该模组是否有指定级别的问题(error/warning);错误模组同时出现在两个筛选里,与角标计数口径一致
function hasSeverityIssue(mod, level) {
  if (issuesFor(mod.packageId).some((issue) => issue.severity === level)) return true
  return level === 'error' ? !!mod.errorCount : !!mod.warningCount
}

function issueTooltip(mod) {
  const issues = issuesFor(mod.packageId)
  const lines = issues.map((issue) => {
    const label = issue.severity === 'error' ? t('sortingPage.error') : issue.severity === 'warning' ? t('sortingPage.warning') : t('sortingPage.info')
    return `${label}：${issue.message}`
  })
  if (!lines.length) {
    if (mod.errorCount) lines.push(t('sortingPage.errorDetail', { count: mod.errorCount }))
    if (mod.warningCount) lines.push(t('sortingPage.warningDetail', { count: mod.warningCount }))
  }
  const actions = issues.flatMap((issue) => issue.suggested_actions || [])
  if (actions.length) lines.push(t('sortingPage.suggestDetail', { actions: actions.slice(0, 3).join('; ') }))
  if (lines.length) lines.push(t('sortingPage.clickFullDetail'))
  return lines.join('\n')
}

function select(packageId) {
  selectedId.value = packageId
  ui.selectedModId = packageId
  void loadPreview(packageId)
}

// ---- 多选（Shift 连选 / Ctrl 点选） ----
const selectedSet = computed(() => new Set(selectedIds.value))
const selectedCount = computed(() => selectedIds.value.length)
const selectedActiveIds = computed(() => modStore.activeIds.filter((id) => selectedSet.value.has(id)))
const selectedInactiveIds = computed(() =>
  modStore.inactiveMods.filter((mod) => selectedSet.value.has(mod.packageId)).map((mod) => mod.packageId)
)

function isSelected(packageId) {
  return selectedSet.value.has(packageId)
}

function visibleIds(list) {
  const source = list === 'active' ? filtered.value : inactiveFiltered.value
  return source.map((mod) => mod.packageId)
}

function onRowSelect(mod, list, event) {
  const pid = mod.packageId
  if (selectionScope.value && selectionScope.value !== list) {
    selectedIds.value = [pid]
    selectionAnchor.value = pid
    selectionScope.value = list
  } else {
    const result = nextSelection(selectedIds.value, visibleIds(list), pid, selectionAnchor.value, {
      shift: event.shiftKey,
      toggle: event.ctrlKey || event.metaKey,
    })
    selectedIds.value = result.ids
    selectionAnchor.value = result.anchor
    selectionScope.value = result.ids.length ? list : null
  }
  select(pid)
}

function clearSelection() {
  selectedIds.value = []
  selectionAnchor.value = null
  selectionScope.value = null
}

// 落盘/恢复快照后清空选择横幅:批量动作已经完成,「停用/启用所选」不再挂着
// 旧批次。保存按钮、Ctrl+S、命令面板都走 applySort → lastLoadedIds 必被替换;
// 保存失败时不替换引用,选择保留。
watch(
  () => modStore.lastLoadedIds,
  () => {
    // 只清批量选择条;单选通常是详情/外部定位的目标,清掉会让行高亮凭空消失
    if (selectedIds.value.length > 1) clearSelection()
  },
)

function currentListForKeys() {
  if (selectionScope.value) return selectionScope.value
  if (selectedId.value) {
    if (modStore.activeIds.includes(selectedId.value)) return 'active'
    if (modStore.inactiveMods.some((mod) => mod.packageId === selectedId.value)) return 'inactive'
  }
  return filtered.value.length ? 'active' : 'inactive'
}

function isTypingTarget(target) {
  const tag = target?.tagName
  return !!target?.isContentEditable || tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT'
}

async function scrollToRow(packageId) {
  const inActive = modStore.activeIds.includes(packageId)
  const inInactive = !inActive && modStore.inactiveMods.some((mod) => mod.packageId === packageId)
  // 跨页首帧虚拟列表的 ref/高度可能还没就绪:重试到目标行真的渲染出来,
  // 不能一次 scrollToKey 失败就静默停在列表顶部。
  for (let attempt = 0; attempt < 4; attempt++) {
    await nextTick()
    const list = inActive ? activeListRef.value : inInactive ? inactiveListRef.value : null
    if (list) {
      await list.refresh?.()
      await list.scrollToKey(packageId, { align: 'center' })
      await nextTick()
      const row = document.querySelector(`[data-pid="${CSS.escape(packageId)}"]`)
      if (row) {
        row.scrollIntoView({ block: 'nearest' })
        return
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 50 + attempt * 50))
  }
  document.querySelector(`[data-pid="${CSS.escape(packageId)}"]`)?.scrollIntoView({ block: 'nearest' })
}

// 外部定位(报错面板/Harmony 冲突/依赖跳转)与内部移动的区别:
// 目标可能被搜索框或状态筛掉,先在当前过滤结果里找;找不到就清过滤再滚。
async function revealMod(packageId) {
  // 单目标定位离开聚焦集合时先恢复全量列表,否则目标会被 focus 过滤掉
  if (focusIds.value.length && !focusIds.value.includes(packageId)) focusIds.value = []
  const inActive = modStore.activeIds.includes(packageId)
  const inInactive = !inActive && modStore.inactiveMods.some((mod) => mod.packageId === packageId)
  if (inActive) {
    if (!filtered.value.some((mod) => mod.packageId === packageId)) {
      query.value = ''
      filter.value = 'all'
      sourceFilter.value = 'all'
      await nextTick()
    }
  } else if (inInactive) {
    if (!inactiveFiltered.value.some((mod) => mod.packageId === packageId)) {
      inactiveQuery.value = ''
      inactiveSourceFilter.value = 'all'
      await nextTick()
    }
  }
  if (selectedId.value !== packageId) select(packageId)
  // select() 只点亮详情栏;行高亮走 isSelected(selectedIds),外部定位必须把
  // 选区也切到目标,否则用户只看到详情变了、列表里没有任何一条被选中。
  selectedIds.value = [packageId]
  selectionAnchor.value = packageId
  selectionScope.value = inActive ? 'active' : inInactive ? 'inactive' : null
  await scrollToRow(packageId)
}

// 多目标定位(Harmony 同方法冲突):把双方都框进列表,只显示这几条再选中,
// 否则两个模组在 200 项里各隔几十行,滚到一个永远看不到另一个。
async function focusLocate(packageIds) {
  const known = new Set([
    ...modStore.activeIds,
    ...modStore.inactiveMods.map((mod) => mod.packageId),
  ])
  const ids = [...new Set((packageIds || []).filter((pid) => known.has(pid)))]
  if (!ids.length) return
  focusIds.value = ids
  query.value = ''
  filter.value = 'all'
  sourceFilter.value = 'all'
  inactiveQuery.value = ''
  inactiveSourceFilter.value = 'all'
  const active = ids.filter((pid) => modStore.activeIds.includes(pid))
  selectedIds.value = ids
  selectionAnchor.value = ids[0]
  selectionScope.value = active.length ? 'active' : 'inactive'
  if (selectedId.value !== ids[0]) select(ids[0])
  await nextTick()
  await scrollToRow(ids[0])
}

function clearFocus() {
  focusIds.value = []
  clearSelection()
}

// 「在列表中定位」(报错面板/依赖跳转的 ui.locateMod):三路接应——
// 1) 同页(排序页已挂载):pendingLocate 变化 → 选中 + 滚动。只设 selectedModId
//    没人监听,排序页不重挂载时点击会无声落空
// 2) 跨页且列表已就绪:immediate 在挂载当拍消费,nextTick 后行已在 DOM
// 3) 跨页但数据未就绪:activeIds 换新数组(工作区载入)后再滚一次兜底
watch(
  () => ui.pendingLocate,
  async (pid) => {
    if (!pid) return
    // 同页定位撞上扫描/数据未就绪:先别消费,等 activeIds 换新数组的兜底接应
    if (modStore.isLive && !modStore.activeMods.length && !modStore.inactiveMods.length) return
    ui.pendingLocate = null // 一次性消费,防陈旧定位在后续刷新时乱滚
    await revealMod(pid)
  },
)
watch(
  () => ui.pendingLocateMany,
  async (ids) => {
    if (!ids?.length) return
    if (modStore.isLive && !modStore.activeMods.length && !modStore.inactiveMods.length) return
    const list = [...ids]
    ui.pendingLocateMany = []
    await focusLocate(list)
  },
)
watch(
  () => modStore.activeIds,
  async (ids) => {
    const many = ui.pendingLocateMany
    if (many?.length && ids.length) {
      ui.pendingLocateMany = []
      await focusLocate([...many])
      return
    }
    const pid = ui.pendingLocate
    if (!pid || !ids.length) return
    ui.pendingLocate = null
    await revealMod(pid)
  },
)

function disableSelected() {
  const ids = selectedActiveIds.value
  if (!ids.length) return
  modStore.disableMods(ids)
  clearSelection()
}

async function createInterlockFromSelection() {
  const ids = selectedActiveIds.value
  if (ids.length < 2) return
  const name = t('sortingPage.interlockName', { n: modStore.interlocks.length + 1 })
  await modStore.createInterlock(name, ids)
}

function enableSelected() {
  const ids = selectedInactiveIds.value
  if (!ids.length) return
  modStore.enableMods(ids)
  clearSelection()
}

// 回车切换前记录光标索引:取选中批次的列表首位(单选即焦点行;范围选择取起点,
// 移走整段后正好是「下一项」顶上来的位置)。
function cursorIndexBeforeToggle(scope) {
  const ids = visibleIds(scope)
  const candidates = scope === 'active' ? selectedActiveIds.value : selectedInactiveIds.value
  const index = candidates.length ? ids.indexOf(candidates[0]) : -1
  return Math.max(index, 0)
}

// 键盘回车切换后的选中接力:光标留在原列表的原索引位置,
// 继续回车切换下一个、或上下键移动,都从原地开始,不被拖到对面列表末尾。
function resumeSelectionAtCursor(scope, cursorIndex) {
  const ids = visibleIds(scope)
  if (!ids.length) {
    clearSelection()
    return
  }
  const nextId = ids[Math.min(cursorIndex, ids.length - 1)]
  selectedIds.value = [nextId]
  selectionAnchor.value = nextId
  selectionScope.value = scope
  select(nextId)
  void nextTick(() => scrollToRow(nextId))
}

async function copySelectedIds() {
  const text = selectedIds.value.join('\n')
  try {
    await navigator.clipboard.writeText(text)
    toast.success(t('sortingPage.copiedIds', { count: selectedIds.value.length }))
  } catch {
    toast.error(t('sortingPage.clipboardFail'))
  }
}

function onWindowKeydown(event) {
  if (event.key === 'Escape' && previewZoomOpen.value) {
    previewZoomOpen.value = false
    return
  }
  if (event.key === 'Escape' && selectedIds.value.length) {
    clearSelection()
    return
  }
  if (isTypingTarget(event.target)) return
  // 回车:把选中模组在启用/停用之间切换(与横幅「停用/启用所选」同语义;无选中不拦截,聚焦按钮的默认回车不受影响)
  // 切换后光标原地不动(原索引,下一个模组顶上来),模组本身落到对面列表末尾:
  // 按住回车逐个切换时,视线和位置都不跳。
  if (event.key === 'Enter' && !event.ctrlKey && !event.metaKey && !event.altKey) {
    if (selectionScope.value === 'active' && selectedActiveIds.value.length) {
      event.preventDefault()
      const cursor = cursorIndexBeforeToggle('active')
      disableSelected()
      resumeSelectionAtCursor('active', cursor)
      return
    }
    if (selectionScope.value === 'inactive' && selectedInactiveIds.value.length) {
      event.preventDefault()
      const cursor = cursorIndexBeforeToggle('inactive')
      enableSelected()
      resumeSelectionAtCursor('inactive', cursor)
      return
    }
    if (event.target === document.body) {
      toast.info(t('sortingPage.enterHint'))
    }
  }
  // Ctrl+Shift+I / Ctrl+Shift+A 这类组合留给人家的习惯(浏览器 DevTools 等),
  // 不触发反选/全选:Shift 不在判定内
  const withMod = (event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey
  const list = currentListForKeys()
  const ids = visibleIds(list)
  if (!ids.length) return
  if (withMod && event.key.toLowerCase() === 'a') {
    event.preventDefault()
    const result = selectAll(ids)
    selectedIds.value = result.ids
    selectionAnchor.value = result.anchor
    selectionScope.value = list
    if (result.anchor) select(result.anchor)
    return
  }
  if (withMod && event.key.toLowerCase() === 'i') {
    event.preventDefault()
    const result = invertSelection(selectedIds.value, ids)
    selectedIds.value = result.ids
    selectionAnchor.value = result.anchor
    selectionScope.value = result.ids.length ? list : null
    if (result.anchor) select(result.anchor)
    return
  }
  if (!withMod && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) {
    event.preventDefault()
    const result = stepSelection(
      ids,
      selectedId.value || selectionAnchor.value,
      event.key === 'ArrowDown' ? 1 : -1,
      { extend: event.shiftKey, anchorId: selectionAnchor.value, current: selectedIds.value }
    )
    if (!result) return
    selectedIds.value = result.ids
    selectionAnchor.value = result.anchor
    selectionScope.value = result.ids.length ? list : null
    select(result.focus)
    scrollToRow(result.focus)
  }
}

// 外部变化哨兵 → 全局 toast 灵动岛(同其他提示共用 AppToasts 容器)
watch(
  () => modStore.externalChanges,
  () => publishExternalToast(),
  { deep: true }
)
// 动作标签随变化类型改变(纯配置变化/目录变化),同步刷新已弹出的按钮文案
watch(externalActionLabel, (label) => {
  const item = externalToastId && toasts.find((entry) => entry.id === externalToastId)
  if (item && item.action) item.action.label = label
})

watch(
  [() => modStore.activeIds, () => modStore.inactiveMods],
  () => {
    const alive = new Set([
      ...modStore.activeIds,
      ...modStore.inactiveMods.map((mod) => mod.packageId),
    ])
    const next = selectedIds.value.filter((id) => alive.has(id))
    if (next.length !== selectedIds.value.length) selectedIds.value = next
    if (selectionAnchor.value && !alive.has(selectionAnchor.value)) selectionAnchor.value = null
    if (!selectedIds.value.length) {
      selectionAnchor.value = null
      selectionScope.value = null
    }
  }
)

// ---- 详情面板 ----
// ---- 规则页签(原规则页并入;RimSort 规则随模组走 + RimCrow 编辑器能力) ----
const rulesDbInfo = ref(null)
const rulesDbSummary = computed(() => {
  const info = rulesDbInfo.value
  if (!info) return t('sortingPage.rulesDbLoading')
  if (!info.installed) return t('sortingPage.rulesDbNotInstalled')
  const updated = info.updated_at ? new Date(info.updated_at * 1000).toLocaleDateString() : '—'
  return t('sortingPage.rulesDbStatus', { count: info.entry_count, fresh: info.stale ? t('sortingPage.stale') : t('sortingPage.fresh'), time: updated })
})
async function loadRulesDbInfo() {
  rulesDbInfo.value = await modStore.rulesDbStatus()
}
async function updateRulesDb() {
  const res = await modStore.rulesDbUpdate()
  if (res?.ok) {
    await loadRulesDbInfo()
    await modStore.loadCommunityRulesDb()
  }
}
const ruleConflicts = computed(() => modStore.ruleConflicts || [])
const ruleForm = reactive({ type: 'loadAfter', target: '', comment: '' })
// 规则目标选择器：启用 + 停用全部参与，按名称/别名/packageId 三路匹配
const ruleTargetBox = ref(null)
const ruleTargetOpen = ref(false)
const ruleTargetCursor = ref(0)
// 只有用户主动上下选过（方向键/悬停）时，回车才认同高亮项；否则按输入内容判断
const ruleTargetNavigated = ref(false)
const ruleTargetCatalog = computed(() => {
  const seen = new Set()
  const list = []
  for (const [pool, active] of [[modStore.activeMods, true], [modStore.inactiveMods, false]]) {
    for (const mod of pool) {
      if (!mod?.packageId || seen.has(mod.packageId)) continue
      seen.add(mod.packageId)
      list.push({ pid: mod.packageId, label: aliasOf(mod), active })
    }
  }
  return list
})
const ruleTargetOptions = computed(() => {
  const query = ruleForm.target.trim().toLowerCase()
  const items = []
  for (const option of ruleTargetCatalog.value) {
    const label = option.label.toLowerCase()
    const pid = option.pid.toLowerCase()
    if (query && !label.includes(query) && !pid.includes(query)) continue
    items.push({
      ...option,
      rank: !query ? 1 : pid === query ? 0 : label.startsWith(query) ? 1 : 2,
    })
  }
  items.sort(
    (a, b) =>
      a.rank - b.rank ||
      (a.active === b.active ? 0 : a.active ? -1 : 1) ||
      a.label.localeCompare(b.label, 'zh-Hans-CN')
  )
  return items.slice(0, 40)
})
const ruleTargetMatch = computed(() => {
  const query = ruleForm.target.trim().toLowerCase()
  if (!query) return null
  return ruleTargetCatalog.value.find((option) => option.pid.toLowerCase() === query) || null
})
function modLabelOf(packageId) {
  if (!packageId) return ''
  return modStore.modNameMap[packageId] || modStore.modNameMap[String(packageId).toLowerCase()] || packageId
}
function openRuleTargetOptions() {
  ruleTargetOpen.value = true
  ruleTargetCursor.value = 0
  ruleTargetNavigated.value = false
}
function onRuleTargetInput() {
  ruleTargetOpen.value = true
  ruleTargetCursor.value = 0
  ruleTargetNavigated.value = false
}
function closeRuleTargetOptions() {
  ruleTargetOpen.value = false
}
// 点选择器外部才收起：滚动条/列表内部点击不能把下拉关掉
function onDocumentMousedown(event) {
  if (!ruleTargetOpen.value) return
  if (ruleTargetBox.value?.contains(event.target)) return
  ruleTargetOpen.value = false
}
function moveRuleTargetCursor(step) {
  if (!ruleTargetOpen.value) {
    ruleTargetOpen.value = true
    return
  }
  const total = ruleTargetOptions.value.length
  if (!total) return
  ruleTargetNavigated.value = true
  ruleTargetCursor.value = (ruleTargetCursor.value + step + total) % total
  nextTick(() => {
    document.querySelectorAll('[data-rule-target-option]')[ruleTargetCursor.value]?.scrollIntoView({ block: 'nearest' })
  })
}
function pickRuleTarget(option) {
  ruleForm.target = option.pid
  closeRuleTargetOptions()
}
function onRuleTargetEnter() {
  const typed = ruleForm.target.trim()
  if (!typed) {
    addModRule()
    return
  }
  // 输入已是完整 packageId：直接提交，别被模糊匹配的高亮项截胡
  if (ruleTargetMatch.value) {
    addModRule()
    return
  }
  if (ruleTargetNavigated.value && ruleTargetOptions.value.length) {
    const index = Math.min(ruleTargetCursor.value, ruleTargetOptions.value.length - 1)
    pickRuleTarget(ruleTargetOptions.value[index])
    return
  }
  // 输入的是名称且唯一命中：自动落到对应 packageId
  const byLabel = ruleTargetCatalog.value.filter(
    (option) => option.label.toLowerCase() === typed.toLowerCase()
  )
  if (byLabel.length === 1 && ruleTargetOptions.value.length) {
    pickRuleTarget(byLabel[0])
    return
  }
  addModRule()
}
const modRules = computed(() => {
  const mod = selectedMod.value
  if (!mod) return []
  const list = []
  for (const target of mod.loadAfter || []) list.push({ type: 'loadAfter', owner: mod.packageId, target, origin: 'mod' })
  for (const target of mod.loadBefore || []) list.push({ type: 'loadBefore', owner: mod.packageId, target, origin: 'mod' })
  for (const target of mod.incompatibleWith || []) list.push({ type: 'incompatibleWith', owner: mod.packageId, target, origin: 'mod' })
  for (const target of mod.dependencies || []) {
    if (!(mod.loadAfter || []).includes(target)) list.push({ type: 'depends', owner: mod.packageId, target, origin: 'mod' })
  }
  for (const rule of modStore.userRules || []) {
    if (rule.owner === mod.packageId) {
      list.push({ type: rule.type, owner: rule.owner, target: rule.target, origin: 'user', reason: rule.reason, comment: rule.comment })
    } else if (rule.target === mod.packageId) {
      list.push({ type: rule.type + '⁻¹', owner: rule.target, target: rule.owner, origin: 'user', reason: rule.reason, comment: rule.comment })
    }
  }
  for (const rule of modStore.communityRules || []) {
    if (rule.owner === mod.packageId) list.push({ type: rule.type, owner: rule.owner, target: rule.target, origin: 'community', comment: rule.comment })
  }
  return list
})
async function addModRule() {
  if (!selectedMod.value) return
  let target = ruleForm.target.trim()
  if (!target) {
    toast.warning(t('sortingPage.targetEmpty'))
    return
  }
  if (!ruleTargetMatch.value) {
    // 直接输入名称也认：唯一同名 → 自动换成 packageId；重名就要求从列表里挑
    const byLabel = ruleTargetCatalog.value.filter(
      (option) => option.label.toLowerCase() === target.toLowerCase()
    )
    if (byLabel.length === 1) target = byLabel[0].pid
    else if (byLabel.length > 1) {
      toast.warning(t('sortingPage.dupNames'))
      return
    }
  }
  const res = await modStore.addUserRule(selectedMod.value.packageId, ruleForm.type, target, ruleForm.comment)
  if (res?.ok) {
    ruleForm.target = ''
    ruleForm.comment = ''
    closeRuleTargetOptions()
  }
}
function ruleTypeClass(type) {
  return {
    loadAfter: 'bg-accent-cool/15 text-accent-cool',
    loadBefore: 'bg-accent-primary/15 text-accent-primary',
    incompatibleWith: 'bg-accent-danger/15 text-accent-danger',
    depends: 'bg-bg-active text-text-dim',
  }[type] || 'bg-bg-active text-text-dim'
}
function ruleOriginTitle(origin) {
  return { mod: t('sortingPage.originMod'), user: t('sortingPage.originUser'), community: t('sortingPage.originCommunity') }[origin] || origin
}

const selectedMod = computed(() => {
  const pool = [...modStore.activeMods, ...modStore.inactiveMods]
  return pool.find((mod) => mod.packageId === selectedId.value) || null
})
const selectedPreview = ref('')
const previewLoading = ref(false)
const previewNote = ref('')
const previewZoomOpen = ref(false)
let previewRequest = 0
const selectedUserData = ref({})
const userDataNote = computed(() => selectedUserData.value.note || '')
const descriptionOpen = ref(false)
const selectedDescription = computed(() => plainDescription(selectedMod.value?.description))
function plainDescription(value) {
  return String(value || '')
    .replace(/<br\s*\/?>/gi, '\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    // 作者手写的字面 \n(不是真换行)很常见,先还原成换行再展示
    .replace(/\\r\\n|\\n|\\r/g, '\n')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}
const selectedCategory = computed(() =>
  selectedMod.value ? modStore.categories[selectedMod.value.packageId] : null
)
const selectedIssues = computed(() => {
  const pid = selectedMod.value?.packageId
  if (!pid) return []
  const key = pid.toLowerCase()
  return modStore.issues.filter((issue) =>
    (issue.mods || []).some((id) => String(id).toLowerCase() === key)
  )
})
const selectedDependencies = computed(() => selectedMod.value?.dependencies || [])
const dependencyPreview = computed(() =>
  selectedDependencies.value.slice(0, 10).map((pid) => ({
    pid,
    name: modStore.modNameMap[pid] || pid,
    status: depStatus(pid),
  }))
)
const loadAfterPreview = computed(() => (selectedMod.value?.loadAfter || []).slice(0, 6))
const loadBeforePreview = computed(() => (selectedMod.value?.loadBefore || []).slice(0, 6))
const incompatiblePreview = computed(() => (selectedMod.value?.incompatibleWith || []).slice(0, 6))

function missingDepLinks(issue) {
  const details = selectedMod.value?.dependencyDetails || {}
  const host = String(selectedMod.value?.packageId || '').toLowerCase()
  return (issue.mods || [])
    .filter((id) => String(id).toLowerCase() !== host)
    .map((id) => {
      const key = String(id).toLowerCase()
      const info = details[key] || {}
      return { id: key, name: info.name || modStore.modNameMap[key] || key, url: info.url || '' }
    })
}

function openDep(url) {
  if (url) void modStore.openExternal(url)
}

function severityLabel(issue) {
  // 软警告(Issue.soft):Waylith 1.7 兼容 1.6 模组,低强度展示
  if (issue.soft && issue.severity === 'warning') return t('sortingPage.softWarning')
  return { error: t('sortingPage.error'), warning: t('sortingPage.warning'), info: t('sortingPage.info') }[issue.severity] || issue.severity
}

function depStatus(packageId) {
  const key = String(packageId).toLowerCase()
  if (modStore.activeIds.some((id) => String(id).toLowerCase() === key)) return 'active'
  if (modStore.inactiveMods.some((mod) => String(mod.packageId).toLowerCase() === key)) return 'inactive'
  return 'missing'
}

function lookupName(packageId) {
  if (!packageId) return ''
  const key = String(packageId)
  return (
    modStore.nameDb[key] ||
    modStore.nameDb[key.toLowerCase()] ||
    modStore.modNameMap[key] ||
    modStore.modNameMap[key.toLowerCase()] ||
    ''
  )
}

function dependencyLabel(packageId) {
  return lookupName(packageId) || packageId
}

// 关系 chip 点击:已装模组 → 跳过去选中;未装模组 → 填个人译名(落到 mod_names_overlay)
async function onRelationChip(packageId) {
  const key = String(packageId || '')
  if (!key) return
  const activeId = modStore.activeIds.find((id) => String(id).toLowerCase() === key.toLowerCase())
  const inactive = modStore.inactiveMods.find((mod) => String(mod.packageId).toLowerCase() === key.toLowerCase())
  if (activeId || inactive) {
    await revealMod(activeId || inactive.packageId)
    return
  }
  const current = lookupName(key) === key ? '' : lookupName(key)
  const name = window.prompt(t('sortingPage.promptName', { id: key }), current)
  if (name === null) return
  const res = await call('mod_names_put', key, name.trim())
  if (res?.ok) {
    modStore.nameDb = { ...modStore.nameDb, [key]: name.trim() }
    toast.success(name.trim() ? t('sortingPage.nameSaved', { name: name.trim() }) : t('sortingPage.nameCleared'))
  } else {
    toast.error(t('sortingPage.nameFail'))
  }
}

function selectDependency(packageId) {
  const key = String(packageId).toLowerCase()
  const activeId = modStore.activeIds.find((id) => String(id).toLowerCase() === key)
  const inactive = modStore.inactiveMods.find((mod) => String(mod.packageId).toLowerCase() === key)
  if (!activeId && !inactive) {
    toast.info(t('sortingPage.depNotInstalled', { id: packageId }))
    return
  }
  const targetId = activeId || inactive.packageId
  void revealMod(targetId)
}

function formatSize(bytes) {
  const value = Number(bytes) || 0
  if (!value) return '—'
  if (value >= 1024 ** 3) return `${(value / 1024 ** 3).toFixed(1)} GB`
  if (value >= 1024 ** 2) return `${(value / 1024 ** 2).toFixed(1)} MB`
  return `${Math.round(value / 1024)} KB`
}

function formatDate(seconds) {
  if (!seconds) return '—'
  const date = new Date(Number(seconds) * 1000)
  return Number.isNaN(date.getTime()) ? '—' : date.toISOString().slice(0, 10)
}

function workshopUrlOf(mod) {
  return mod?.workshopId
    ? `https://steamcommunity.com/sharedfiles/filedetails/?id=${mod.workshopId}`
    : ''
}

async function loadPreview(packageId) {
  // 详情面板必须用原图：96px 列表缩略图拉到 280px 宽会明显发虚。
  const request = ++previewRequest
  selectedPreview.value = ''
  previewLoading.value = true
  previewNote.value = ''
  previewZoomOpen.value = false

  const res = await modStore.getModPreview(packageId)
  if (request !== previewRequest) return
  const url = res?.ok ? (res.data_url || '') : ''
  selectedPreview.value = url
  previewLoading.value = false
  previewNote.value = url ? '' : (res?.note || t('sortingPage.noPreview'))
  detailAlternatives.value = res?.alternatives || []

  const userData = await modStore.getUserData(packageId)
  if (request !== previewRequest) return
  selectedUserData.value = userData || {}
  descriptionOpen.value = false
  // 依赖/前后置/不兼容里常有未安装模组,用译名库补名,别只显示 packageId
  const related = [
    ...(selectedMod.value?.dependencies || []),
    ...(selectedMod.value?.loadAfter || []),
    ...(selectedMod.value?.loadBefore || []),
    ...(selectedMod.value?.incompatibleWith || []),
  ].filter((pid) => pid && !lookupName(pid))
  if (related.length) void modStore.nameForIds(related)
}

function openPreviewZoom() {
  if (selectedPreview.value) previewZoomOpen.value = true
}

function onPreviewError() {
  previewLoading.value = false
  selectedPreview.value = ''
  previewNote.value = t('sortingPage.previewFail')
}

// ---- VirtualDragList 拖拽对账层(移植自 RimCrow VDL) ----
// VDL 只负责虚拟化 + 拖拽管线(会话/预览/指示线/自动滚动);落点写回仍走
// 既有 store 语义(applyDrop → moveActiveManyBefore / enableMods / ...)。
// visualIndex = 指针所在半行位置 → 锚点行取「before」;列表末尾 → 「after」追加。
function vdlDragStart(list, event) {
  const pid = event.item?.packageId
  if (!pid) return
  dragPid.value = pid
  dragFrom.value = list
  dragPids.value = chainForDrag(pid, list)
}

function vdlDrop(list, event) {
  if (!dragPid.value) return
  const view = list === 'active' ? filtered.value : inactiveFiltered.value
  const anchorPid = event.visualIndex < view.length ? view[event.visualIndex]?.packageId : null
  applyDrop(list, anchorPid, anchorPid ? 'before' : 'after')
  endDrag()
}

// 拖拽会话收尾(VDL dragend / drop 后调用):不清会拖拽行一直保持 opacity-40,
// 且下次拖放会带着上次的 chain 一起移动。
function endDrag() {
  dragPid.value = null
  dragFrom.value = null
  dragPids.value = []
}

function dragMetaFor(list) {
  return (item) => {
    const chain = chainForDrag(item.packageId, list)
    return { dragCount: chain.length, dragLabel: aliasOf(item) }
  }
}
const activeDragMeta = dragMetaFor('active')
const inactiveDragMeta = dragMetaFor('inactive')

function beforeIdFor(list, targetPid, where) {
  const ids = list === 'active'
    ? modStore.activeIds
    : modStore.inactiveMods.map((mod) => mod.packageId)
  const moving = new Set(dragPids.value)
  let index = ids.indexOf(targetPid)
  if (index < 0) return null
  if (where === 'after') index += 1
  while (index < ids.length && moving.has(ids[index])) index += 1
  return index < ids.length ? ids[index] : null
}

// 跨区拖放完成后,被移动的行从选中集合剔除:切换已经完成,不再让横幅挂着
// 「停用/启用所选」的旧批次一路存活到保存之后。拖非选中行时不影响其他选中项。
function dropDeselect(pids) {
  const moved = new Set(pids)
  if (!selectedIds.value.some((id) => moved.has(id))) return
  selectedIds.value = selectedIds.value.filter((id) => !moved.has(id))
  if (selectionAnchor.value && moved.has(selectionAnchor.value)) {
    selectionAnchor.value = selectedIds.value[0] || null
  }
  if (!selectedIds.value.length) selectionScope.value = null
}

function applyDrop(list, targetPid, where) {
  const pid = dragPid.value
  const from = dragFrom.value
  if (!pid) return
  const pids = dragPids.value.length ? dragPids.value : [pid]
  if (list === 'active') {
    const beforeId = targetPid ? beforeIdFor('active', targetPid, where) : null
    if (from === 'active') {
      modStore.moveActiveManyBefore(pids, beforeId)
    } else {
      modStore.enableMods(pids, beforeId)
      dropDeselect(pids)
    }
    return
  }
  const beforeId = targetPid ? beforeIdFor('inactive', targetPid, where) : null
  if (from === 'active') {
    modStore.disableMods(pids, beforeId)
    dropDeselect(pids)
  } else {
    modStore.reorderInactiveManyBefore(pids, beforeId)
  }
}

// 自动排序前先补货检查(RimSort Dependency Manager 语义):缺硬依赖弹确认层,
// 补齐/跳过/取消;什么都不缺时静默直排,不加任何摩擦
const depCheckOpen = ref(false)
const depReport = ref(null)

async function onAutoSort() {
  const report = await modStore.checkMissingDependencies()
  if (report) {
    depReport.value = report
    depCheckOpen.value = true
    return
  }
  await runAutoSort()
}

async function runAutoSort() {
  await modStore.autoSort()
  await modStore.loadIssues()
}

async function onDepApply(selectedIds) {
  depCheckOpen.value = false
  if (selectedIds.length) modStore.enableMods(selectedIds)
  await runAutoSort()
}

async function onDepSkip() {
  depCheckOpen.value = false
  await runAutoSort()
}

async function onSave() {
  await modStore.applySort()
}

function formatTime(value) {
  if (!value) return '—'
  return String(value).replace('T', ' ').slice(0, 19)
}
</script>

<style scoped>
/* 多选操作条 = 顶部居中的灵动岛:不再占页面一行,选中时从页头下方滑入 */
.sel-island {
  transform: translateX(-50%);
}
.sel-island-enter-active,
.sel-island-leave-active {
  transition: opacity 150ms ease, transform 150ms ease;
}
.sel-island-enter-from,
.sel-island-leave-to {
  opacity: 0;
  transform: translate(-50%, -8px) scale(0.96);
}
</style>
