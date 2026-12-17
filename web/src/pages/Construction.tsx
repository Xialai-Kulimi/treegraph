import { useT } from '../i18n'
import { useMemo, useState, type ReactNode } from 'react'
import { api, type ExtractionDetail } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat, Loading, ErrorBox } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import { Pipeline } from './Overview'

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
  const tr = useT()
  const SRC: Record<string, string> = { wiki: tr('construction.chineseWikipediaCCBYSA'), forestry: tr('construction.forestryAgencyNativeTreePlatformShort') }
  const acc = d.accepted ?? []
  const rej = d.rejected ?? []
  return (
    <>
      <div className="grid two" style={{ alignItems: 'start' }}>
        <div className="stack">
          {(d.sources ?? []).length ? (d.sources ?? []).map((s) => (
            <div className="card" key={s.source_id}>
              <div className="row" style={{ marginBottom: 8 }}>
                <div className="card-title" style={{ margin: 0 }}>{tr('construction.sourceText')}</div>
                <span className="pill">{SRC[s.source_id] ?? s.source_id}</span>
              </div>
              <div className="source-text" data-testid="source-text">
                {highlight(s.text, acc.filter((f) => !f.source_id || f.source_id === s.source_id).map((f) => f.evidence ?? ''), rej.filter((r) => !r.fact.source_id || r.fact.source_id === s.source_id).map((r) => r.fact.evidence ?? ''))}
              </div>
              <div className="row small muted" style={{ marginTop: 10 }}><mark>{tr('construction.acceptedEvidence')}</mark><mark className="rej">{tr('construction.rejectedEvidence')}</mark></div>
            </div>
          )) : <NoData>{tr('construction.noSourceTextForThisSpecies')}</NoData>}
        </div>
        <div className="stack">
          <div className="card">
            <div className="card-title">{tr('construction.acceptedFacts', { count: acc.length })}</div>
            {acc.length ? (
              <div className="table-wrap" style={{ border: 0 }}>
                <table className="t">
                  <thead><tr><th>{tr('construction.property')}</th><th>{tr('construction.value')}</th><th>{tr('construction.evidence')}</th></tr></thead>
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
            ) : <NoData>{tr('construction.noFactsAccepted')}</NoData>}
          </div>
          <div className="card" style={{ borderLeft: '3px solid var(--brick)' }}>
            <div className="card-title">{tr('construction.rejectedByTheOntology', { count: rej.length })}</div>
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
            ) : <NoData>{tr('construction.nothingRejectedForThisSpecies')}</NoData>}
          </div>
        </div>
      </div>
    </>
  )
}

export default function Construction() {
  const tr = useT()
  const list = useAsync(() => api.extractionList(), [])
  const stats = useAsync(() => api.stats(), [])
  const species = useMemo(() => [...(list.data?.species ?? [])].sort((a, b) => (b.accepted ?? 0) + (b.rejected ?? 0) - (a.accepted ?? 0) - (a.rejected ?? 0)), [list.data])
  // 旅人蕉 has verbatim evidence for white petals, fruit type and leaf habit.
  const [selected, setSel] = useState('')
  const sel = selected || (species.find(s => s.taxon_id === 't0055049') ?? species[0])?.taxon_id || ''
  const detail = useAsync(() => (sel ? api.extraction(sel) : Promise.resolve(null)), [sel])
  const totals = species.reduce((a, s) => ({ acc: a.acc + (s.accepted ?? 0), rej: a.rej + (s.rejected ?? 0) }), { acc: 0, rej: 0 })
  const kg = (stats.data?.kg ?? {}) as Record<string, unknown>
  const labels: Record<string, string> = {
    unmapped_taipei_rows: tr('construction.unmapped_taipei_rows'),
    classes_used: tr('construction.classes_used'),
    entities: tr('construction.entities'),
    triples: tr('construction.triples'),
    inferred_triples: tr('construction.inferred_triples'),
    species: tr('construction.species'),
    individuals: tr('construction.individuals'),
    street_trees: tr('construction.street_trees'),
    street_tree_groups: tr('construction.street_tree_groups'),
  }
  const kgNums = Object.entries(kg).filter(([, v]) => typeof v === 'number') as [string, number][]

  return (
    <>
      <PageHeader
        page="construction"
        lede={list.data ? <>{tr.rich('construction.hero', { proposed: <N>{fmt(totals.acc + totals.rej)}</N>, species: <N>{fmt(species.length)}</N>, accepted: <N>{fmt(totals.acc)}</N>, rejected: <N>{fmt(totals.rej)}</N> })}</> : <>{tr('construction.theLLMMayOnlyWriteFacts')}</>}
        intro={tr('construction.intro')}
      />
      <Section title={tr('construction.whereExtractionSitsInThePipeline')}>
        <div className="card"><Pipeline /></div>
      </Section>

      <Section
        title={tr('construction.extractionOneSpeciesAtATime')}
        sub={tr('construction.highlightedSentencesAreTheEvidenceFor')}
        right={species.length > 0 && (
          <select className="field" value={sel} onChange={(e) => setSel(e.target.value)} aria-label={tr('construction.chooseSpecies')} data-testid="species-picker">
            {species.map((s) => <option key={s.taxon_id} value={s.taxon_id}>{s.zh_label ?? s.taxon_id} — {s.accepted ?? 0} {tr('construction.kept')} {s.rejected ?? 0} {tr('construction.rejected')}</option>)}
          </select>
        )}
      >
        <Load state={list} what={tr('construction.extractions')}>
          {() => (detail.loading ? <Loading what={tr('construction.loadingExtraction')} /> : detail.error ? <ErrorBox error={detail.error} what={tr('construction.thisExtraction')} /> : detail.data ? <Detail d={detail.data} /> : <NoData>{tr('construction.chooseASpecies')}</NoData>)}
        </Load>
      </Section>

      <Section title={tr('construction.knowledgeGraphSize')} sub={tr('construction.countedFromTheRDFStoreAfter')}>
        {kgNums.length ? (
          <div className="stats">{kgNums.map(([k, v]) => <Stat key={k} value={fmt(v)} label={labels[k] ?? k.replace(/_/g, ' ')} tone={/infer/.test(k) ? 'amber' : undefined} />)}</div>
        ) : stats.loading ? <Loading /> : <NoData>{tr('construction.noGraphStatisticsYet')}</NoData>}
      </Section>
      <How>
        <p>{tr.rich('construction.how', { leafType: <code>hasLeafType</code>, arrangement: <code>hasLeafArrangement</code>, flowerColor: <code>hasFlowerColor</code>, fruitType: <code>hasFruitType</code>, habit: <code>hasLeafHabit</code>, flowering: <code>floweringIn</code>, fruiting: <code>fruitingIn</code>, use: <code>hasUse</code>, example: <code>tg:Alternate</code> })}</p>
      </How>
    </>
  )
}
