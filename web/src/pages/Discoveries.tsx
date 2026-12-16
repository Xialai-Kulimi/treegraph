import { useT, useLang } from '../i18n'
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type Issue } from '../api'
import { useAsync, Section, How, NoData, Loading, fmt } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import { useIssueText, IssueTable } from './Reasoning'

export default function Discoveries() {
  const ISSUE_TEXT = useIssueText()
  const tr = useT()
  const { lang } = useLang()
  const ISSUE_WHY: Record<string, string> = {
    OutdatedName: tr('discoveries.aSourceStillUsesAScientific'),
    NameInconsistency: tr('discoveries.sourcesWriteTheSameSpeciesWith'),
    SourceConflict: tr('discoveries.twoSourcesStateDifferentValuesFor'),
  }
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
        lede={<>{tr.rich('discoveries.hero', { issues: <N>{iss.loading ? '…' : fmt(issues.length)}</N>, patterns: <N>{ml.loading ? '…' : fmt(insights.length + (ml.data?.cross_family_groups?.length ?? 0))}</N> })}</>}
        intro={tr('discoveries.intro')}
      />

      <Section title={tr('discoveries.d1ProblemsInTheSourceData')} sub={tr('discoveries.detectedByTheReasonerSCustom')}>
        {iss.loading ? <Loading /> : groups.length ? (
          <div className="grid three">
            {groups.map(([type, list]) => {
              const ex = list.find((x) => x.taxon_id) ?? list[0]
              return (
                <div className="card insight issue" key={type}>
                  <div className="row" style={{ marginBottom: 6 }}><strong>{ISSUE_TEXT[type] ?? type}</strong><span className="pill brick">{fmt(list.length)}</span></div>
                  <div className="big">{ISSUE_WHY[type] ?? tr('discoveries.detectedByAConsistencyRule')}</div>
                  {ex && (
                    <div className="small">{tr('discoveries.example')} {ex.taxon_id ? <Link to={`/species/${encodeURIComponent(ex.taxon_id)}`}>{ex.entity_label ?? ex.taxon_id}</Link> : ex.entity_label ?? ex.entity} — {ex.detail ?? '—'}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        ) : <NoData>{tr('discoveries.noDataIssuesRecordedYet')}</NoData>}
      </Section>

      <Section title={tr('discoveries.d2PatternsInTheGraph')} sub={tr('discoveries.fromCommunityDetectionAndEmbeddingsOn')}>
        {ml.loading ? <Loading /> : insights.length || ml.data?.cross_family_groups?.length ? (
          <div className="grid two">
            {insights.map((x, i) => {
              const text = typeof x === 'string' ? x : (lang === 'zh' ? x.text_zh : undefined) ?? x.text ?? x.title ?? ''
              const head = typeof x === 'string' ? undefined : lang === 'zh' ? x.title_zh : x.title
              const tid = typeof x === 'string' ? undefined : x.taxon_id
              return (
                <div className="card insight" key={i}>
                  {head ? <strong>{head}</strong> : null}
                  <div className="big">{text}</div>
                  {tid ? <Link to={`/species/${encodeURIComponent(tid)}`}>{tr('discoveries.openTheSpecies')}</Link> : <Link to="/graph-ml">{tr('discoveries.seeTheEvidenceOnGraphML')}</Link>}
                </div>
              )
            })}
            {(ml.data?.cross_family_groups ?? []).slice(0, Math.max(0, 4 - insights.length)).map((g, i) => (
              <div className="card insight" key={`g${i}`}>
                <div className="big">{(g.families ?? []).length} {tr('discoveries.familiesGroupedTogetherBySharedTraits')} {(g.shared_features ?? []).slice(0, 3).join(', ') || tr('discoveries.seeCommunity')}.</div>
                <Link to="/graph-ml">{tr('discoveries.seeCommunity2')} {g.community ?? i + 1}</Link>
              </div>
            ))}
          </div>
        ) : <NoData>{tr('discoveries.noGraphMLResultsYet')}</NoData>}
      </Section>

      <Section title={tr('discoveries.allDataIssues')}>
        {iss.loading ? <Loading /> : <IssueTable issues={issues} />}
      </Section>
      <How>
        <p>{tr.rich('discoveries.how', { issue: <code>tg:DataIssue</code>, entity: <code>tg:aboutEntity</code> })}</p>
      </How>
    </>
  )
}
