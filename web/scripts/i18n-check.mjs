import en from '../src/i18n/en.ts'
import zh from '../src/i18n/zh.ts'

for (const [lang, expected, actual] of [['zh', en, zh], ['en', zh, en]]) {
  const missing = Object.keys(expected).filter(key => !Object.hasOwn(actual, key))
  if (missing.length) {
    console.error(`Missing in ${lang}: ${missing.join(', ')}`)
    process.exitCode = 1
  }
}
console.log(`${Object.keys(en).length} keys, ${Object.values(zh).filter(v => v.startsWith('⟪EN⟫ ')).length} zh placeholders`)
