import type { MessageKey, useT } from './i18n'

// Single API client. In a VITE_STATIC=1 build it reads pre-exported JSON from /static-api/.

export const STATIC = import.meta.env.VITE_STATIC === '1'

export class ApiError extends Error {
  status: number
  detail?: string
  key: MessageKey
  constructor(status: number, key: MessageKey, detail?: string) {
    super(detail ?? key)
    this.key = key
    this.status = status
    this.detail = detail
  }
}

export function errorText(error: Error, tr: ReturnType<typeof useT>) {
  return error instanceof ApiError ? error.detail ?? tr(error.key, { status: error.status }) : error.message
}

/* ---------- Types (all fields that might be missing are optional) ---------- */

export interface Contributions {
  species?: number; street_trees?: number; street_tree_groups?: number; sources?: number
  classes?: number; object_properties?: number; data_properties?: number; rules?: number
  triples?: number; inferred_triples?: number; issues?: number; communities?: number
  link_prediction?: GraphMlResponse['link_prediction']; family_purity?: GraphMlResponse['family_purity']
  cross_family_groups?: number; rag_correct?: number | null; graphrag_correct?: number | null; questions?: number; graded?: number
}
export interface StatsResponse { kg?: Record<string, unknown>; contributions?: Contributions }

export interface SourceInfo { name: string; rows?: number; fields?: string[]; license?: string; fetched_at?: string }
export interface SourceAbbr { abbr: string; what?: string; how?: string }
export interface SourcesResponse { sources?: SourceInfo[]; abbreviations?: SourceAbbr[]; samples?: Record<string, unknown> }

export interface CleaningStep { step: string; before_example?: string; after_example?: string; affected_rows?: number; description?: string }
export interface EdaResponse {
  sources?: SourceInfo[]
  missing_rates?: Record<string, Record<string, number>>
  top_species?: { species_name: string; count: number; taxon_id?: string }[]
  species_per_district?: Record<string, number>
  cleaning_steps?: CleaningStep[]
  coverage?: Record<string, unknown>
}

export interface Merge {
  raw_name: string; raw_sci?: string | null; source: string; normalized?: string
  method?: string; taxon_id?: string | null; result?: string; note?: string
}
export interface Featured {
  title?: string
  zh_only?: { taxon_id?: string; name?: string }
  with_sci?: { taxon_id?: string; name?: string }
  explanation?: string
  explanation_zh?: string
  title_zh?: string
}
export interface MergesResponse { merges?: Merge[]; unresolved?: Merge[]; featured?: Featured[] }

export interface OntClass { iri: string; label?: string; label_zh?: string; comment?: string; parent?: string | null; parents?: string[]; rationale?: string }
export interface OntProp { iri: string; label?: string; label_zh?: string; comment?: string; domain?: string; range?: string; source?: string; characteristics?: string[] }
export interface OntRule { id: string; kind?: string; text?: string; example_fact?: string }
export interface Ontology {
  classes?: OntClass[]; object_properties?: OntProp[]; data_properties?: OntProp[]; rules?: OntRule[]
  alignments?: { ours: string; theirs: string; relation?: string; reused_or_added?: string }[]
  field_mapping?: { source: string; field: string; maps_to: string }[]
  sources?: SourceAbbr[]; counts?: Record<string, number>
}

export interface Fact { predicate: string; value: string; value_label?: string; source_id?: string; evidence?: string }
export interface Rejected { fact: Fact; reason: string }
export interface ExtractionDetail { taxon_id: string; sources?: { source_id: string; text: string }[]; accepted?: Fact[]; rejected?: Rejected[] }
export interface ExtractionList { species?: { taxon_id: string; zh_label?: string; accepted?: number; rejected?: number }[] }

export interface Issue { type: string; entity?: string; detail?: string; sources?: string[]; entity_label?: string; taxon_id?: string | null }
export interface ReasoningResponse {
  new_triples?: number
  examples?: { rule_id: string; kind?: string; premises?: string[]; conclusion?: string }[]
  shacl?: { conforms?: boolean; violation_count?: number; violations?: string[] }
  issues?: Issue[]
}

export interface CommunitySpecies { taxon_id: string; zh?: string; sci?: string }
export interface Community { id: number | string; size?: number; species?: CommunitySpecies[]; families?: string[]; top_features?: string[] }
export interface GraphMlResponse {
  communities?: Community[]
  communities_with_taxonomy?: Community[]
  family_purity?: { without_taxonomy?: number; with_taxonomy?: number }
  cross_family_groups?: { community?: number | string; families?: string[]; species?: (CommunitySpecies | string)[]; shared_features?: string[] }[]
  similar?: Record<string, ([string, number] | { taxon_id: string; zh?: string; sci?: string; score: number })[]>
  link_prediction?: { hits_at_10?: number; mrr?: number; [k: string]: unknown }
  insights?: (string | { text?: string; title?: string; text_zh?: string; title_zh?: string; evidence?: string; taxon_id?: string })[]
  limitations?: string[]
}

export interface Chunk { id?: string; text: string; score?: number; source?: string }
export interface Triple { s: string; p: string; o: string; source?: string; via?: string; inferred?: boolean }
export interface ComparisonQuestion {
  id: number; question_en: string; question_zh?: string; gold?: string | null
  rag?: { answer?: string; chunks?: Chunk[]; correct?: boolean | null }
  graphrag?: { answer?: string; entities?: unknown[]; sparql?: string; path?: unknown[]; triples?: Triple[]; correct?: boolean | null }
  faithfulness?: { rag?: number | null; graphrag?: number | null }
  winner?: string | null; reason?: string | null; ontology_role?: string | null
}
export interface ComparisonResponse {
  questions?: ComparisonQuestion[]
  summary?: { rag_correct?: number | null; graphrag_correct?: number | null; rag_faithfulness?: number | null; graphrag_faithfulness?: number | null }
}

export interface SpeciesSummary {
  taxon_id: string; zh_label: string; accepted_name?: string; family?: string; family_zh?: string
  alien_type?: string; is_endemic?: boolean; campus?: boolean; taipei_count?: number
}
export interface SpeciesRecord {
  taxon_id: string; zh_label?: string; accepted_name?: string; name_author?: string; cultivar_of?: string | null
  sources?: string[]; is_endemic?: boolean; alt_labels?: string[]; synonyms?: string[]; alien_type?: string
  redlist?: string; rank?: string; genus?: string; genus_zh?: string; family?: string; family_zh?: string
  order?: string; order_zh?: string; wikidata_qid?: string; qid?: string; photo?: string; photo_url?: string
  image?: string; wiki_url?: string; inat_taxon_id?: number | string; [k: string]: unknown
}
export interface GraphElements { nodes?: GraphNode[]; edges?: GraphEdge[] }
export interface GraphNode { data: { id: string; label?: string; type?: string; taxon_id?: string } }
export interface GraphEdge { data: { id?: string; source: string; target: string; label?: string; inferred?: boolean } }
export interface SpeciesDetail {
  species: SpeciesRecord
  extractions?: { accepted?: Fact[]; rejected?: Rejected[] }
  traits?: { predicate: string; predicate_label?: string; value: string; value_label?: string; source?: string }[]
  flowering?: { inaturalist?: number[]; forestry?: number[]; llm?: number[] }
  fruiting?: { forestry?: number[]; llm?: number[] }
  districts?: { city: string; district: string; count: number }[]
  campus?: { zone: string; scene_ids?: string[] }[]
  issues?: Issue[]
  similar?: { taxon_id: string; zh_label?: string; score?: number }[]
  community?: { id: number | string; size?: number } | null
  graph?: GraphElements
}
export interface SearchResult { taxon_id: string; zh_label: string; accepted_name?: string; match?: string }
export interface SparqlResponse { vars?: string[]; rows?: Record<string, unknown>[]; truncated?: boolean; elapsed_ms?: number; boolean?: boolean }
export interface AskRag { status: string; cached?: boolean; answer?: string; chunks?: Chunk[] }
export interface AskGraph { status: string; cached?: boolean; answer?: string; entities?: unknown[]; sparql?: string; path?: unknown[]; triples?: Triple[] }
export interface Preset { id: number; question_en: string; question_zh?: string }

/* ---------- Transport ---------- */

/** File-safe name for a taxon id like "cv:墨染櫻" (shared with scripts/export-static.mjs). */
export function staticName(id: string): string {
  return Array.from(id).map((c) => (/[A-Za-z0-9_-]/.test(c) ? c : `_${c.codePointAt(0)!.toString(16)}`)).join('')
}

async function readJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail: string | undefined
    try {
      const body = await res.json()
      detail = typeof body?.detail === 'string' ? body.detail : undefined
    } catch { /* not JSON */ }
    throw new ApiError(res.status, 'api.request', detail)
  }
  return (await res.json()) as T
}

async function get<T>(path: string, staticFile: string): Promise<T> {
  const url = STATIC ? `/static-api/${staticFile}.json` : path
  return readJson<T>(await fetch(url))
}

async function post<T>(path: string, body: unknown): Promise<T> {
  return readJson<T>(await fetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }))
}

const enc = encodeURIComponent

let speciesCache: Promise<{ species?: SpeciesSummary[] }> | null = null
let comparisonCache: Promise<ComparisonResponse> | null = null

export const api = {
  stats: () => get<StatsResponse>('/api/stats', 'stats'),
  sources: () => get<SourcesResponse>('/api/sources', 'sources'),
  eda: () => get<EdaResponse>('/api/eda', 'eda'),
  merges: () => get<MergesResponse>('/api/merges', 'merges'),
  ontology: () => get<Ontology>('/api/ontology', 'ontology'),
  extractionList: () => get<ExtractionList>('/api/extractions', 'extractions'),
  extraction: (id: string) => get<ExtractionDetail>(`/api/extractions?taxon_id=${enc(id)}`, `extractions/${staticName(id)}`),
  reasoning: () => get<ReasoningResponse>('/api/reasoning', 'reasoning'),
  issues: async (type?: string) => {
    if (STATIC) {
      const all = await get<{ issues?: Issue[] }>('', 'issues')
      return { issues: (all.issues ?? []).filter((i) => !type || i.type === type) }
    }
    return get<{ issues?: Issue[] }>(`/api/issues${type ? `?type=${enc(type)}` : ''}`, 'issues')
  },
  graphml: () => get<GraphMlResponse>('/api/graphml', 'graphml'),
  comparison: () => {
    if (!comparisonCache) comparisonCache = get<ComparisonResponse>('/api/comparison', 'comparison').catch((e) => { comparisonCache = null; throw e })
    return comparisonCache
  },
  species: () => {
    if (!speciesCache) speciesCache = get<{ species?: SpeciesSummary[] }>('/api/species', 'species').catch((e) => { speciesCache = null; throw e })
    return speciesCache
  },
  speciesDetail: (id: string) => get<SpeciesDetail>(`/api/species/${enc(id)}`, `species/${staticName(id)}`),
  graph: async (center: string, depth: number): Promise<GraphElements> => {
    if (STATIC) {
      const id = center.match(/(t\d{7}|cv:[^/]+)$/)?.[1] ?? center
      const d = await api.speciesDetail(decodeURIComponent(id))
      return d.graph ?? { nodes: [], edges: [] }
    }
    return get<GraphElements>(`/api/graph?center=${enc(center)}&depth=${depth}`, '')
  },
  search: async (q: string): Promise<{ results?: SearchResult[] }> => {
    if (STATIC) {
      const { species = [] } = await api.species()
      const n = q.trim().toLowerCase()
      const results = species
        .filter((s) => s.zh_label.includes(q.trim()) || (s.accepted_name ?? '').toLowerCase().includes(n))
        .slice(0, 20)
        .map((s) => ({ taxon_id: s.taxon_id, zh_label: s.zh_label, accepted_name: s.accepted_name, match: 'name' }))
      return { results }
    }
    return get(`/api/search?q=${enc(q)}`, '')
  },
  sparql: (query: string) => {
    if (STATIC) return Promise.reject(new ApiError(501, 'api.sparql'))
    return post<SparqlResponse>('/api/sparql', { query })
  },
  presets: async (): Promise<{ presets?: Preset[] }> => {
    if (STATIC) {
      const c = await api.comparison()
      return { presets: (c.questions ?? []).map((q) => ({ id: q.id, question_en: q.question_en, question_zh: q.question_zh })) }
    }
    return get('/api/presets', 'presets')
  },
  askRag: async (question: string, preset_id?: number): Promise<AskRag> => {
    if (STATIC) {
      const q = await staticPreset(preset_id)
      return { status: 'ok', cached: true, answer: q.rag?.answer, chunks: q.rag?.chunks ?? [] }
    }
    return post<AskRag>('/api/ask', { question, mode: 'rag', preset_id })
  },
  askGraph: async (question: string, preset_id?: number): Promise<AskGraph> => {
    if (STATIC) {
      const q = await staticPreset(preset_id)
      const g = q.graphrag ?? {}
      return { status: 'ok', cached: true, answer: g.answer, entities: g.entities, sparql: g.sparql, path: g.path, triples: g.triples }
    }
    return post<AskGraph>('/api/ask', { question, mode: 'graphrag', preset_id })
  },
}

async function staticPreset(id?: number): Promise<ComparisonQuestion> {
  const c = await api.comparison()
  const q = (c.questions ?? []).find((x) => x.id === id)
  if (!q) throw new ApiError(501, 'api.presets')
  return q
}
