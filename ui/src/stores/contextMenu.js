import { defineStore } from 'pinia'

// 右键菜单：show(event, items) 弹出，items = { label, icon?, danger?, action }
export const useContextMenuStore = defineStore('contextMenu', {
  state: () => ({ open: false, x: 0, y: 0, items: [] }),
  actions: {
    show(event, items) {
      if (!items?.length) return
      event.preventDefault()
      const pad = 8
      const width = 180
      const height = items.length * 30 + 12
      this.x = Math.min(event.clientX, window.innerWidth - width - pad)
      this.y = Math.min(event.clientY, window.innerHeight - height - pad)
      this.items = items
      this.open = true
    },
    close() {
      this.open = false
      this.items = []
    },
  },
})
