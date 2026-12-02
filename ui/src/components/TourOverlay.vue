<template>
  <!-- 教程浮层:遮罩聚光 + 呼吸高亮框 + 底部说明卡(§14;MO2 Highlight/TutorialDescription 视觉) -->
  <div v-if="active" class="fixed inset-0 z-[60]" @click.self="onMaskClick">
    <!-- 遮罩 -->
    <div class="absolute inset-0 bg-black/30" @click="onMaskClick"></div>

    <!-- 高亮框:蓝 = 只看;绿 = 点它继续;呼吸动画 -->
    <div
      v-if="box"
      class="pointer-events-none absolute z-[61] rounded-lg border-[3px] border-black transition-all duration-200 tour-breathe"
      :style="boxStyle"
      :class="current.color === 'green' ? 'tour-green' : 'tour-blue'"
    ></div>

    <!-- 说明卡:底部居中,固定内宽,脉冲「下一步」 -->
    <div
      class="absolute bottom-24 left-1/2 z-[62] w-[420px] -translate-x-1/2 rounded-md border-[3px] border-black bg-[#707070]/95 p-4 text-white shadow-2xl tour-card"
    >
      <template v-if="isOriginStep">
        <p class="text-sm leading-5">{{ t(current.text) }}</p>
        <div class="mt-3 flex flex-wrap gap-1.5">
          <button
            v-for="option in originOptions"
            :key="option.value"
            type="button"
            class="rounded bg-black/40 px-2.5 py-1 text-xs font-bold hover:bg-black/60"
            @click="chooseOrigin(option.value)"
          >{{ option.label }}</button>
        </div>
        <button
          type="button"
          class="mt-2 text-[0.65rem] text-white/70 underline hover:text-white"
          @click="skip"
        >{{ t('跳过引导（以后可在引导页重播）') }}</button>
      </template>
      <template v-else>
        <p class="text-sm leading-5">{{ t(current.text) }}</p>
        <div class="mt-3 flex items-center gap-2">
          <div class="flex gap-1">
            <span
              v-for="(_, index) in progressDots"
              :key="index"
              class="h-1.5 w-1.5 rounded-full"
              :class="index === progressIndex ? 'bg-white' : 'bg-white/40'"
            ></span>
          </div>
          <span class="text-[0.65rem] text-white/70">{{ progressNumber }} / {{ progressTotal }}</span>
          <div class="ml-auto flex gap-1.5">
            <button
              v-if="ui.tutorial.step > 0 && !(ui.tutorial.name === 'firststeps' && ui.tutorial.step === 1)"
              type="button"
              class="rounded bg-black/40 px-2 py-0.5 text-xs hover:bg-black/60"
              @click="prev"
            >{{ t('上一步') }}</button>
            <button
              v-if="effectiveWait === 'click'"
              type="button"
              class="rounded bg-white/90 px-3 py-0.5 text-xs font-bold text-gray-900 hover:bg-white tour-next-pulse"
              @click="next"
            >{{ t('下一步') }}</button>
            <span v-if="effectiveWait === 'target'" class="self-center text-[0.6rem] text-white/70">{{ t('点高亮区域继续') }}</span>
            <span v-else-if="effectiveWait === 'event'" class="self-center text-[0.6rem] text-white/70">{{ t('完成操作后继续') }}</span>
            <button type="button" class="rounded bg-black/40 px-2 py-0.5 text-xs text-white/80 hover:bg-black/60" @click="skip">{{ t('跳过引导') }}</button>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
// TourOverlay(批次 K):挂在 App.vue 壳层(跨页接续要求);
// 三种等待 click/target/event;跨页步骤先 navigate 再判 target,找不到降级 click(§14 命门)。
import { inject, computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useUiStore } from '../stores/ui'
import { useModStore } from '../stores/mods'
import { TUTORIALS } from '../lib/tutorials'

// i18n:统一从 main.js 注入的 t 取词(中文串直译)
const t = inject('t', (k) => k)

const ui = useUiStore()
const modStore = useModStore()

const cleanupFns = ref([])
const box = ref(null)

// 高亮框跟随重测:首装场景下教程开跑时工作区还在异步加载数据,布局没稳定,
// 一次性 getBoundingClientRect 会把框钉在错位的位置;活动期间低频重测 +
// 滚动/resize 即时重测,框永远贴着目标。
let measureTimer = null
function startMeasureLoop() {
  stopMeasureLoop()
  measureTimer = setInterval(measure, 500)
}
function stopMeasureLoop() {
  if (measureTimer) {
    clearInterval(measureTimer)
    measureTimer = null
  }
}

const active = computed(() => ui.tutorial.status !== 'idle' && !!ui.tutorial.name)
const tutorial = computed(() => TUTORIALS[ui.tutorial.name] || null)
const steps = computed(() => tutorial.value?.steps || [])
const current = computed(() => steps.value[ui.tutorial.step] || {})
const isOriginStep = computed(() => ui.tutorial.name === 'firststeps' && ui.tutorial.step === 0)

// firststeps 的第 0 步只是「你从哪个工具来」的问路卡,不算正文步骤:
// 进度条只数第一步..第五步,否则正文写「第一步」时计数器却是 2/6,看着像只有两步。
const isFirstSteps = computed(() => ui.tutorial.name === 'firststeps')
const progressDots = computed(() => (isFirstSteps.value ? steps.value.slice(1) : steps.value))
const progressIndex = computed(() => (isFirstSteps.value ? ui.tutorial.step - 1 : ui.tutorial.step))
const progressTotal = computed(() => progressDots.value.length)
const progressNumber = computed(() => progressIndex.value + 1)

// target 步在目标不存在时会降级成 click(§14 兜底),按钮显隐必须看降级后的
// 实际等待方式;否则目标缺失的步骤既不亮绿框也不显示「下一步」,教程直接卡死。
const effectiveWait = ref('click')

const originOptions = [
  { value: 'rimsort', label: t('从 RimSort 来') },
  { value: 'rimcrow', label: t('从 RimCrow 来') },
  { value: 'bettermodsort', label: t('从 BetterModSort 来') },
  { value: 'newcomer', label: t('新手,第一次玩 RimWorld') },
]

const boxStyle = computed(() => {
  if (!box.value) return { display: 'none' }
  return {
    left: `${box.value.left - 4}px`,
    top: `${box.value.top - 4}px`,
    width: `${box.value.width + 8}px`,
    height: `${box.value.height + 8}px`,
  }
})

function cleanupWait() {
  for (const fn of cleanupFns.value) fn()
  cleanupFns.value = []
}

function findTarget(selector) {
  if (!selector) return null
  return document.querySelector(`[data-tour="${selector}"]`)
}

function measure() {
  const step = current.value
  if (ui.tutorial.step === 0 && ui.tutorial.name === 'firststeps') {
    box.value = null
    return
  }
  const element = step.target ? findTarget(step.target) : null
  if (!element) {
    box.value = null
    return
  }
  const rect = element.getBoundingClientRect()
  box.value = { left: rect.left, top: rect.top, width: rect.width, height: rect.height }
}

function armWait() {
  cleanupWait()
  const step = current.value
  const kind = step.wait || 'click'
  if (kind === 'target') {
    const element = step.target ? findTarget(step.target) : null
    if (element) {
      // 绿框 = 点它继续;capture 保证在页面处理前拿到
      const handler = (event) => {
        event.preventDefault()
        event.stopImmediatePropagation()
        cleanupWait()
        next()
      }
      element.addEventListener('click', handler, { capture: true, once: true })
      cleanupFns.value.push(() => element.removeEventListener('click', handler, { capture: true }))
      effectiveWait.value = 'target'
      return
    }
    // 降级兜底:target 不存在(如未接游戏)→ 退化为普通点击步,教程永不卡死
  }
  if (kind === 'event' && step.event) {
    const handler = () => {
      cleanupWait()
      next()
    }
    window.addEventListener(step.event, handler, { once: true })
    cleanupFns.value.push(() => window.removeEventListener(step.event, handler))
    effectiveWait.value = 'event'
    return
  }
  // click 等待:点说明卡「下一步」或遮罩
  effectiveWait.value = 'click'
  ui.setTutorialStatus('running')
}

function inBox(event) {
  const b = box.value
  if (!b) return false
  return (
    event.clientX >= b.left &&
    event.clientX <= b.left + b.width &&
    event.clientY >= b.top &&
    event.clientY <= b.top + b.height
  )
}

function onMaskClick(event) {
  if (isOriginStep.value) return
  if (effectiveWait.value === 'click') {
    next()
    return
  }
  // 遮罩盖在应用内容上方,高亮目标自己永远收不到 click;用坐标命中高亮框代替,
  // 否则 target 步骤(第二步就是)会变成死路,教程看着只有两步。
  if (effectiveWait.value === 'target' && inBox(event)) next()
}

async function enterStep() {
  const step = current.value
  // 切页/等待期间先把「下一步」收起来,避免旧步骤的按钮在 250ms 窗口里被连点跳步
  effectiveWait.value = 'waiting'
  // 跨页步骤:先 navigate,切页完成(DOM 就绪)后再判 target 存在性(§14 命门)
  if (step.navigate) {
    ui.navigate(step.navigate.page, step.navigate.params)
    await nextTick()
    await new Promise((resolve) => setTimeout(resolve, 250))
  }
  if (typeof step.action === 'function') {
    try {
      step.action({ ui, modStore })
    } catch {
      /* 教程副作用失败不阻塞步骤 */
    }
  }
  measure()
  await nextTick()
  measure()
  armWait()
}

function next() {
  if (ui.tutorial.step + 1 >= steps.value.length) {
    ui.finishTutorial('done')
    cleanupWait()
    return
  }
  ui.setTutorialStep(ui.tutorial.step + 1)
  void enterStep()
}

function prev() {
  if (ui.tutorial.step <= 0) return
  cleanupWait()
  ui.setTutorialStep(ui.tutorial.step - 1)
  void enterStep()
}

function skip() {
  cleanupWait()
  ui.finishTutorial('skipped')
}

function chooseOrigin(origin) {
  ui.setTutorialOrigin(origin)
  // origin 影响后续文案走向:老用户提示导入入口在新家
  next()
}

watch(
  () => [ui.tutorial.name, ui.tutorial.step, ui.tutorial.status],
  () => {
    if (active.value) void enterStep()
    else cleanupWait()
  },
  { immediate: true },
)

watch(active, (on) => (on ? startMeasureLoop() : stopMeasureLoop()), { immediate: true })

// 窗口尺寸/任意容器滚动变化时重算高亮框(capture 捕获内部滚动区)
window.addEventListener('resize', measure)
window.addEventListener('scroll', measure, { capture: true, passive: true })
onBeforeUnmount(() => {
  cleanupWait()
  stopMeasureLoop()
  window.removeEventListener('resize', measure)
  window.removeEventListener('scroll', measure, { capture: true })
})
</script>

<style scoped>
.tour-breathe {
  animation: tour-breathe 1.2s ease-in-out infinite alternate;
  /* 呼吸动画叠 9999px 聚光阴影会逐帧全屏重绘(首装低配机的"卡顿感"),图层隔离 */
  will-change: filter;
  contain: layout;
}
.tour-blue {
  border-color: #3b82f6;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.35);
}
.tour-green {
  border-color: #22c55e;
  box-shadow: 0 0 0 9999px rgba(0, 0, 0, 0.35);
}
@keyframes tour-breathe {
  from {
    filter: brightness(0.9);
  }
  to {
    filter: brightness(1.4);
  }
}
.tour-next-pulse {
  animation: tour-pulse 900ms ease-in-out infinite alternate;
}
@keyframes tour-pulse {
  from {
    opacity: 0.75;
  }
  to {
    opacity: 1;
  }
}
</style>
