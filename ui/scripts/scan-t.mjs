// 扫描 src 下所有 vue/js:谁用了 t() 却没有本地定义(报空白屏的根因)
import fs from 'node:fs'
import path from 'node:path'

function walk(dir, out = []) {
  for (const name of fs.readdirSync(dir)) {
    const p = path.join(dir, name)
    const st = fs.statSync(p)
    if (st.isDirectory()) {
      if (name === 'locales') continue
      walk(p, out)
    } else if (/\.(vue|js)$/.test(name)) {
      out.push(p)
    }
  }
  return out
}

const files = walk('src')
const missing = []
const ok = []
for (const f of files) {
  const src = fs.readFileSync(f, 'utf8')
  if (!/(^|[^A-Za-z0-9_.$])t\(/.test(src)) continue
  const defines = /import\s*\{[^}]*\bt\b[^}]*\}\s*from|const\s*\{[^}]*\bt\b[^}]*\}|const t\s*=|function t\s*\(|let t\s*=/.test(src)
  ;(defines ? ok : missing).push(f)
}
console.log('--- missing t definition (' + missing.length + ') ---')
console.log(missing.join('\n'))
console.log('--- ok (' + ok.length + ') ---')
console.log(ok.join('\n'))
