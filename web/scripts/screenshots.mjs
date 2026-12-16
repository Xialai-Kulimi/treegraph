// Full-page screenshots of every route for the slides: node scripts/screenshots.mjs [baseUrl] [outDir]
import { chromium } from '@playwright/test';
import { mkdirSync } from 'node:fs';
const base = process.argv[2] ?? 'http://127.0.0.1:8650';
const out = process.argv[3] ?? '../materials/screenshots';
mkdirSync(out, { recursive: true });
const routes = [['P00-overview', '/'], ['P01-sources', '/sources'], ['P02-eda', '/eda'], ['P03-entity-resolution', '/entity-resolution'],
  ['P04-ontology', '/ontology'], ['P05-construction', '/construction'], ['P06-explorer', '/explorer'], ['P07-reasoning', '/reasoning'],
  ['P08-ask', '/ask'], ['P09-comparison', '/comparison'], ['P10-graph-ml', '/graph-ml'], ['P11-discoveries', '/discoveries'],
  ['P12-species-banyan', '/species/t0046305'], ['P12-species-breadfruit', '/species/t0104511'], ['P13-campus', '/campus'], ['P14-about', '/about']];
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
for (const [name, r] of routes) {
  await p.goto(base + r + (process.argv[4] ? (r.includes('?') ? '&' : '?') + 'lang=' + process.argv[4] : ''), { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);
  await p.screenshot({ path: `${out}/${name}.png`, fullPage: true });
  console.log('shot', name);
}
await b.close();
