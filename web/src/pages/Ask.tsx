import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, STATIC, type AskGraph, type AskRag, type Preset } from '../api'
import { useAsync, Section, How, NoData, Loading, shortIri, taxonFromIri } from '../components/common'
import PageHeader from '../components/PageHeader'
import TripleList from '../components/TripleList'

const WARMING = 'The local model is warming up — try a preset question.'

type Res<T> = { loading: boolean; data?: T; error?: string }

function entityView(e: unknown, i: number) {
  if (typeof e === 'string') {
    const tid = taxonFromIri(e)
    return tid ? <Link key={i} to={`/species/${encodeURIComponent(tid)}`} className="pill green">{shortIri(e)}</Link> : <span key={i} className="pill green">{shortIri(e)}</span>
  }
  const o = (e ?? {}) as Record<string, unknown>
  const label = String(o.label ?? o.zh_label ?? o.name ?? o.mention ?? o.iri ?? o.id ?? '?')
  const tid = (o.taxon_id as string | undefined) ?? taxonFromIri(String(o.iri ?? o.id ?? ''))
  return tid ? <Link key={i} to={`/species/${encodeURIComponent(tid)}`} className="pill green">{label}</Link> : <span key={i} className="pill green">{label}</span>
}

function hopView(h: unknown): string {
  if (typeof h === 'string') return shortIri(h)
  if (Array.isArray(h)) return h.map(hopView).join(' → ')
  const o = (h ?? {}) as Record<string, unknown>
  return String(o.label ?? o.zh_label ?? (o.s && o.p && o.o ? `${shortIri(o.s)} ${shortIri(o.p)} ${shortIri(o.o)}` : shortIri(o.id ?? JSON.stringify(h))))
}

function Cached({ on }: { on?: boolean }) {
  return on ? <span className="pill cached" data-testid="cached-pill" title="Answer served from the precomputed cache">cached</span> : null
}

function RagCol({ r }: { r: Res<AskRag> | null }) {
  return (
    <div className="ask-col rag" data-testid="col-rag">
      <div className="row"><h3>Plain RAG</h3><span className="spacer" /><Cached on={r?.data?.cached} /></div>
      <p className="small muted" style={{ margin: '4px 0 0' }}>Retrieves the most similar text chunks, then asks the model.</p>
      {!r ? <div className="nodata" style={{ marginTop: 16 }}>Ask a question to see the retrieved chunks and the answer.</div>
        : r.loading ? <Loading what="Retrieving and answering" />
        : r.error ? <div className="errorbox" style={{ marginTop: 14 }}>{r.error}</div>
        : r.data?.status === 'model_unavailable' ? <div className="notice" style={{ marginTop: 14 }}>{WARMING}</div>
        : (
          <>
            <div className="answer">{r.data?.answer || 'No answer returned.'}</div>
            <div className="label-sm">Retrieved chunks</div>
            {(r.data?.chunks ?? []).length ? (r.data?.chunks ?? []).map((c, i) => (
              <div className="chunk" key={c.id ?? i}>
                <div className="meta"><span>{c.source ?? c.id ?? `chunk ${i + 1}`}</span><span>score {typeof c.score === 'number' ? c.score.toFixed(3) : '—'}</span></div>
                {c.text}
              </div>
            )) : <NoData>No chunks retrieved</NoData>}
          </>
        )}
    </div>
  )
}

function GraphCol({ r }: { r: Res<AskGraph> | null }) {
  const d = r?.data
  return (
    <div className="ask-col graphrag" data-testid="col-graphrag">
      <div className="row"><h3>GraphRAG</h3><span className="spacer" /><Cached on={d?.cached} /></div>
      <p className="small muted" style={{ margin: '4px 0 0' }}>Links entities, writes SPARQL, walks the graph and cites each triple.</p>
      {!r ? <div className="nodata" style={{ marginTop: 16 }}>Ask a question to see the linked entities, the query and the path through the graph.</div>
        : r.loading ? <Loading what="Linking entities and querying the graph" />
        : r.error ? <div className="errorbox" style={{ marginTop: 14 }}>{r.error}</div>
        : d?.status === 'model_unavailable' ? <div className="notice" style={{ marginTop: 14 }}>{WARMING}</div>
        : d?.status === 'no_entity' ? <div className="notice" style={{ marginTop: 14 }}>No plant in the question matches an entity in the graph, so GraphRAG does not answer rather than guess. {d.answer}</div>
        : (
          <>
            {d?.status === 'error' && <div className="errorbox" style={{ marginTop: 14 }}>The graph query failed{d.answer ? `: ${d.answer}` : '.'}</div>}
            {d?.status !== 'error' && <div className="answer">{d?.answer || 'No answer returned.'}</div>}
            <div className="label-sm">Linked entities</div>
            {(d?.entities ?? []).length ? <div className="chips">{(d?.entities ?? []).map(entityView)}</div> : <NoData>No entities linked</NoData>}
            <div className="label-sm">Generated SPARQL</div>
            {d?.sparql ? <pre className="code">{d.sparql}</pre> : <NoData>No query</NoData>}
            <div className="label-sm">Path through the graph</div>
            {(d?.path ?? []).length ? (
              <div className="path">{(d?.path ?? []).map((h, i) => <span key={i} className="row" style={{ gap: 4 }}>{i > 0 && <span className="arr">→</span>}<span className="hop">{hopView(h)}</span></span>)}</div>
            ) : <NoData>No path</NoData>}
            <div className="label-sm">Triples cited in the answer</div>
            <TripleList triples={d?.triples ?? []} />
          </>
        )}
    </div>
  )
}

export default function Ask({ demo }: { demo: boolean }) {
  const presets = useAsync(() => api.presets(), [])
  const list: Preset[] = presets.data?.presets ?? []
  const [q, setQ] = useState('')
  const [presetId, setPresetId] = useState<number | undefined>()
  const [rag, setRag] = useState<Res<AskRag> | null>(null)
  const [graph, setGraph] = useState<Res<AskGraph> | null>(null)

  const preselected = useRef(false)
  useEffect(() => {
    if (!demo || preselected.current || !list.length) return
    preselected.current = true
    setQ(list[0].question_en); setPresetId(list[0].id)
  }, [demo, list])

  const ask = (question: string, pid?: number) => {
    if (!question.trim()) return
    setRag({ loading: true }); setGraph({ loading: true })
    const msg = (e: unknown) => (STATIC ? (e as Error).message : `The question could not be answered: ${(e as Error).message}`)
    api.askRag(question, pid).then((data) => setRag({ loading: false, data }), (e) => setRag({ loading: false, error: msg(e) }))
    api.askGraph(question, pid).then((data) => setGraph({ loading: false, data }), (e) => setGraph({ loading: false, error: msg(e) }))
  }
  const choose = (p: Preset) => { setQ(p.question_en); setPresetId(p.id); ask(p.question_en, p.id) }
  const submit = (e: FormEvent) => { e.preventDefault(); ask(q, list.find((p) => p.question_en === q)?.id ?? presetId) }

  return (
    <>
      <PageHeader
        page="ask"
        lede="One question, two retrievers: plain RAG reads similar text, GraphRAG follows the graph — and shows every triple it used."
        intro="Both sides use the same local model and the same source facts. Only GraphRAG can use the ontology and the reasoner’s inferences, which is what multi-hop questions need."
      />
      <Section title="Ask the graph" sub="Pick a preset or type your own question in English or Chinese.">
        <form className="ask-form" onSubmit={submit}>
          <input className="field" value={q} onChange={(e) => { setQ(e.target.value); setPresetId(undefined) }} placeholder={STATIC ? 'Choose one of the preset questions below' : 'e.g. Which native trees on campus also grow in Daan District?'} aria-label="Question" disabled={STATIC} />
          <button className="btn primary" type="submit" disabled={!q.trim()}>Ask both</button>
        </form>
        {STATIC && <div className="notice" style={{ marginTop: 10 }}>This is the offline copy of the site, so there is no model to answer new questions. The five preset questions show the answers computed for the report.</div>}
        <div className="presets" data-testid="presets">
          {presets.loading ? <Loading what="Loading presets" /> : list.length ? list.map((p, i) => (
            <button key={p.id} className={`btn preset${presetId === p.id ? ' active' : ''}${demo && i === 0 ? ' primary' : ''}`} onClick={() => choose(p)} data-testid={`preset-${i + 1}`}>
              <span><span className="pid">Q{i + 1}</span> {p.question_en}</span>
            </button>
          )) : <NoData>No preset questions available</NoData>}
        </div>
        <div className="ask-cols">
          <RagCol r={rag} />
          <GraphCol r={graph} />
        </div>
      </Section>
      <How>
        <p>Plain RAG embeds the question with bge-m3 and retrieves the closest chunks of source text. GraphRAG links names in the question to taxon IDs (臺/台, aliases and Latin names included), asks the model for a SPARQL query constrained by the ontology, runs it and answers only from the returned triples, numbered [t1], [t2]… If the model is offline, the preset questions return their cached answers, marked <span className="pill cached">cached</span>.</p>
      </How>
    </>
  )
}
