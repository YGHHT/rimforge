// 语言包体检:key 覆盖 + {占位符} 完整性。--fix 把占位符不一致的条目回退英文。
import fs from 'node:fs'
import path from 'node:path'

const DIR = 'src/i18n/catalogs'
const LOCALES = ['zh_CN', 'zh_TW', 'de_DE', 'es_ES', 'fr_FR', 'ja_JP', 'ko_KR', 'pt_BR', 'ru_RU', 'tr_TR']
const PH = /\{(\w+)\}/g
const fix = process.argv.includes('--fix')

const en = JSON.parse(fs.readFileSync(path.join(DIR, 'en_US.json'), 'utf8'))
const enKeys = Object.keys(en)

const placeholders = (text) => new Set((String(text).match(PH) || []).sort())
const sameSet = (a, b) => a.size === b.size && [...a].every((item) => b.has(item))

let failed = false
for (const locale of LOCALES) {
  const file = path.join(DIR, `${locale}.json`)
  const dict = JSON.parse(fs.readFileSync(file, 'utf8'))
  const missing = enKeys.filter((key) => !(key in dict))
  let badPh = 0
  let empty = 0
  for (const [key, value] of Object.entries(dict)) {
    if (value === '') {
      // 英文原文也是空串(如量词「个」)时,空值就是正确译文
      if (en[key] === '') continue
      empty += 1
      if (fix) dict[key] = en[key] ?? value
      continue
    }
    if (!(key in en)) continue
    if (!sameSet(placeholders(en[key]), placeholders(value))) {
      badPh += 1
      if (fix) dict[key] = en[key]
    }
  }
  if (fix) fs.writeFileSync(file, JSON.stringify(dict, null, 2) + '\n')
  const flag = missing.length || badPh || empty ? '!!' : 'ok'
  console.log(`${flag} ${locale}: translated=${Object.keys(dict).length}/${enKeys.length} missing=${missing.length} badPlaceholders=${badPh} empty=${empty}`)
  if (missing.length || badPh || empty) failed = true
}

process.exit(fix || !failed ? 0 : 1)
