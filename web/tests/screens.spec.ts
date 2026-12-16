import { test } from '@playwright/test'
import { mockApi } from './mock'

// Not assertions: captures key pages at 1440×900 for visual review.
const SHOTS: [string, string][] = [
  ['p0-overview', '/'], ['p4-ontology', '/ontology'], ['p5-construction', '/construction'], ['p7-reasoning', '/reasoning'],
  ['p8-ask', '/ask'], ['p10-graph-ml', '/graph-ml'], ['p12-species', '/species/t0046305'], ['p12-gymnosperm', '/species/t0054842'],
  ['p3-entity', '/entity-resolution'], ['p2-eda', '/eda'], ['p13-campus', '/campus'], ['p6-explorer', '/explorer'],
]

for (const [name, path] of SHOTS) {
  test(`screenshot ${name}`, async ({ page }) => {
    await mockApi(page)
    await page.goto(path)
    if (path === '/ask') await page.getByTestId('preset-1').click()
    await page.waitForTimeout(900)
    await page.screenshot({ path: `tests/screenshots/${name}.png`, fullPage: true })
  })
}

test('screenshot species on phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await mockApi(page)
  await page.goto('/species/t0046305')
  await page.waitForTimeout(900)
  await page.screenshot({ path: 'tests/screenshots/p12-species-phone.png', fullPage: true })
})

test('screenshot demo bar', async ({ page }) => {
  await mockApi(page)
  await page.goto('/?demo=1')
  await page.waitForTimeout(600)
  await page.screenshot({ path: 'tests/screenshots/demo-overview.png' })
})
