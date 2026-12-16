import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type Issue } from '../api'
import { useAsync, Section, How, NoData, Loading, fmt } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import { ISSUE_TEXT, IssueTable } from './Reasoning'

const ISSUE_WHY: Record<string, string> = {
  OutdatedName: 'A source still uses a scientific name that TaiCOL now treats as a synonym.',
  NameInconsistency: 'Sources write the same species with different Chinese names.',
  SourceConflict: 'Two sources state different values for the same fact, e.g. one says native and another cultivated.',
}

export default function Discoveries() {
  const ml = useAsync(() => api.graphml(), [])
  const iss = useAsync(() => api.issues(), [])
  const issues = useMemo(() => iss.data?.issues ?? [], [iss.data])
  const groups = useMemo(() => {
    const m = new Map<string, Issue[]>()
    for (const i of issues) { if (!m.has(i.type)) m.set(i.type, []); m.get(i.type)!.push(i) }
    return [...m.entries()].sort((a, b) => b[1].length - a[1].length)
  }, [issues])
  const insights = ml.data?.insights ?? []

  return (
    <>
      <PageHeader
        page="discoveries"
        lede={<>The graph found <N>{iss.loading ? '…' : fmt(issues.length)}</N> problems in the published data and <N>{ml.loading ? '…' : fmt(insights.length + (ml.data?.cross_family_groups?.length ?? 0))}</N> structural patterns no single source shows.</>}
        intro="D1 lists data issues the rules detected — useful to the agencies that publish the data. D2 lists patterns from graph ML. Each card links to its evidence."
      />

      <Section title="D1 — Problems in the source data" sub="Detected by the reasoner’s custom rules; each example opens the species page.">
        {iss.loading ? <Loading /> : groups.length ? (
          <div className="grid three">
            {groups.map(([type, list]) => {
              const ex = list.find((x) => x.taxon_id) ?? list[0]
              return (
                <div className="card insight issue" key={type}>
                  <div className="row" style={{ marginBottom: 6 }}><strong>{ISSUE_TEXT[type] ?? type}</strong><span className="pill brick">{fmt(list.length)}</span></div>
                  <div className="big">{ISSUE_WHY[type] ?? 'Detected by a consistency rule.'}</div>
                  {ex && (
                    <div className="small">
                      Example: {ex.taxon_id ? <Link to={`/species/${encodeURIComponent(ex.taxon_id)}`}>{ex.entity_label ?? ex.taxon_id}</Link> : ex.entity_label ?? ex.entity} — {ex.detail ?? '—'}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        ) : <NoData>No data issues recorded yet</NoData>}
      </Section>

      <Section title="D2 — Patterns in the graph" sub="From community detection and embeddings on the Graph ML page.">
        {ml.loading ? <Loading /> : insights.length || ml.data?.cross_family_groups?.length ? (
          <div className="grid two">
            {insights.map((x, i) => {
              const text = typeof x === 'string' ? x : x.text ?? x.title ?? ''
              const tid = typeof x === 'string' ? undefined : x.taxon_id
              return (
                <div className="card insight" key={i}>
                  <div className="big">{text}</div>
                  {tid ? <Link to={`/species/${encodeURIComponent(tid)}`}>Open the species</Link> : <Link to="/graph-ml">See the evidence on Graph ML</Link>}
                </div>
              )
            })}
            {(ml.data?.cross_family_groups ?? []).slice(0, Math.max(0, 4 - insights.length)).map((g, i) => (
              <div className="card insight" key={`g${i}`}>
                <div className="big">{(g.families ?? []).length} families grouped together by shared traits: {(g.shared_features ?? []).slice(0, 3).join(', ') || 'see community'}.</div>
                <Link to="/graph-ml">See community {g.community ?? i + 1}</Link>
              </div>
            ))}
          </div>
        ) : <NoData>No graph ML results yet</NoData>}
      </Section>

      <Section title="All data issues">
        {iss.loading ? <Loading /> : <IssueTable issues={issues} />}
      </Section>
      <How>
        <p>Data issues are <code>tg:DataIssue</code> nodes created by SPARQL rules after reasoning, each linked to the entity with <code>tg:aboutEntity</code> and to the sources involved. Patterns come from comparing communities with and without taxonomy edges, so a pattern that merely restates plant families is not reported.</p>
      </How>
    </>
  )
}
