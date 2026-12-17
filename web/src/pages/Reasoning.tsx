import { formatViolation, leafHabitSpecies } from '../shacl'
import { useT } from '../i18n'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Issue } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat, shortIri } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

export function useIssueText(): Record<string, string> {
  const tr = useT()
  return {
    OutdatedName: tr('reasoning.outdatedScientificName'),
    NameInconsistency: tr('reasoning.inconsistentNaming'),
    SourceConflict: tr('reasoning.sourcesContradictEachOther'),
  }
}

export function IssueTable({ issues, limit = 200 }: { issues: Issue[]; limit?: number }) {
  const tr = useT()
  const ISSUE_TEXT = useIssueText()
  const [type, setType] = useState('')
  const types = useMemo(() => {
    const c = new Map<string, number>()
    issues.forEach((i) => c.set(i.type, (c.get(i.type) ?? 0) + 1))
    return [...c.entries()].sort((a, b) => b[1] - a[1])
  }, [issues])
  const rows = issues.filter((i) => !type || i.type === type)
  if (!issues.length) return <NoData>{tr('reasoning.noDataIssuesFound')}</NoData>
  return (
    <>
      <div className="tabs" role="group" aria-label={tr('reasoning.issueType')}>
        <button className={`btn small${type === '' ? ' active' : ''}`} onClick={() => setType('')}>{tr('reasoning.all', { count: issues.length })}</button>
        {types.map(([t, n]) => <button key={t} className={`btn small${type === t ? ' active' : ''}`} onClick={() => setType(t)}>{ISSUE_TEXT[t] ?? t} ({n})</button>)}
      </div>
      <div className="table-wrap table-scroll">
        <table className="t">
          <thead><tr><th>{tr('reasoning.type')}</th><th>{tr('reasoning.about')}</th><th>{tr('reasoning.detail')}</th><th>{tr('reasoning.sources')}</th></tr></thead>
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
      {rows.length > limit && <p className="small muted">{tr.rich('reasoning.showing', { shown: limit, total: rows.length })}</p>}
    </>
  )
}

export default function Reasoning() {
  const tr = useT()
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
  const violations = s.data?.shacl?.violations ?? []
  const affected = new Set(violations.map(leafHabitSpecies).filter(Boolean))
  const describe = (message: string) => formatViolation(message, species => tr('reasoning.leafHabit', { species }))
  const allIssues = issues.data?.issues ?? s.data?.issues ?? []

  return (
    <>
      <PageHeader
        page="reasoning"
        lede={<>{tr.rich('reasoning.hero', { facts: <N>{s.loading ? '…' : fmt(s.data?.new_triples)}</N>, issues: <N>{s.loading ? '…' : fmt(allIssues.length)}</N> })}</>}
        intro={<>{tr.rich('reasoning.intro', { amber: <span className="pill amber">{tr('reasoning.amber')}</span> })}</>}
      />
      <Load state={s} what={tr('reasoning.reasoningResults')}>
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={fmt(d.new_triples)} label={tr('reasoning.newTriplesInferred')} tone="amber" />
              <Stat value={byRule.length ? fmt(byRule.length) : '—'} label={tr('reasoning.rulesWithExamples')} />
              <Stat value={d.shacl?.conforms == null ? '—' : d.shacl.conforms ? tr('reasoning.pass') : tr('reasoning.fail')} label={tr('reasoning.validationSummary', { violations: d.shacl?.violation_count ? tr('reasoning.violationCount', { count: d.shacl.violation_count }) : '' })} tone={d.shacl?.conforms === false ? 'brick' : undefined} />
              <Stat value={fmt(allIssues.length)} label={tr('reasoning.dataIssuesDetected')} tone="brick" />
            </div>

            {d.shacl?.conforms === false && affected.size > 0 && affected.size === d.shacl.violation_count && (
              <p className="notice">{tr('reasoning.dataQuality', { count: affected.size })}</p>
            )}
            <Section title={tr('reasoning.ruleNewFact')} sub={tr('reasoning.premisesComeFromTheSourcesThe')}>
              {byRule.length ? (
                <div className="stack">
                  {byRule.map(([rule, ex]) => (
                    <div className="card" key={rule}>
                      <div className="row" style={{ marginBottom: 6 }}><strong>{rule}</strong>{ex?.[0]?.kind && <span className="pill">{ex[0].kind.toUpperCase()}</span>}</div>
                      {(ex ?? []).slice(0, 3).map((e, i) => (
                        <div className="premise-row" key={i}>
                          <ul className="triples">{(e.premises ?? []).map((p, j) => <li key={j} className="triple"><span className="cite">{tr('reasoning.given')}</span><span>{shortIri(describe(p))}</span></li>)}</ul>
                          <div className="arrow" aria-hidden="true">⟹</div>
                          <ul className="triples"><li className="triple inferred" data-inferred="true"><span className="cite">{tr('reasoning.inferred')}</span><span>{shortIri(e.conclusion ?? '')}</span></li></ul>
                        </div>
                      ))}
                    </div>
                  ))}
                </div>
              ) : <NoData>{tr('reasoning.noRuleExamplesRecorded')}</NoData>}
            </Section>

            <Section title={tr('reasoning.shaclValidation')} sub={tr('reasoning.shapesCheckCardinalityEGEvery')}>
              <div className="card">
                {d.shacl ? (
                  <>
                    <p><strong className={d.shacl.conforms ? 'ok' : 'bad'}>{d.shacl.conforms ? tr('reasoning.theGraphConformsToAllShapes') : tr('reasoning.violations', { count: fmt(d.shacl.violation_count) })}</strong></p>
                    {violations.length > 0 && <ul>{violations.map((v, i) => <li key={i}>{describe(v)}</li>)}</ul>}
                  </>
                ) : <NoData>{tr('reasoning.noSHACLResult')}</NoData>}
              </div>
            </Section>
          </>
        )}
      </Load>
      <Section title={tr('reasoning.dataIssues')} sub={tr('reasoning.foundByTheCustomRulesOutdatedName')}>
        {issues.loading && !s.data ? <NoData>{tr('reasoning.loading')}</NoData> : <IssueTable issues={allIssues} />}
      </Section>
      <How>
        <p>{tr.rich('reasoning.how', { parentTaxon: <code>parentTaxon</code>, partOf: <code>partOf</code>, occursIn: <code>occursIn</code>, issue: <code>tg:DataIssue</code> })}</p>
      </How>
    </>
  )
}
