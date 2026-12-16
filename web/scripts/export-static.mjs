// Fetch every API response the site needs from a running server and write it
// into dist-static/static-api/, so the VITE_STATIC=1 build works with no server.
// Usage: npm run export   (server must be running at TREEGRAPH_API or http://127.0.0.1:8650)
import { mkdir, writeFile, copyFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', 'dist-static')
const OUT = join(ROOT, 'static-api')
const BASE = process.env.TREEGRAPH_API ?? 'http://127.0.0.1:8650'

// Must match staticName() in src/api.ts.
const staticName = (id) => Array.from(id).map((c) => (/[A-Za-z0-9_-]/.test(c) ? c : `_${c.codePointAt(0).toString(16)}`)).join('')

async function fetchText(path) {
  const res = await fetch(BASE + path)
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`)
  return res.text()
}
async function save(name, path, { optional = false } = {}) {
  try {
    const body = await fetchText(path)
    const file = join(OUT, name)
    await mkdir(dirname(file), { recursive: true })
    await writeFile(file, body)
    return JSON.parse(name.endsWith('.json') ? body : 'null')
  } catch (e) {
    if (optional) { console.warn(`skip ${name}: ${e.message}`); return null }
    throw e
  }
}

const top = ['stats', 'sources', 'eda', 'merges', 'ontology', 'extractions', 'reasoning', 'issues', 'graphml', 'comparison', 'species', 'presets']
for (const name of top) {
  await save(`${name}.json`, `/api/${name}`, { optional: ['graphml', 'comparison', 'presets'].includes(name) })
  console.log(`wrote ${name}.json`)
}
await save('ontology.ttl', '/api/ontology.ttl', { optional: true })

const { species = [] } = JSON.parse(await fetchText('/api/species'))
let n = 0
for (const s of species) {
  const id = s.taxon_id
  await save(`species/${staticName(id)}.json`, `/api/species/${encodeURIComponent(id)}`, { optional: true })
  await save(`extractions/${staticName(id)}.json`, `/api/extractions?taxon_id=${encodeURIComponent(id)}`, { optional: true })
  if (++n % 25 === 0) console.log(`species ${n}/${species.length}`)
}
// Many static hosts serve 404.html for unknown paths; make deep links like /species/t0046305 work there.
await copyFile(join(ROOT, 'index.html'), join(ROOT, '404.html'))
console.log(`done: ${species.length} species into ${OUT}`)
