import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, type ExtractionDetail } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat, Loading, ErrorBox } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import { Pipeline } from './Overview'

const SRC: Record<string, string> = { wiki: 'Chinese Wikipedia (CC BY-SA)', forestry: 'Forestry Agency native-tree platform (short excerpt)' }

function highlight(text: string, accepted: string[], rejected: string[]): ReactNode[] {
  const spans: { s: number; e: number; rej: boolean }[] = []
  const add = (ev: string, rej: boolean) => {
    const t = ev.trim()
    if (t.length < 2) return
    let i = text.indexOf(t)
    while (i >= 0) { spans.push({ s: i, e: i + t.length, rej }); i = text.indexOf(t, i + t.length) }
  }
  accepted.forEach((e) => add(e, false))
  rejected.forEach((e) => add(e, true))
  spans.sort((a, b) => a.s - b.s || b.e - a.e)
  const out: ReactNode[] = []
  let pos = 0
  for (const sp of spans) {
    if (sp.s < pos) continue
    if (sp.s > pos) out.push(text.slice(pos, sp.s))
    out.push(<mark key={sp.s} className={sp.rej ? 'rej' : ''}>{text.slice(sp.s, sp.e)}</mark>)
    pos = sp.e
  }
  out.push(text.slice(pos))
  return out
}

function Detail({ d }: { d: ExtractionDetail }) {
  const acc = d.accepted ?? []
  const rej = d.rejected ?? []
  return (
    <>
      <div className="grid two" style={{ alignItems: 'start' }}>
        <div className="stack">
          {(d.sources ?? []).length ? (d.sources ?? []).map((s) => (
            <div className="card" key={s.source_id}>
              <div className="row" style={{ marginBottom: 8 }}>
                <div className="card-title" style={{ margin: 0 }}>Source text</div>
                <span className="pill">{SRC[s.source_id] ?? s.source_id}</span>
              </div>
              <div className="source-text" data-testid="source-text">
                {highlight(s.text, acc.filter((f) => !f.source_id || f.source_id === s.source_id).map((f) => f.evidence ?? ''), rej.filter((r) => !r.fact.source_id || r.fact.source_id === s.source_id).map((r) => r.fact.evidence ?? ''))}
              </div>
              <div className="row small muted" style={{ marginTop: 10 }}><mark>accepted evidence</mark><mark className="rej">rejected evidence</mark></div>
            </div>
          )) : <NoData>No source text for this species</NoData>}
        </div>
        <div className="stack">
          <div className="card">
            <div className="card-title">Accepted facts ({acc.length})</div>
            {acc.length ? (
              <div className="table-wrap" style={{ border: 0 }}>
                <table className="t">
                  <thead><tr><th>Property</th><th>Value</th><th>Evidence</th></tr></thead>
                  <tbody>
                    {acc.map((f, i) => (
                      <tr key={i}>
                        <td className="mono">{f.predicate.replace(/^.*[#:]/, 'tg:')}</td>
                        <td><span className="pill green">{f.value_label ?? f.value}</span></td>
                        <td className="small">“{f.evidence}” <span className="muted">({f.source_id})</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <NoData>No facts accepted</NoData>}
          </div>
          <div className="card" style={{ borderLeft: '3px solid var(--brick)' }}>
            <div className="card-title">Rejected by the ontology ({rej.length})</div>
            {rej.length ? (
              <ul className="triples">
                {rej.map((r, i) => (
                  <li key={i} className="small" style={{ padding: '8px 0', borderBottom: '1px solid var(--grid-soft)' }}>
                    <span className="mono">{r.fact.predicate} = {String(r.fact.value)}</span>
                    <div><span className="pill brick">{r.reason}</span></div>
                    {r.fact.evidence && <div className="muted">“{r.fact.evidence}”</div>}
                  </li>
                ))}
              </ul>
            ) : <NoData>Nothing rejected for this species</NoData>}
          </div>
        </div>
      </div>
    </>
  )
}

export default function Construction() {
  const list = useAsync(() => api.extractionList(), [])
  const stats = useAsync(() => api.stats(), [])
  const species = useMemo(() => [...(list.data?.species ?? [])].sort((a, b) => (b.accepted ?? 0) + (b.rejected ?? 0) - (a.accepted ?? 0) - (a.rejected ?? 0)), [list.data])
  const [sel, setSel] = useState('')
  useEffect(() => {
    if (!sel && species.length) setSel(species.find((s) => s.taxon_id === 't0046305' && (s.rejected ?? 0) > 0)?.taxon_id ?? species[0].taxon_id)
  }, [species, sel])
  const detail = useAsync(() => (sel ? api.extraction(sel) : Promise.resolve(null)), [sel])
  const totals = species.reduce((a, s) => ({ acc: a.acc + (s.accepted ?? 0), rej: a.rej + (s.rejected ?? 0) }), { acc: 0, rej: 0 })
  const kg = (stats.data?.kg ?? {}) as Record<string, unknown>
  const kgNums = Object.entries(kg).filter(([, v]) => typeof v === 'number') as [string, number][]

  return (
    <>
      <PageHeader
        page="construction"
        lede={list.data ? <>The LLM proposed <N>{fmt(totals.acc + totals.rej)}</N> facts for <N>{fmt(species.length)}</N> species; the ontology kept <N>{fmt(totals.acc)}</N> and rejected <N>{fmt(totals.rej)}</N>.</> : <>The LLM may only write facts the ontology allows, each with the sentence it came from.</>}
        intro="For each species the model reads the Wikipedia and forestry text. The prompt lists only the properties and values the ontology defines, and every fact must quote the sentence it came from. Facts with a value outside the ontology, or a quote that is not in the text, are rejected with a reason."
      />
      <Section title="Where extraction sits in the pipeline">
        <div className="card"><Pipeline /></div>
      </Section>

      <Section
        title="Extraction, one species at a time"
        sub="Highlighted sentences are the evidence for each accepted fact."
        right={species.length > 0 && (
          <select className="field" value={sel} onChange={(e) => setSel(e.target.value)} aria-label="Choose species" data-testid="species-picker">
            {species.map((s) => <option key={s.taxon_id} value={s.taxon_id}>{s.zh_label ?? s.taxon_id} — {s.accepted ?? 0} kept, {s.rejected ?? 0} rejected</option>)}
          </select>
        )}
      >
        <Load state={list} what="extractions">
          {() => (detail.loading ? <Loading what="Loading extraction" /> : detail.error ? <ErrorBox error={detail.error} what="this extraction" /> : detail.data ? <Detail d={detail.data} /> : <NoData>Choose a species</NoData>)}
        </Load>
      </Section>

      <Section title="Knowledge graph size" sub="Counted from the RDF store after loading and reasoning.">
        {kgNums.length ? (
          <div className="stats">{kgNums.map(([k, v]) => <Stat key={k} value={fmt(v)} label={k.replace(/_/g, ' ')} tone={/infer/.test(k) ? 'amber' : undefined} />)}</div>
        ) : stats.loading ? <Loading /> : <NoData>No graph statistics yet</NoData>}
      </Section>
      <How>
        <p>Allowed predicates are <code>hasLeafType</code>, <code>hasLeafArrangement</code>, <code>hasFlowerColor</code>, <code>hasFruitType</code>, <code>hasLeafHabit</code>, <code>floweringIn</code>, <code>fruitingIn</code> and <code>hasUse</code>, with values taken from the ontology’s enumerations, so “leaves alternate” must become <code>tg:Alternate</code>. A validator then checks the value against the enumeration and that the evidence is a verbatim substring of the source; failures are kept with their reason instead of being silently dropped.</p>
      </How>
    </>
  )
}
