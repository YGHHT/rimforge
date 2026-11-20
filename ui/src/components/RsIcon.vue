<template>
  <!-- RimSort 原版图标资产(已获授权):位图 PNG,按名义尺寸缩小渲染 -->
  <img :src="ICONS[name] || ICONS.error" :width="size" :height="size" class="shrink-0" alt="" />
</template>

<script setup>
import steamIcon from '../assets/rimsort/steam_icon.png'
import ludeonIcon from '../assets/rimsort/ludeon_icon.png'
import localIcon from '../assets/rimsort/local_icon.png'
import errorIcon from '../assets/rimsort/error.png'
import warningIcon from '../assets/rimsort/warning.png'
import filterIcon from '../assets/rimsort/filter.png'
import nofilterIcon from '../assets/rimsort/nofilter.png'

// 名称沿用 RimSort ModListIcons 语义:工坊=Steam、核心/DLC=Ludeon、本地=文件夹
const ICONS = {
  steam: steamIcon,
  ludeon: ludeonIcon,
  local: localIcon,
  error: errorIcon,
  warning: warningIcon,
  filter: filterIcon,
  nofilter: nofilterIcon,
}

defineProps({
  name: { type: String, required: true },
  size: { type: [Number, String], default: 14 },
})
</script>
