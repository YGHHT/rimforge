// AST-based i18n codemod v3 for Vue SFC. Offset-exact, overlap-safe.
// Template: text nodes, plain attrs, interpolation/ directive expressions.
// Script: string literals + template literals (recursively wrapped).
import { readFileSync, writeFileSync } from 'node:fs'
import { parse as parseSFC } from '@vue/compiler-sfc'
import { parse as parseTemplate } from '@vue/compiler-dom'
import { parse as parseJS, parseExpression as _parseExpression } from '@babel/parser'

const CJK = /[\u4e00-\u9fff]/
// 转义为安全的单引号 JS 字符串内容(含控制字符,防止跨行截断)
const escJS = (s) => s
  .replace(/\\/g, '\\\\')
  .replace(/'/g, "\\'")
  .replace(/\r/g, '\\r')
  .replace(/\n/g, '\\n')
  .replace(/\t/g, '\\t')

// 把一个表达式/程序源码里的中文字符串包成 t()。
// TemplateLiteral 含插值时整体转 t('...{n0}...', { n0: <递归包裹后的表达式> })。
function wrapJS(code, mode = 'program') {
  let ast
  try {
    ast = mode === 'program'
      ? parseJS(code, { sourceType: 'module', plugins: ['jsx', 'typescript'], errorRecovery: true })
      : _parseExpression(code, { plugins: ['jsx', 'typescript'], errorRecovery: true })
  } catch { return null }

  // 1) 收集所有含插值的中文 TemplateLiteral 区间(要整体替换)
  const bigSpans = []
  const tFnArgs = new Set()
  const scanBig = (node) => {
    if (!node || typeof node !== 'object') return
    if (Array.isArray(node)) { node.forEach(scanBig); return }
    if (node.type === 'CallExpression' && node.callee?.name === 't') {
      for (const a of node.arguments) if (a?.type === 'StringLiteral') tFnArgs.add(a.start)
    }
    if (node.type === 'TemplateLiteral') {
      const staticText = node.quasis.map(q => q.value.cooked ?? '').join('')
      if (CJK.test(staticText) && node.expressions.length > 0) {
        bigSpans.push([node.start, node.end, node])
      }
    }
    for (const k of Object.keys(node)) {
      if (['loc', 'start', 'end', 'leadingComments', 'trailingComments'].includes(k)) continue
      const v = node[k]
      if (v && typeof v === 'object') scanBig(v)
    }
  }
  scanBig(ast)
  const insideBig = (pos) => bigSpans.some(([s, e]) => pos > s && pos < e)

  const edits = []
  const walk = (node, parent) => {
    if (!node || typeof node !== 'object') return
    if (Array.isArray(node)) { node.forEach(n => walk(n, parent)); return }

    // 含插值的中文模板串:整体替换(内部表达式递归包裹)
    if (node.type === 'TemplateLiteral' && bigSpans.some(([s]) => s === node.start)) {
      let tpl = ''
      const params = []
      node.quasis.forEach((q, i) => {
        tpl += q.value.cooked ?? ''
        if (i < node.expressions.length) {
          const ex = node.expressions[i]
          const srcExpr = code.slice(ex.start, ex.end)
          const innerWrapped = wrapJS(srcExpr, 'expr')
          const key = 'n' + i
          tpl += '{' + key + '}'
          params.push(`${key}: ${innerWrapped ?? srcExpr}`)
        }
      })
      edits.push({ start: node.start, end: node.end, text: `t('${escJS(tpl)}', { ${params.join(', ')} })` })
      // 不再深入这个 TemplateLiteral(内部已处理)
      return
    }

    if (node.type === 'StringLiteral' && CJK.test(node.value) &&
        !tFnArgs.has(node.start) && !insideBig(node.start)) {
      const isKey = parent && ((parent.type === 'ObjectProperty' && parent.key === node) ||
        (parent.type === 'ObjectMethod' && parent.key === node))
      const isImport = parent && ['ImportDeclaration', 'ExportNamedDeclaration', 'ImportExpression'].includes(parent.type)
      const isDirective = node.value.startsWith('v-') || node.value.startsWith(':')
      if (!isKey && !isImport && !isDirective) {
        edits.push({ start: node.start, end: node.end, text: `t('${escJS(node.value)}')` })
      }
    }

    // 无插值的纯中文模板串
    if (node.type === 'TemplateLiteral' && node.expressions.length === 0) {
      const raw = node.quasis[0]?.value.cooked ?? ''
      if (CJK.test(raw) && !insideBig(node.start)) {
        edits.push({ start: node.start, end: node.end, text: `t('${escJS(raw)}')` })
      }
    }

    for (const k of Object.keys(node)) {
      if (['loc', 'start', 'end', 'leadingComments', 'trailingComments'].includes(k)) continue
      const v = node[k]
      if (v && typeof v === 'object') walk(v, node)
    }
  }
  walk(ast, null)
  if (!edits.length) return null
  edits.sort((a, b) => b.start - a.start)
  let out = code
  for (const e of edits) out = out.slice(0, e.start) + e.text + out.slice(e.end)
  return out
}

function collectTemplateEdits(content, base) {
  const edits = []
  let ast
  try { ast = parseTemplate(content) } catch { return edits }

  const walk = (node) => {
    if (!node) return
    // 文本节点
    if (node.type === 2) {
      const raw = node.content
      const trimmed = raw.trim()
      if (trimmed && !trimmed.includes('{{') && !trimmed.includes('<') && CJK.test(trimmed)) {
        const lead = raw.slice(0, raw.length - raw.trimStart().length)
        const trail = raw.slice(raw.trimEnd().length)
        edits.push({
          start: base + node.loc.start.offset,
          end: base + node.loc.end.offset,
          text: `${lead}{{ t('${escJS(trimmed)}') }}${trail}`,
        })
      }
      return
    }
    // 插值 {{ expr }}
    if (node.type === 5 && node.content?.content && CJK.test(node.content.content)) {
      const wrapped = wrapJS(node.content.content, 'expr')
      if (wrapped !== null) {
        edits.push({
          start: base + node.content.loc.start.offset,
          end: base + node.content.loc.end.offset,
          text: wrapped,
        })
      }
    }
    if (node.type === 1) {
      for (const p of node.props || []) {
        // 普通属性 title="中文" → :title="t('中文')"
        if (p.type === 6 && p.value && CJK.test(p.value.content) && !p.value.content.includes('{{')) {
          const vs = base + p.value.loc.start.offset
          const ve = base + p.value.loc.end.offset
          const np = base + p.loc.start.offset
          edits.push({ start: vs, end: ve, text: `"t('${escJS(p.value.content.trim())}')"`, bind: true, namePos: np })
        }
        // 指令表达式 :title="..." @click="..." v-if="..."
        if (p.type === 7 && p.exp?.content && CJK.test(p.exp.content)) {
          const wrapped = wrapJS(p.exp.content, 'expr')
          if (wrapped !== null) {
            edits.push({
              start: base + p.exp.loc.start.offset,
              end: base + p.exp.loc.end.offset,
              text: wrapped,
            })
          }
        }
      }
    }
    if (Array.isArray(node.children)) node.children.forEach(walk)
  }
  walk(ast)
  return edits
}

export function transformFile(file) {
  const src = readFileSync(file, 'utf8')
  const { descriptor, errors } = parseSFC(src)
  if (errors?.length) return { file, changed: false, reason: 'sfc-errors' }

  const edits = []
  if (descriptor.template?.content) {
    edits.push(...collectTemplateEdits(descriptor.template.content, descriptor.template.loc.start.offset))
  }
  if (descriptor.scriptSetup?.content) {
    const wrapped = wrapJS(descriptor.scriptSetup.content, 'program')
    if (wrapped !== null) {
      edits.push({
        start: descriptor.scriptSetup.loc.start.offset,
        end: descriptor.scriptSetup.loc.end.offset,
        text: wrapped,
      })
    }
  }
  if (!edits.length) return { file, changed: false }

  // 去掉被更大区间完全覆盖的小编辑(template 内嵌套)
  edits.sort((a, b) => a.start - b.start || b.end - a.end)
  const kept = []
  let cursor = -1
  for (const e of edits) {
    if (e.start < cursor) continue // 被前面的区间覆盖
    kept.push(e)
    cursor = e.end
  }

  let out = src
  kept.sort((a, b) => b.start - a.start)
  for (const e of kept) {
    out = out.slice(0, e.start) + e.text + out.slice(e.end)
    if (e.bind) out = out.slice(0, e.namePos) + ':' + out.slice(e.namePos)
  }
  writeFileSync(file, out, 'utf8')
  return { file, changed: true, edits: kept.length }
}
