import { useT, useLang } from '../i18n'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Community, type CommunitySpecies } from '../api'
import { useAsync, Load, Section, How, NoData, Stat, pct, fmt, HBar } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const spName = (s: CommunitySpecies | string, names: Map<string, string>) =>
  typeof s === 'string' ? { id: s, label: names.get(s) ?? s } : { id: s.taxon_id, label: s.zh ?? names.get(s.taxon_id) ?? s.taxon_id, sci: s.sci }

function CommunityCard({ c, names }: { c: Community; names: Map<string, string> }) {
  const tr = useT()
  return (
    <div className="card">
      <div className="row" style={{ marginBottom: 6 }}>
        <strong>{tr('graphMl.community')} {c.id}</strong>
        <span className="pill">{fmt(c.size ?? c.species?.length)} {tr('graphMl.species')}</span>
        <span className="pill slate">{fmt(c.families?.length)} {tr('graphMl.families')}</span>
      </div>
      {c.top_features?.length ? <div className="small" style={{ marginBottom: 8 }}>{tr('graphMl.sharedTraits')} {c.top_features.slice(0, 5).join(', ')}</div> : null}
      <div className="chips">
        {(c.species ?? []).slice(0, 14).map((s) => { const n = spName(s, names); return <Link key={n.id} className="pill green" to={`/species/${encodeURIComponent(n.id)}`}>{n.label}</Link> })}
        {(c.species?.length ?? 0) > 14 && <span className="pill">+{(c.species?.length ?? 0) - 14}</span>}
      </div>
    </div>
  )
}

export default function GraphMl() {
  const tr = useT()
  const { lang } = useLang()
  const s = useAsync(() => api.graphml(), [])
  const sp = useAsync(() => api.species(), [])
  const names = useMemo(() => new Map((sp.data?.species ?? []).map((x) => [x.taxon_id, x.zh_label])), [sp.data])
  const [pick, setPick] = useState('t0046305')
  const d = s.data
  const fp = d?.family_purity ?? {}
  const similarKeys = useMemo(() => Object.keys(d?.similar ?? {}).sort((a, b) => (names.get(a) ?? a).localeCompare(names.get(b) ?? b, 'zh-Hant')), [d, names])
  const current = d?.similar?.[pick] ?? d?.similar?.[similarKeys[0]] ?? []
  const currentId = d?.similar?.[pick] ? pick : similarKeys[0]

  return (
    <>
      <PageHeader
        page="graph-ml"
        lede={d ? <>{tr.rich('graphMl.hero', { withoutTaxonomy: <N>{pct(fp.without_taxonomy, 2)}</N>, withTaxonomy: <N>{pct(fp.with_taxonomy, 2)}</N>, count: <N>{fmt(d.cross_family_groups?.length)}</N>, groups: d.cross_family_groups?.length === 1 ? tr('graphMl.groupShares') : tr('graphMl.groupsShare') })}</> : <>{tr('graphMl.doTreesClusterByWhatThey')}</>}
        intro={tr('graphMl.intro')}
      />
      <Load state={s} what={tr('graphMl.graphMLResults')}>
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={pct(fp.with_taxonomy, 2)} label={tr('graphMl.familyPurityWithTaxonomyEdges')} />
              <Stat value={pct(fp.without_taxonomy, 2)} label={tr('graphMl.familyPurityTaxonomyRemoved')} tone="amber" />
              <Stat value={fmt(d.communities?.length)} label={tr('graphMl.communitiesWithoutTaxonomy')} />
              <Stat value={typeof d.link_prediction?.hits_at_10 === 'number' ? pct(d.link_prediction.hits_at_10, 2) : '—'} label={tr('graphMl.linkPredictionHits10')} />
              <Stat value={typeof d.link_prediction?.mrr === 'number' ? d.link_prediction.mrr.toFixed(4) : '—'} label={tr('graphMl.linkPredictionMRR')} />
            </div>

            <Section title={tr('graphMl.crossFamilyGroups')} sub={tr('graphMl.speciesFromDifferentPlantFamiliesThat')}>
              {d.cross_family_groups?.length ? (
                <div className="grid two">
                  {d.cross_family_groups.slice(0, 8).map((g, i) => (
                    <div className="card insight" key={i}>
                      <div className="row" style={{ marginBottom: 8 }}><strong>{tr('graphMl.community')} {g.community ?? i + 1}</strong><span className="pill slate">{g.families?.length ?? 0} {tr('graphMl.families')}</span></div>
                      <div className="small" style={{ marginBottom: 8 }}>{(g.families ?? []).join(', ')}</div>
                      <div className="chips" style={{ marginBottom: 8 }}>
                        {(g.species ?? []).slice(0, 12).map((x) => { const n = spName(x, names); return <Link key={n.id} className="pill green" to={`/species/${encodeURIComponent(n.id)}`}>{n.label}</Link> })}
                      </div>
                      {g.shared_features?.length ? <div className="small muted">{tr('graphMl.shared')} {g.shared_features.join(', ')}</div> : null}
                    </div>
                  ))}
                </div>
              ) : <NoData>{tr('graphMl.noCrossFamilyGroupsFound')}</NoData>}
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title={tr('graphMl.similarSpeciesNode2vec')} sub={tr('graphMl.nearestNeighboursInEmbeddingSpaceTrained')}>
                <div className="card">
                  {similarKeys.length ? (
                    <>
                      <select className="field" value={currentId} onChange={(e) => setPick(e.target.value)} aria-label={tr('graphMl.speciesForSimilarity')} style={{ width: '100%', marginBottom: 12 }}>
                        {similarKeys.map((k) => <option key={k} value={k}>{names.get(k) ?? k}</option>)}
                      </select>
                      {current.slice(0, 10).map((e) => Array.isArray(e) ? { tid: e[0], score: e[1] } : { tid: e.taxon_id, score: e.score }).map(({ tid, score }) => (
                        <HBar key={tid} label={<Link to={`/species/${encodeURIComponent(tid)}`}>{names.get(tid) ?? tid}</Link>} value={score} max={1} display={score.toFixed(3)} />
                      ))}
                    </>
                  ) : <NoData>{tr('graphMl.noEmbeddingsYet')}</NoData>}
                </div>
              </Section>
              <Section title={tr('graphMl.communitySizes')} sub={tr('graphMl.withoutTaxonomyEdges')}>
                <div className="card">
                  {d.communities?.length ? [...d.communities].sort((a, b) => (b.size ?? 0) - (a.size ?? 0)).slice(0, 12).map((c) => (
                    <HBar key={c.id} label={tr('graphMl.communityName', { id: c.id })} value={c.size ?? c.species?.length ?? 0} max={Math.max(...d.communities!.map((x) => x.size ?? x.species?.length ?? 0))} />
                  )) : <NoData />}
                </div>
              </Section>
            </div>

            <Section title={tr('graphMl.largestCommunitiesWithoutTaxonomy')}>
              {d.communities?.length ? <div className="grid two">{[...d.communities].sort((a, b) => (b.size ?? 0) - (a.size ?? 0)).slice(0, 4).map((c) => <CommunityCard key={c.id} c={c} names={names} />)}</div> : <NoData />}
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title={tr('graphMl.insights')}>
                {d.insights?.length ? <ul>{d.insights.map((x, i) => <li key={i} style={{ marginBottom: 6 }}>{typeof x === 'string' ? x : <>{(lang === 'zh' ? x.title_zh : x.title) ? <strong>{lang === 'zh' ? x.title_zh : x.title}：</strong> : null}{(lang === 'zh' ? x.text_zh : undefined) ?? x.text ?? x.title}</>}</li>)}</ul> : <NoData />}
              </Section>
              <Section title={tr('graphMl.limitations')}>
                {d.limitations?.length ? <ul>{d.limitations.map((x, i) => <li key={i} style={{ marginBottom: 6 }}>{x}</li>)}</ul> : <NoData />}
              </Section>
            </div>
          </>
        )}
      </Load>
      <How>
        <p>{tr('graphMl.weProjectTheGraphOntoSpecies')}</p>
      </How>
    </>
  )
}
