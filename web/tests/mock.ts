import type { Page, Route } from '@playwright/test'
import { readFileSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const DIR = join(dirname(fileURLToPath(import.meta.url)), 'fixtures')
export const fx = (name: string) => JSON.parse(readFileSync(join(DIR, `${name}.json`), 'utf8'))

export interface MockOptions {
  /** Override the body returned for POST /api/ask, per mode. */
  ask?: { rag?: object; graphrag?: object }
}

/** Route every /api/* request to fixture JSON. */
export async function mockApi(page: Page, opts: MockOptions = {}) {
  const species = fx('species').species as { taxon_id: string; zh_label: string; accepted_name: string; family: string; family_zh: string }[]
  await page.route('**/api/**', async (route: Route) => {
    const url = new URL(route.request().url())
    const path = decodeURIComponent(url.pathname)
    const json = (body: unknown, status = 200) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
    if (route.request().method() === 'POST') {
      const body = route.request().postDataJSON() ?? {}
      if (path === '/api/ask') return json(body.mode === 'rag' ? (opts.ask?.rag ?? fx('ask_rag')) : (opts.ask?.graphrag ?? fx('ask_graphrag')))
      if (path === '/api/sparql') return json(fx('sparql'))
      return json({ detail: 'not mocked' }, 404)
    }
    if (path === '/api/ontology.ttl') return route.fulfill({ status: 200, contentType: 'text/turtle', body: '@prefix tg: <https://treegraph.kulimi.tw/ontology#> .' })
    if (path === '/api/extractions') {
      const id = url.searchParams.get('taxon_id')
      if (!id) return json(fx('extractions'))
      return json(existsSync(join(DIR, `extractions_${id}.json`)) ? fx(`extractions_${id}`) : { taxon_id: id, sources: [], accepted: [], rejected: [] })
    }
    const sp = path.match(/^\/api\/species\/(.+)$/)
    if (sp) {
      const id = sp[1]
      if (existsSync(join(DIR, `species_${id}.json`))) return json(fx(`species_${id}`))
      const rec = species.find((s) => s.taxon_id === id)
      if (!rec) return json({ detail: 'unknown species' }, 404)
      return json({ species: rec, traits: [], flowering: {}, fruiting: {}, districts: [], campus: [{ zone: '第四教學大樓', scene_ids: ['S06'] }], issues: [], similar: [], community: null, graph: { nodes: [], edges: [] } })
    }
    const name = path.replace(/^\/api\//, '')
    if (existsSync(join(DIR, `${name}.json`))) return json(fx(name))
    return json({ detail: 'not mocked' }, 404)
  })
}
