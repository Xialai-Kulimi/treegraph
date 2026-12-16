import type { MessageKey } from './i18n'
// Page registry, rubric badge map (spec §7) and demo route (spec "Demo 模式").

export type PageKey =
  | 'overview' | 'sources' | 'eda' | 'entity-resolution' | 'ontology' | 'construction' | 'explorer'
  | 'reasoning' | 'ask' | 'comparison' | 'graph-ml' | 'discoveries' | 'species' | 'campus' | 'about'

export interface PageMeta { key: PageKey; num: string; title: MessageKey; path: string; group: MessageKey | '' }

export const PAGES: PageMeta[] = [
  { key: 'overview', num: 'P0', title: 'nav.overview', path: '/', group: '' },
  { key: 'sources', num: 'P1', title: 'nav.sources', path: '/sources', group: 'nav.groupData' },
  { key: 'eda', num: 'P2', title: 'nav.eda', path: '/eda', group: 'nav.groupData' },
  { key: 'entity-resolution', num: 'P3', title: 'nav.entity-resolution', path: '/entity-resolution', group: 'nav.groupData' },
  { key: 'ontology', num: 'P4', title: 'nav.ontology', path: '/ontology', group: 'nav.groupKnowledge' },
  { key: 'construction', num: 'P5', title: 'nav.construction', path: '/construction', group: 'nav.groupKnowledge' },
  { key: 'explorer', num: 'P6', title: 'nav.explorer', path: '/explorer', group: 'nav.groupKnowledge' },
  { key: 'reasoning', num: 'P7', title: 'nav.reasoning', path: '/reasoning', group: 'nav.groupKnowledge' },
  { key: 'ask', num: 'P8', title: 'nav.ask', path: '/ask', group: 'nav.groupRetrieval' },
  { key: 'comparison', num: 'P9', title: 'nav.comparison', path: '/comparison', group: 'nav.groupRetrieval' },
  { key: 'graph-ml', num: 'P10', title: 'nav.graph-ml', path: '/graph-ml', group: 'nav.groupDiscovery' },
  { key: 'discoveries', num: 'P11', title: 'nav.discoveries', path: '/discoveries', group: 'nav.groupDiscovery' },
  { key: 'species', num: 'P12', title: 'nav.species', path: '/species/t0046305', group: 'nav.groupApply' },
  { key: 'campus', num: 'P13', title: 'nav.campus', path: '/campus', group: 'nav.groupApply' },
  { key: 'about', num: 'P14', title: 'nav.about', path: '/about', group: '' },
]

export const pageMeta = (key: PageKey) => PAGES.find((p) => p.key === key)!

export const RUBRIC_NAMES: Record<string, MessageKey> = {
  '1.1': 'rubric.1.1',
  '1.2': 'rubric.1.2',
  '1.3': 'rubric.1.3',
  '2.1': 'rubric.2.1',
  '2.2': 'rubric.2.2',
  '2.3': 'rubric.2.3',
  '2.4': 'rubric.2.4',
  '2.5': 'rubric.2.5',
  '3.1': 'rubric.3.1',
  '3.2': 'rubric.3.2',
  '3.3': 'rubric.3.3',
  '3.4': 'rubric.3.4',
  '4.1': 'rubric.4.1',
  '4.2': 'rubric.4.2',
  '5.1': 'rubric.5.1',
  '5.2': 'rubric.5.2',
  '6.3': 'rubric.6.3',
  'GitHub': 'rubric.GitHub',
  'iStaging': 'rubric.iStaging',
  'OWL': 'rubric.OWL',
  'Eval': 'rubric.Eval',
  'Viz': 'rubric.Viz',
}

export const RUBRIC: Record<PageKey, string[]> = {
  overview: ['1.1', '1.2', '3.1'],
  sources: ['1.3'],
  eda: ['1.3'],
  'entity-resolution': ['3.2'],
  ontology: ['2.1', '2.2', '2.3', '2.4', '2.5', 'OWL'],
  construction: ['3.1', '3.2'],
  explorer: ['3.3', 'Viz'],
  reasoning: ['2.3', 'OWL'],
  ask: ['3.4', '4.1'],
  comparison: ['4.1', '4.2', 'Eval'],
  'graph-ml': ['5.1', '5.2', 'Eval'],
  discoveries: ['1.1', '5.2'],
  species: ['2.4', 'iStaging'],
  campus: ['iStaging'],
  about: ['1.2', 'GitHub'],
}

export const DEMO_TAXON = 't0046305'

export interface DemoStep { path: string; page: PageKey; note: MessageKey }

export const DEMO_STEPS: DemoStep[] = [
  { path: '/', page: 'overview', note: 'demo.overview' },
  { path: '/ontology', page: 'ontology', note: 'demo.ontology' },
  { path: '/construction', page: 'construction', note: 'demo.construction' },
  { path: '/reasoning', page: 'reasoning', note: 'demo.reasoning' },
  { path: '/ask', page: 'ask', note: 'demo.ask' },
  { path: '/graph-ml', page: 'graph-ml', note: 'demo.graph-ml' },
  { path: '/discoveries', page: 'discoveries', note: 'demo.discoveries' },
  { path: `/species/${DEMO_TAXON}`, page: 'species', note: 'demo.species' },
  { path: '/campus', page: 'campus', note: 'demo.campus' },
]

export function demoIndexFor(pathname: string): number {
  return DEMO_STEPS.findIndex((s) => s.path === pathname || (s.page === 'species' && pathname.startsWith('/species/')))
}
