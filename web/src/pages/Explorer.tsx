import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api, STATIC, ApiError, type SparqlResponse } from '../api'
import { useAsync, Section, How, NoData, Loading, ErrorBox, shortIri, taxonFromIri, fmt } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import GraphView, { Legend } from '../components/GraphView'

const P = `PREFIX tg: <https://treegraph.kulimi.tw/ontology#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
`
const EXAMPLES: { name: string; what: string; q: string }[] = [
  {
    name: 'Class hierarchy',
    what: 'Every Moraceae species, reached through genus → family with the transitive parentTaxon.',
    q: `${P}SELECT ?species ?name ?genus WHERE {
  ?species a tg:Species ;
           tg:parentTaxon+ ?family ;
           tg:parentTaxon ?g ;
           rdfs:label ?name .
  ?family rdfs:label "Moraceae" .
  ?g rdfs:label ?genus .
  FILTER(lang(?name) != "" && lang(?genus) = "")
}
ORDER BY ?genus`,
  },
  {
    name: 'Transitive places',
    what: 'All places inside Taipei, at any depth, via the transitive partOf.',
    q: `${P}SELECT ?place ?label ?type WHERE {
  ?city rdfs:label ?c . FILTER(str(?c) = "臺北市")
  ?place tg:partOf+ ?city ;
         a ?type ;
         rdfs:label ?label .
  FILTER(?type IN (tg:District, tg:Road, tg:Park, tg:Campus))
}
LIMIT 50`,
  },
  {
    name: 'Property chain',
    what: 'Species per district, using occursIn — inferred from tree → road → district by the property chain.',
    q: `${P}SELECT ?district (COUNT(DISTINCT ?species) AS ?n) WHERE {
  ?species tg:occursIn ?d .
  ?d a tg:District ; rdfs:label ?district .
}
GROUP BY ?district
ORDER BY DESC(?n)`,
  },
  {
    name: 'Data issues',
    what: 'Every data issue by subclass of tg:DataIssue, with the entity it is about.',
    q: `${P}SELECT ?kind (COUNT(?issue) AS ?n) WHERE {
  ?issue a ?kind .
  ?kind rdfs:subClassOf tg:DataIssue .
}
GROUP BY ?kind
ORDER BY DESC(?n)`,
  },
]

function Cell({ v }: { v: unknown }) {
  const s = typeof v === 'object' && v !== null ? String((v as { value?: unknown }).value ?? JSON.stringify(v)) : String(v ?? '')
  const tid = taxonFromIri(s)
  if (tid) return <Link to={`/species/${encodeURIComponent(tid)}`} className="mono">{shortIri(s)}</Link>
  return <span className={/^https?:/.test(s) ? 'mono' : ''}>{shortIri(s)}</span>
}

export default function Explorer() {
  const navigate = useNavigate()
  const [center, setCenter] = useState('t0046305')
  const [depth, setDepth] = useState(1)
  const [input, setInput] = useState('')
  const graph = useAsync(() => api.graph(center, depth), [center, depth])
  const species = useAsync(() => api.species(), [])
  const [query, setQuery] = useState(EXAMPLES[0].q)
  const [res, setRes] = useState<SparqlResponse | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [running, setRunning] = useState(false)
  const centerLabel = species.data?.species?.find((s) => s.taxon_id === center)?.zh_label ?? center

  const run = async (q = query) => {
    setRunning(true); setErr(null); setRes(null)
    try { setRes(await api.sparql(q)) } catch (e) {
      setErr(e instanceof ApiError && e.status === 408 ? 'The query took longer than 5 seconds and was stopped. Add a LIMIT or narrow the pattern.' : (e as Error).message)
    } finally { setRunning(false) }
  }
  const go = async () => {
    const t = input.trim()
    if (!t) return
    const r = await api.search(t).catch(() => ({ results: [] }))
    const hit = r.results?.[0]
    if (hit) { setCenter(hit.taxon_id); setInput('') } else setCenter(t)
  }
  const nodeCount = graph.data?.nodes?.length ?? 0

  return (
    <>
      <PageHeader
        page="explorer"
        lede={<>Walk the graph around any species, then query it in SPARQL — the neighbourhood of <N>{centerLabel}</N> has <N>{graph.loading ? '…' : fmt(nodeCount)}</N> nodes at depth {depth}.</>}
        intro="Click a node to recentre on it; click a species to open its page. Amber dashed edges were added by the reasoner, not by any source."
      />
      <Section
        title="Neighbourhood"
        right={
          <div className="row">
            <input className="field" placeholder="Species name or IRI" value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && go()} aria-label="Centre on" />
            <button className="btn" onClick={go}>Centre</button>
            <div className="row" role="group" aria-label="Depth">
              {[1, 2].map((d) => <button key={d} className={`btn small${depth === d ? ' active' : ''}`} onClick={() => setDepth(d)} disabled={STATIC && d === 2}>Depth {d}</button>)}
            </div>
          </div>
        }
      >
        {graph.loading ? <Loading what="Loading graph" /> : graph.error ? <ErrorBox error={graph.error} what="the graph" /> : (
          <GraphView
            elements={graph.data ?? {}}
            center={(graph.data?.nodes ?? []).map((n) => n.data.id).find((id) => taxonFromIri(id) === center || id === center)}
            height={560}
            onNodeClick={(id, type) => {
              const tid = taxonFromIri(id)
              if (tid && (type === 'Taxon' || type === 'Species') && tid === center) navigate(`/species/${encodeURIComponent(tid)}`)
              else setCenter(tid ?? id)
            }}
          />
        )}
        <Legend types={['Taxon', 'Place', 'Trait', 'Month', 'Source', 'DataIssue']} />
        <p className="small muted" style={{ marginTop: 6 }}>Click the centre species again to open its page.</p>
      </Section>

      <Section title="SPARQL" sub="Read-only: SELECT and ASK only, 5-second timeout, at most 500 rows.">
        {STATIC && <div className="notice" style={{ marginBottom: 12 }}>This is the offline copy of the site, so SPARQL queries cannot run. The examples below show what the live site executes.</div>}
        <div className="row" style={{ marginBottom: 10 }}>
          {EXAMPLES.map((e) => (
            <button key={e.name} className={`btn small${query === e.q ? ' active' : ''}`} title={e.what} onClick={() => { setQuery(e.q); void run(e.q) }} disabled={STATIC}>{e.name}</button>
          ))}
        </div>
        <p className="small muted">{EXAMPLES.find((e) => e.q === query)?.what ?? 'Your own query.'}</p>
        <textarea className="field" rows={11} value={query} onChange={(e) => setQuery(e.target.value)} aria-label="SPARQL query" spellCheck={false} />
        <div className="row" style={{ margin: '10px 0 14px' }}>
          <button className="btn primary" onClick={() => run()} disabled={running || STATIC}>{running ? 'Running…' : 'Run query'}</button>
          {res && <span className="small muted">{fmt(res.rows?.length ?? 0)} rows in {fmt(res.elapsed_ms)} ms{res.truncated ? ' — truncated at 500' : ''}</span>}
        </div>
        {err && <div className="errorbox">{err}</div>}
        {res && (typeof res.boolean === 'boolean' ? <div className="card"><strong>ASK result:</strong> {String(res.boolean)}</div> : res.rows?.length ? (
          <div className="table-wrap table-scroll">
            <table className="t" data-testid="sparql-results">
              <thead><tr>{(res.vars ?? []).map((v) => <th key={v}>?{v}</th>)}</tr></thead>
              <tbody>{res.rows.map((r, i) => <tr key={i}>{(res.vars ?? []).map((v) => <td key={v}><Cell v={r[v]} /></td>)}</tr>)}</tbody>
            </table>
          </div>
        ) : <NoData>The query returned no rows.</NoData>)}
      </Section>
      <How>
        <p>The graph lives in an rdflib store with the ontology and the reasoner’s output. <code>/api/graph</code> returns the subgraph within one or two hops of a node (at most 300 nodes). The SPARQL endpoint rejects anything except SELECT and ASK, so visitors cannot change the graph.</p>
      </How>
    </>
  )
}
