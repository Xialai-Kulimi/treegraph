// Page registry, rubric badge map (spec §7) and demo route (spec "Demo 模式").

export type PageKey =
  | 'overview' | 'sources' | 'eda' | 'entity-resolution' | 'ontology' | 'construction' | 'explorer'
  | 'reasoning' | 'ask' | 'comparison' | 'graph-ml' | 'discoveries' | 'species' | 'campus' | 'about'

export interface PageMeta { key: PageKey; num: string; title: string; path: string; group: string }

export const PAGES: PageMeta[] = [
  { key: 'overview', num: 'P0', title: 'Overview', path: '/', group: '' },
  { key: 'sources', num: 'P1', title: 'Sources', path: '/sources', group: 'Data' },
  { key: 'eda', num: 'P2', title: 'Cleaning & EDA', path: '/eda', group: 'Data' },
  { key: 'entity-resolution', num: 'P3', title: 'Entity Resolution', path: '/entity-resolution', group: 'Data' },
  { key: 'ontology', num: 'P4', title: 'Ontology', path: '/ontology', group: 'Knowledge' },
  { key: 'construction', num: 'P5', title: 'Construction', path: '/construction', group: 'Knowledge' },
  { key: 'explorer', num: 'P6', title: 'Explorer', path: '/explorer', group: 'Knowledge' },
  { key: 'reasoning', num: 'P7', title: 'Reasoning', path: '/reasoning', group: 'Knowledge' },
  { key: 'ask', num: 'P8', title: 'Ask', path: '/ask', group: 'Retrieval' },
  { key: 'comparison', num: 'P9', title: 'RAG vs GraphRAG', path: '/comparison', group: 'Retrieval' },
  { key: 'graph-ml', num: 'P10', title: 'Graph ML', path: '/graph-ml', group: 'Discovery' },
  { key: 'discoveries', num: 'P11', title: 'Discoveries', path: '/discoveries', group: 'Discovery' },
  { key: 'species', num: 'P12', title: 'Species', path: '/species/t0046305', group: 'Apply' },
  { key: 'campus', num: 'P13', title: 'Campus', path: '/campus', group: 'Apply' },
  { key: 'about', num: 'P14', title: 'About', path: '/about', group: '' },
]

export const pageMeta = (key: PageKey) => PAGES.find((p) => p.key === key)!

export const RUBRIC_NAMES: Record<string, string> = {
  '1.1': 'Problem definition and knowledge-discovery goals',
  '1.2': 'Contributions (3–5) and related work',
  '1.3': 'Data collection and preprocessing',
  '2.1': 'Core concepts and class hierarchy',
  '2.2': 'Relations and attributes',
  '2.3': 'Rules, constraints and reasoning',
  '2.4': 'Reuse and alignment',
  '2.5': 'Ontology diagram and field mapping',
  '3.1': 'System architecture',
  '3.2': 'Ontology-guided construction and entity resolution',
  '3.3': 'Graph storage and querying',
  '3.4': 'GraphRAG and multi-hop reasoning',
  '4.1': 'Side-by-side comparison',
  '4.2': 'Explanation of the comparison',
  '5.1': 'Working graph machine learning',
  '5.2': 'Discovered knowledge and reflection',
  '6.3': 'Demo quality',
  'GitHub': 'Bonus: public GitHub repository',
  'iStaging': 'Bonus: iStaging virtual tour linked to species pages',
  'OWL': 'Bonus: OWL ontology with a reasoner',
  'Eval': 'Bonus: quantitative evaluation',
  'Viz': 'Bonus: reproducible pipeline and advanced visualisation',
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

export interface DemoStep { path: string; page: PageKey; note: string }

export const DEMO_STEPS: DemoStep[] = [
  { path: '/', page: 'overview', note: 'We turned four public tree datasets into one OWL knowledge graph, and every number on this page is counted live from it.' },
  { path: '/ontology', page: 'ontology', note: 'The ontology reuses SKOS, PROV and Darwin Core, adds our own tree classes, and every class carries the reason it exists.' },
  { path: '/construction', page: 'construction', note: 'The LLM may only emit facts the ontology allows, each with its source sentence; everything else is rejected with a reason.' },
  { path: '/reasoning', page: 'reasoning', note: 'The reasoner adds facts nobody wrote down — amber marks every inferred triple — and SHACL checks the result.' },
  { path: '/ask', page: 'ask', note: 'The same question goes to plain RAG on the left and GraphRAG on the right, so you can see which one follows the graph.' },
  { path: '/graph-ml', page: 'graph-ml', note: 'Remove the taxonomy edges and the communities regroup species by shared traits across plant families.' },
  { path: '/discoveries', page: 'discoveries', note: 'The graph also found problems in the sources themselves: outdated names, inconsistent spellings and conflicts.' },
  { path: `/species/${DEMO_TAXON}`, page: 'species', note: 'Every species has a stable page that pulls all of this together; this is where the iStaging tour links.' },
  { path: '/campus', page: 'campus', note: 'On the NTUST campus, each panorama hotspot opens the species page for the tree you are looking at.' },
]

export function demoIndexFor(pathname: string): number {
  return DEMO_STEPS.findIndex((s) => s.path === pathname || (s.page === 'species' && pathname.startsWith('/species/')))
}
