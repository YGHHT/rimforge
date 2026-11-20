<template>
  <!-- 品牌类实心 logo(lucide 没有,保留本地 fill 路径) -->
  <svg
    v-if="brandPaths"
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    fill="currentColor"
    stroke="none"
    aria-hidden="true"
    :width="size"
    :height="size"
    class="shrink-0"
  >
    <path v-for="(d, i) in brandPaths" :key="i" :d="d" />
  </svg>
  <!-- lucide-vue-next(ISC):统一描边图标,继承文字色 -->
  <component
    :is="icon"
    v-else
    :size="typeof size === 'number' ? size : Number(size) || 15"
    :stroke-width="2"
    aria-hidden="true"
    class="shrink-0"
  />
</template>

<script setup>
import { computed } from 'vue'
import {
  Activity,
  ArrowDownWideNarrow,
  ArrowUpDown,
  Bot,
  Check,
  ChevronDown,
  ChevronRight,
  CircleAlert,
  CircleHelp,
  CircleX,
  Clock,
  Columns2,
  Compass,
  Command,
  Copy,
  Database,
  Download,
  ExternalLink,
  Eye,
  EyeOff,
  Filter,
  Folder,
  FolderOpen,
  History,
  Image as ImageIcon,
  Languages,
  Layers,
  LayoutGrid,
  Package,
  Pin,
  Play,
  Plus,
  Plug,
  Pencil,
  RotateCcw,
  RotateCw,
  Save,
  Scan,
  Search,
  Settings,
  Star,
  Scale,
  Trash2,
  TriangleAlert,
  Upload,
  Users,
  Wrench,
  X,
  Zap,
} from 'lucide-vue-next'

// RimForge 语义名 → lucide 组件;缺失名称兜底为 Package(原 box 兜底语义)
const ICONS = {
  grid: LayoutGrid,
  sort: ArrowDownWideNarrow,
  box: Package,
  scale: Scale,
  activity: Activity,
  refresh: RotateCw,
  plug: Plug,
  trash: Trash2,
  image: ImageIcon,
  arrows: ArrowUpDown,
  search: Search,
  database: Database,
  wrench: Wrench,
  settings: Settings,
  compass: Compass,
  bot: Bot,
  play: Play,
  help: CircleHelp,
  command: Command,
  chevron: ChevronDown,
  check: Check,
  x: X,
  alert: TriangleAlert,
  'alert-circle': CircleAlert,
  'x-circle': CircleX,
  copy: Copy,
  plus: Plus,
  folder: Folder,
  eye: Eye,
  'eye-off': EyeOff,
  clock: Clock,
  zap: Zap,
  pin: Pin,
  users: Users,
  save: Save,
  download: Download,
  upload: Upload,
  pencil: Pencil,
  filter: Filter,
  'external-link': ExternalLink,
  'chevron-right': ChevronRight,
  'folder-open': FolderOpen,
  history: History,
  undo: RotateCcw,
  columns: Columns2,
  scan: Scan,
  languages: Languages,
  layers: Layers,
  star: Star,
}

const FILL_ICONS = {
  // Steam 官方 logo 单色 fill 路径
  steam: ['M11.979 0C5.678 0 .511 4.86.022 11.037l6.432 2.658c.545-.371 1.203-.59 1.912-.59.063 0 .125.004.188.006l2.861-4.142V8.91c0-2.495 2.028-4.524 4.524-4.524 2.494 0 4.524 2.031 4.524 4.527s-2.03 4.525-4.524 4.525h-.105l-4.076 2.911c0 .052.004.105.004.159 0 1.875-1.515 3.396-3.39 3.396-1.635 0-3.016-1.173-3.331-2.727L.436 15.27C1.862 20.307 6.486 24 11.979 24c6.627 0 11.999-5.373 11.999-12S18.605 0 11.979 0zM7.54 18.21l-1.473-.61c.262.543.714.999 1.314 1.25 1.297.539 2.793-.076 3.332-1.375.263-.63.264-1.319.005-1.949s-.75-1.121-1.377-1.383c-.624-.26-1.29-.249-1.878-.03l1.523.63c.956.4 1.409 1.5 1.009 2.455-.397.957-1.497 1.41-2.454 1.012H7.54zm11.415-9.303c0-1.662-1.353-3.015-3.015-3.015-1.665 0-3.015 1.353-3.015 3.015 0 1.665 1.35 3.015 3.015 3.015 1.663 0 3.015-1.35 3.015-3.015zm-5.273-.005c0-1.252 1.013-2.266 2.265-2.266 1.249 0 2.266 1.014 2.266 2.266 0 1.251-1.017 2.265-2.266 2.265-1.253 0-2.265-1.014-2.265-2.265z'],
}

const props = defineProps({
  name: { type: String, required: true },
  size: { type: [Number, String], default: 15 },
})

const brandPaths = computed(() => FILL_ICONS[props.name])
const icon = computed(() => ICONS[props.name] || Package)
</script>
