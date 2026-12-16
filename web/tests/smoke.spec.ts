import { test, expect } from '@playwright/test'
import { mockApi, fx } from './mock'

const ROUTES: [string, string][] = [
  ['/', 'Overview'],
  ['/sources', 'Sources'],
  ['/eda', 'Cleaning & EDA'],
  ['/entity-resolution', 'Entity Resolution'],
  ['/ontology', 'Ontology'],
  ['/construction', 'Construction'],
  ['/explorer', 'Explorer'],
  ['/reasoning', 'Reasoning'],
  ['/ask', 'Ask'],
  ['/comparison', 'RAG vs GraphRAG'],
  ['/graph-ml', 'Graph ML'],
  ['/discoveries', 'Discoveries'],
  ['/species/t0046305', 'Species'],
  ['/campus', 'Campus'],
  ['/about', 'About'],
]

test.beforeEach(async ({ page }) => {
  await mockApi(page)
})

for (const [path, title] of ROUTES) {
  test(`route ${path} renders its title and a rubric badge`, async ({ page }) => {
    const errors: string[] = []
    page.on('pageerror', (e) => errors.push(e.message))
    await page.goto(path)
    await expect(page.locator('.page-tab .page-title')).toHaveText(title)
    await expect(page.getByTestId('rubric-badge').first()).toBeVisible()
    await expect(page.locator('.errorbox')).toHaveCount(0)
    expect(errors).toEqual([])
  })
}

test('demo mode Next walks the 9 steps in order', async ({ page }) => {
  const order = ['/', '/ontology', '/construction', '/reasoning', '/ask', '/graph-ml', '/discoveries', '/species/t0046305', '/campus']
  await page.goto('/?demo=1')
  await expect(page.locator('body')).toHaveClass(/demo/)
  for (let i = 0; i < order.length; i++) {
    await expect(page).toHaveURL(new RegExp(`${order[i].replace(/\//g, '\\/')}(\\?.*)?$`))
    await expect(page.getByTestId('demo-step')).toHaveText(`Step ${i + 1} / 9`)
    await expect(page.getByTestId('demo-note')).not.toBeEmpty()
    if (i < order.length - 1) await page.getByRole('button', { name: 'Next' }).click()
  }
  await expect(page.getByRole('button', { name: 'Next' })).toBeDisabled()
  // arrow keys go back, 'h' hides the speaker note
  await page.keyboard.press('ArrowLeft')
  await expect(page.getByTestId('demo-step')).toHaveText('Step 8 / 9')
  await page.keyboard.press('h')
  await expect(page.getByTestId('demo-note')).toBeEmpty()
})

test('ask page shows both columns for preset question 1', async ({ page }) => {
  await page.goto('/ask')
  await page.getByTestId('preset-1').click()
  const rag = page.getByTestId('col-rag')
  const graph = page.getByTestId('col-graphrag')
  await expect(rag).toContainText(fx('ask_rag').answer)
  await expect(rag.locator('.chunk')).toHaveCount(2)
  await expect(graph).toContainText('most planted species in Daan District')
  await expect(graph.locator('pre.code')).toContainText('SELECT')
  await expect(graph.locator('.triple')).toHaveCount(2)
  await expect(graph.locator('.triple.inferred')).toHaveCount(1)
  await expect(page.getByTestId('cached-pill')).toHaveCount(0)
})

test('cached label visible when API returns cached', async ({ page }) => {
  await page.unrouteAll()
  await mockApi(page, { ask: { rag: { ...fx('ask_rag'), cached: true }, graphrag: { ...fx('ask_graphrag'), cached: true } } })
  await page.goto('/ask')
  await page.getByTestId('preset-1').click()
  await expect(page.getByTestId('cached-pill')).toHaveCount(2)
  await expect(page.getByTestId('cached-pill').first()).toHaveText('cached')
})

test('model unavailable shows the warming-up message', async ({ page }) => {
  await page.unrouteAll()
  await mockApi(page, { ask: { rag: { status: 'model_unavailable', cached: false }, graphrag: { status: 'model_unavailable', cached: false } } })
  await page.goto('/ask')
  await page.getByLabel('Question').fill('What is a durian?')
  await page.getByRole('button', { name: 'Ask both' }).click()
  await expect(page.getByText('The local model is warming up — try a preset question.').first()).toBeVisible()
})

test('species page for a gymnosperm shows "No flowering data"', async ({ page }) => {
  await page.goto('/species/t0054842')
  await expect(page.locator('h1.sp-zh')).toHaveText('黑松')
  await expect(page.getByTestId('phenology')).toContainText('No flowering data')
  await expect(page.getByText('No trait data')).toBeVisible()
  await expect(page.getByText('No description')).toBeVisible()
})

test('unknown species shows a clear message', async ({ page }) => {
  await page.goto('/species/t9999999')
  await expect(page.getByText('There is no species')).toBeVisible()
})

test('header search jumps to a species page', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Search species').fill('榕')
  await page.getByRole('option', { name: /榕樹/ }).click()
  await expect(page).toHaveURL(/\/species\/t0046305\?lang=en$/)
  await expect(page.locator('h1.sp-zh')).toHaveText('榕樹')
})

test('demo mode preselects the first preset on /ask', async ({ page }) => {
  await page.goto('/ask?demo=1')
  await expect(page.getByLabel('Question')).toHaveValue(fx('presets').presets[0].question_en)
})

test('URL language wins, follows navigation and persists across visits', async ({ page }) => {
  await page.goto('/?lang=zh&demo=0')
  await expect(page.locator('html')).toHaveAttribute('lang', 'zh-Hant')
  const badge = page.getByTestId('rubric-badge').first()
  await expect(badge).toContainText('評分 1.1')
  await badge.focus()
  await expect(badge.locator('.tip')).toBeVisible()
  await page.getByRole('button', { name: 'EN', exact: true }).click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  await expect(page).toHaveURL(/lang=en&demo=0/)
  await expect(badge).toContainText('RUBRIC 1.1')
  await page.getByRole('button', { name: '中文' }).click()
  await page.locator('.nav-link[href="/sources"]').click()
  await expect(page).toHaveURL(/sources\?lang=zh/)
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('lang', 'zh-Hant')
  await page.goto('/?lang=en')
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
})
