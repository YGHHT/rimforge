import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './styles/main.css'
import { createI18n } from './i18n/index.js'

const app = createApp(App)
const pinia = createPinia()
app.use(pinia)

// i18n 需在 pinia 之后初始化，以便读取 ui store 的 locale
import { useUiStore } from './stores/ui.js'
import { computed } from 'vue'

const ui = useUiStore(pinia)
const localeRef = computed(() => ui.locale)
const { t } = createI18n(localeRef)
app.provide('t', t)
app.config.globalProperties.$t = t

// 运行时 DOM 翻译:兜底未包 t() 的硬编码中文(零源码风险)
import { startDomTranslator, refreshDomTranslator } from './lib/domTranslator.js'
import { watch } from 'vue'
app.mount('#app')
startDomTranslator(localeRef)
watch(localeRef, (v) => refreshDomTranslator(v))
