import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  base: './', // 【必须】相对路径：打包后 pywebview 以 file:// 加载，/assets 绝对路径会指向磁盘根目录导致白屏
  plugins: [vue(), tailwindcss()],
  build: {
    outDir: 'dist',
  },
})
