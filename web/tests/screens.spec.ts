import { test, expect } from '@playwright/test'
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

for (const lang of ['en', 'zh']) {
  for (const [name, path] of [['overview', '/'], ['species', '/species/t0046305']]) {
    test(`badges on ${name} in ${lang}`, async ({ page }) => {
      await mockApi(page)
      await page.goto(`${path}?lang=${lang}`)
      await page.getByTestId('rubric-badge').first().waitFor()
      await page.evaluate(() => document.fonts.ready)
      const badges = await page.locator('.rubric-badge').evaluateAll(nodes =>
        nodes.map(node => {
          const { top, left, right } = node.getBoundingClientRect()
          return { top, left, right, transform: getComputedStyle(node).transform }
        }))
      expect(badges.length).toBe(name === 'overview' ? 3 : 2)
      for (const [i, badge] of badges.entries()) {
        expect(badge.transform).toBe('none')
        expect(badge.top).toBeCloseTo(badges[0].top, 0)
        if (i) expect(badge.left - badges[i - 1].right).toBeCloseTo(6, 0)
      }
      const header = await page.locator('.page-head-top').boundingBox()
      expect(badges.at(-1)!.right).toBeCloseTo(header!.x + header!.width, 0)
      await page.screenshot({ path: `tests/screenshots/${name}-${lang}.png`, animations: 'disabled' })
    })
  }
}
