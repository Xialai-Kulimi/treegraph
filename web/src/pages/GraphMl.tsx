import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Community, type CommunitySpecies } from '../api'
import { useAsync, Load, Section, How, NoData, Stat, pct, fmt, HBar } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const spName = (s: CommunitySpecies | string, names: Map<string, string>) =>
  typeof s === 'string' ? { id: s, label: names.get(s) ?? s } : { id: s.taxon_id, label: s.zh ?? names.get(s.taxon_id) ?? s.taxon_id, sci: s.sci }

function CommunityCard({ c, names }: { c: Community; names: Map<string, string> }) {
  return (
    <div className="card">
      <div className="row" style={{ marginBottom: 6 }}>
        <strong>Community {c.id}</strong>
        <span className="pill">{fmt(c.size ?? c.species?.length)} species</span>
        <span className="pill slate">{fmt(c.families?.length)} families</span>
      </div>
      {c.top_features?.length ? <div className="small" style={{ marginBottom: 8 }}>Shared traits: {c.top_features.slice(0, 5).join(', ')}</div> : null}
      <div className="chips">
        {(c.species ?? []).slice(0, 14).map((s) => { const n = spName(s, names); return <Link key={n.id} className="pill green" to={`/species/${encodeURIComponent(n.id)}`}>{n.label}</Link> })}
        {(c.species?.length ?? 0) > 14 && <span className="pill">+{(c.species?.length ?? 0) - 14}</span>}
      </div>
    </div>
  )
}

export default function GraphMl() {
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
        lede={d ? <>With taxonomy edges removed, communities are only <N>{pct(fp.without_taxonomy)}</N> family-pure (vs <N>{pct(fp.with_taxonomy)}</N> with them) — <N>{fmt(d.cross_family_groups?.length)}</N> {d.cross_family_groups?.length === 1 ? 'group shares' : 'groups share'} traits across families.</> : <>Do trees cluster by what they are, or by how they look and where they grow?</>}
        intro="We ran community detection twice: on the full graph, and on the graph without parentTaxon edges. If the second clustering still followed plant families it would only restate taxonomy; instead it groups species by shared traits, flowering and planting places."
      />
      <Load state={s} what="graph ML results">
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={pct(fp.with_taxonomy)} label="family purity, with taxonomy edges" />
              <Stat value={pct(fp.without_taxonomy)} label="family purity, taxonomy removed" tone="amber" />
              <Stat value={fmt(d.communities?.length)} label="communities without taxonomy" />
              <Stat value={typeof d.link_prediction?.hits_at_10 === 'number' ? pct(d.link_prediction.hits_at_10) : '—'} label="link prediction Hits@10" />
              <Stat value={typeof d.link_prediction?.mrr === 'number' ? d.link_prediction.mrr.toFixed(3) : '—'} label="link prediction MRR" />
            </div>

            <Section title="Cross-family groups" sub="Species from different plant families that the graph puts together, and the traits they share.">
              {d.cross_family_groups?.length ? (
                <div className="grid two">
                  {d.cross_family_groups.slice(0, 8).map((g, i) => (
                    <div className="card insight" key={i}>
                      <div className="row" style={{ marginBottom: 8 }}><strong>Community {g.community ?? i + 1}</strong><span className="pill slate">{g.families?.length ?? 0} families</span></div>
                      <div className="small" style={{ marginBottom: 8 }}>{(g.families ?? []).join(', ')}</div>
                      <div className="chips" style={{ marginBottom: 8 }}>
                        {(g.species ?? []).slice(0, 12).map((x) => { const n = spName(x, names); return <Link key={n.id} className="pill green" to={`/species/${encodeURIComponent(n.id)}`}>{n.label}</Link> })}
                      </div>
                      {g.shared_features?.length ? <div className="small muted">Shared: {g.shared_features.join(', ')}</div> : null}
                    </div>
                  ))}
                </div>
              ) : <NoData>No cross-family groups found</NoData>}
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title="Similar species (node2vec)" sub="Nearest neighbours in embedding space, trained without taxonomy edges.">
                <div className="card">
                  {similarKeys.length ? (
                    <>
                      <select className="field" value={currentId} onChange={(e) => setPick(e.target.value)} aria-label="Species for similarity" style={{ width: '100%', marginBottom: 12 }}>
                        {similarKeys.map((k) => <option key={k} value={k}>{names.get(k) ?? k}</option>)}
                      </select>
                      {current.slice(0, 10).map((e) => Array.isArray(e) ? { tid: e[0], score: e[1] } : { tid: e.taxon_id, score: e.score }).map(({ tid, score }) => (
                        <HBar key={tid} label={<Link to={`/species/${encodeURIComponent(tid)}`}>{names.get(tid) ?? tid}</Link>} value={score} max={1} display={score.toFixed(3)} />
                      ))}
                    </>
                  ) : <NoData>No embeddings yet</NoData>}
                </div>
              </Section>
              <Section title="Community sizes" sub="Without taxonomy edges.">
                <div className="card">
                  {d.communities?.length ? [...d.communities].sort((a, b) => (b.size ?? 0) - (a.size ?? 0)).slice(0, 12).map((c) => (
                    <HBar key={c.id} label={`Community ${c.id}`} value={c.size ?? c.species?.length ?? 0} max={Math.max(...d.communities!.map((x) => x.size ?? x.species?.length ?? 0))} />
                  )) : <NoData />}
                </div>
              </Section>
            </div>

            <Section title="Largest communities without taxonomy">
              {d.communities?.length ? <div className="grid two">{[...d.communities].sort((a, b) => (b.size ?? 0) - (a.size ?? 0)).slice(0, 4).map((c) => <CommunityCard key={c.id} c={c} names={names} />)}</div> : <NoData />}
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title="Insights">
                {d.insights?.length ? <ul>{d.insights.map((x, i) => <li key={i} style={{ marginBottom: 6 }}>{typeof x === 'string' ? x : x.text ?? x.title}</li>)}</ul> : <NoData />}
              </Section>
              <Section title="Limitations">
                {d.limitations?.length ? <ul>{d.limitations.map((x, i) => <li key={i} style={{ marginBottom: 6 }}>{x}</li>)}</ul> : <NoData />}
              </Section>
            </div>
          </>
        )}
      </Load>
      <How>
        <p>We project the graph onto species and their traits, months, uses, origin and districts, then run Louvain community detection (seed 42) once with taxonomy edges and once without. A cross-family group is a community spanning at least three plant families, listed with the features most over-represented in it. node2vec embeddings give the similarity lookup, and link prediction on held-out edges reports Hits@10 and MRR.</p>
      </How>
    </>
  )
}
