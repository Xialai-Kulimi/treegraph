import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Issue } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat, shortIri } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

export const ISSUE_TEXT: Record<string, string> = {
  OutdatedName: 'Outdated scientific name',
  NameInconsistency: 'Inconsistent naming',
  SourceConflict: 'Sources contradict each other',
}

export function IssueTable({ issues, limit = 200 }: { issues: Issue[]; limit?: number }) {
  const [type, setType] = useState('')
  const types = useMemo(() => {
    const c = new Map<string, number>()
    issues.forEach((i) => c.set(i.type, (c.get(i.type) ?? 0) + 1))
    return [...c.entries()].sort((a, b) => b[1] - a[1])
  }, [issues])
  const rows = issues.filter((i) => !type || i.type === type)
  if (!issues.length) return <NoData>No data issues found</NoData>
  return (
    <>
      <div className="tabs" role="group" aria-label="Issue type">
        <button className={`btn small${type === '' ? ' active' : ''}`} onClick={() => setType('')}>All ({issues.length})</button>
        {types.map(([t, n]) => <button key={t} className={`btn small${type === t ? ' active' : ''}`} onClick={() => setType(t)}>{ISSUE_TEXT[t] ?? t} ({n})</button>)}
      </div>
      <div className="table-wrap table-scroll">
        <table className="t">
          <thead><tr><th>Type</th><th>About</th><th>Detail</th><th>Sources</th></tr></thead>
          <tbody>
            {rows.slice(0, limit).map((i, k) => (
              <tr key={k}>
                <td><span className="pill brick">{ISSUE_TEXT[i.type] ?? i.type}</span></td>
                <td>{i.taxon_id ? <Link to={`/species/${encodeURIComponent(i.taxon_id)}`}>{i.entity_label ?? i.taxon_id}</Link> : <span className="mono small">{i.entity_label ?? shortIri(i.entity)}</span>}</td>
                <td className="small">{i.detail ?? '—'}</td>
                <td>{(i.sources ?? []).length ? <div className="chips">{(i.sources ?? []).map((s) => <span key={s} className="pill">{s}</span>)}</div> : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > limit && <p className="small muted">Showing {limit} of {rows.length}.</p>}
    </>
  )
}

export default function Reasoning() {
  const s = useAsync(() => api.reasoning(), [])
  const issues = useAsync(() => api.issues(), [])
  const byRule = useMemo(() => {
    const m = new Map<string, NonNullable<typeof s.data>['examples']>()
    for (const e of s.data?.examples ?? []) {
      if (!m.has(e.rule_id)) m.set(e.rule_id, [])
      m.get(e.rule_id)!.push(e)
    }
    return [...m.entries()]
  }, [s.data])
  const allIssues = issues.data?.issues ?? s.data?.issues ?? []

  return (
    <>
      <PageHeader
        page="reasoning"
        lede={<>The reasoner added <N>{s.loading ? '…' : fmt(s.data?.new_triples)}</N> facts that no source states, and the rules flagged <N>{s.loading ? '…' : fmt(allIssues.length)}</N> problems in the sources.</>}
        intro={<>Each rule below shows the facts it started from and the fact it concluded. Inferred facts are marked in <span className="pill amber">amber</span> everywhere on this site.</>}
      />
      <Load state={s} what="reasoning results">
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={fmt(d.new_triples)} label="new triples inferred" tone="amber" />
              <Stat value={byRule.length ? fmt(byRule.length) : '—'} label="rules with examples" />
              <Stat value={d.shacl?.conforms == null ? '—' : d.shacl.conforms ? 'Pass' : 'Fail'} label={`SHACL validation${d.shacl?.violation_count ? `, ${fmt(d.shacl.violation_count)} violations` : ''}`} tone={d.shacl?.conforms === false ? 'brick' : undefined} />
              <Stat value={fmt(allIssues.length)} label="data issues detected" tone="brick" />
            </div>

            <Section title="Rule → new fact" sub="Premises come from the sources; the conclusion is what the reasoner adds.">
              {byRule.length ? (
                <div className="stack">
                  {byRule.map(([rule, ex]) => (
                    <div className="card" key={rule}>
                      <div className="row" style={{ marginBottom: 6 }}><strong>{rule}</strong>{ex?.[0]?.kind && <span className="pill">{ex[0].kind.toUpperCase()}</span>}</div>
                      {(ex ?? []).slice(0, 3).map((e, i) => (
                        <div className="premise-row" key={i}>
                          <ul className="triples">{(e.premises ?? []).map((p, j) => <li key={j} className="triple"><span className="cite">given</span><span>{shortIri(p)}</span></li>)}</ul>
                          <div className="arrow" aria-hidden="true">⟹</div>
                          <ul className="triples"><li className="triple inferred" data-inferred="true"><span className="cite">inferred</span><span>{shortIri(e.conclusion ?? '')}</span></li></ul>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              ) : <NoData>No rule examples recorded</NoData>}
            </Section>

            <Section title="SHACL validation" sub="Shapes check cardinality, e.g. every street tree has exactly one species.">
              <div className="card">
                {d.shacl ? (
                  <>
                    <p><strong className={d.shacl.conforms ? 'ok' : 'bad'}>{d.shacl.conforms ? 'The graph conforms to all shapes.' : `${fmt(d.shacl.violation_count)} violations.`}</strong></p>
                    {(d.shacl.violations ?? []).length > 0 && <pre className="raw mono">{JSON.stringify((d.shacl.violations ?? []).slice(0, 10), null, 2)}</pre>}
                  </>
                ) : <NoData>No SHACL result</NoData>}
              </div>
            </Section>
          </>
        )}
      </Load>
      <Section title="Data issues" sub="Found by the custom rules OutdatedName, NameInconsistency and SourceConflict.">
        {issues.loading && !s.data ? <NoData>Loading…</NoData> : <IssueTable issues={allIssues} />}
      </Section>
      <How>
        <p>owlrl computes the OWL RL closure on the species-level graph (transitive <code>parentTaxon</code> and <code>partOf</code>, subclasses, disjointness). The <code>occursIn</code> property chain over some 90,000 individual trees is computed with a SPARQL CONSTRUCT, because full OWL RL at that size is too slow. pySHACL then checks the shapes, and three rules create <code>tg:DataIssue</code> nodes. Inferred triples live in a separate named graph, so plain RAG never sees them.</p>
      </How>
    </>
  )
}
