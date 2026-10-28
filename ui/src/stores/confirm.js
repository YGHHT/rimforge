import { defineStore } from 'pinia'

// 统一确认浮层：替代 window.confirm，风格与全站一致，可标危险操作
export const useConfirmStore = defineStore('confirm', {
  state: () => ({
    open: false,
    title: '',
    message: '',
    confirmLabel: '',
    danger: false,
    _resolve: null,
  }),
  actions: {
    ask({ title, message = '', confirmLabel = '', danger = false } = {}) {
      this.title = title
      this.message = message
      this.confirmLabel = confirmLabel
      this.danger = danger
      this.open = true
      return new Promise((resolve) => {
        this._resolve = resolve
      })
    },
    accept() {
      this.open = false
      this._resolve?.(true)
      this._resolve = null
    },
    dismiss() {
      this.open = false
      this._resolve?.(false)
      this._resolve = null
    },
  },
})
