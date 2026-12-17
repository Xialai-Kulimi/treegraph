import assert from 'node:assert/strict'
import test from 'node:test'
import { formatViolation } from '../src/shacl.ts'
import en from '../src/i18n/en.ts'
import zh from '../src/i18n/zh.ts'

test('leaf habit violations retain the species and localize the cardinality', () => {
  const raw = '栓皮櫟 · 具有葉性 · More than 1 values on <https://example.org/species/1>->tg:hasLeafHabit'
  assert.equal(formatViolation(raw, species => en['reasoning.leafHabit'].replace('{species}', species)), '栓皮櫟 has more than one leaf habit (at most 1 allowed).')
  assert.equal(formatViolation(raw, species => zh['reasoning.leafHabit'].replace('{species}', species)), '栓皮櫟的葉性超過一個值（至多 1 個）。')
  assert.equal(formatViolation('Other constraint', species => zh['reasoning.leafHabit'].replace('{species}', species)), 'Other constraint')
})
