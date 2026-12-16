import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, type SpeciesDetail } from '../api'
import { useAsync, Section, How, NoData, Loading, ErrorBox, fmt, originPill, HBar } from '../components/common'
import RubricBadge from '../components/RubricBadge'
import GraphView, { Legend } from '../components/GraphView'
import { RUBRIC } from '../demo'
import { ISSUE_TEXT } from './Reasoning'

const MONTHS = ['J', 'F', 'M', 'A', 'M', 'J', 'J', 'A', 'S', 'O', 'N', 'D']
const GYMNO = new Set(['Pinaceae', 'Cupressaceae', 'Podocarpaceae', 'Araucariaceae', 'Cycadaceae', 'Taxaceae', 'Ginkgoaceae', 'Taxodiaceae', 'Sciadopityaceae', 'Zamiaceae'])
const SRC_NAME: Record<string, string> = { inaturalist: 'iNaturalist', forestry: 'Forestry', llm: 'LLM extraction', wiki: 'Wikipedia', taipei: 'Taipei inventory', newtaipei: 'New Taipei inventory', campus: 'NTUST campus', taicol: 'TaiCOL', wikidata: 'Wikidata' }

function MonthRows({ rows, fruit }: { rows: [string, number[]][]; fruit?: boolean }) {
  return (
    <>
      {rows.map(([src, months]) => (
        <div key={(fruit ? 'fr-' : '') + src} style={{ display: 'contents' }}>
          <div className="ml">{fruit ? 'Fruit · ' : ''}{SRC_NAME[src] ?? src}</div>
          {MONTHS.map((_, i) => <div key={i} className={`mc${months.includes(i + 1) ? ' on' : ''}${fruit ? ' fr' : ''}`} title={`${SRC_NAME[src] ?? src}, month ${i + 1}`} />)}
        </div>
      ))}
    </>
  )
}

function Phenology({ d }: { d: SpeciesDetail }) {
  const fl = Object.entries(d.flowering ?? {}).filter(([, v]) => Array.isArray(v) && v.length) as [string, number[]][]
  const fr = Object.entries(d.fruiting ?? {}).filter(([, v]) => Array.isArray(v) && v.length) as [string, number[]][]
  const gymno = GYMNO.has(d.species.family ?? '')
  return (
    <div className="card" data-testid="phenology">
      {fl.length || fr.length ? (
        <div className="months">
          <div />
          {MONTHS.map((m, i) => <div key={i} className="mh">{m}</div>)}
          <MonthRows rows={fl} />
          <MonthRows rows={fr} fruit />
        </div>
      ) : null}
      {!fl.length && (
        <div className="nodata" style={{ marginTop: fr.length ? 12 : 0 }}>
          No flowering data{gymno ? ' — this is a gymnosperm, which bears cones instead of flowers.' : ' from iNaturalist, the forestry platform or the extracted text.'}
        </div>
      )}
      {fl.length > 0 && <div className="graph-legend"><span><i className="dot" style={{ background: 'var(--leaf)', borderRadius: 2 }} />flowering</span>{fr.length > 0 && <span><i className="dot" style={{ background: 'var(--slate)', borderRadius: 2 }} />fruiting</span>}</div>}
    </div>
  )
}

function Description({ id }: { id: string }) {
  const s = useAsync(() => api.extraction(id), [id])
  const [open, setOpen] = useState(false)
  if (s.loading) return <Loading what="Loading description" />
  const srcs = (s.data?.sources ?? []).filter((x) => x.text?.trim())
  if (!srcs.length) return <NoData>No description — this species has no Wikipedia article or forestry text in the graph.</NoData>
  return (
    <div className="stack">
      {srcs.map((x) => {
        const long = x.text.length > 520
        return (
          <div key={x.source_id}>
            <div className="source-text" style={{ maxHeight: 'none' }}>{open || !long ? x.text : `${x.text.slice(0, 520)}…`}</div>
            <div className="small muted" style={{ marginTop: 6 }}>
              Source: {x.source_id === 'wiki' ? 'Chinese Wikipedia, CC BY-SA 4.0' : x.source_id === 'forestry' ? 'Forestry Agency native-tree platform (excerpt)' : x.source_id}
              {long && <> — <button className="btn small" onClick={() => setOpen((o) => !o)} style={{ marginLeft: 4 }}>{open ? 'Show less' : 'Read all'}</button></>}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default function Species() {
  const { taxonId = '' } = useParams()
  const id = decodeURIComponent(taxonId)
  const s = useAsync(() => api.speciesDetail(id), [id])

  if (s.loading) return <div style={{ paddingTop: 40 }}><Loading what="Loading species" /></div>
  if (s.error) {
    const missing = s.error instanceof ApiError && s.error.status === 404
    return (
      <div style={{ paddingTop: 40 }}>
        <div className="page-tab" style={{ marginBottom: 12 }}><span className="tab-num">P12</span><h1 className="page-title">Species</h1></div>
        {missing ? <div className="nodata">There is no species <span className="mono">{id}</span> in the graph. Use the search box above to find one.</div> : <ErrorBox error={s.error} what="this species" />}
      </div>
    )
  }
  const d = s.data!
  const sp = d.species
  const qid = sp.wikidata_qid ?? sp.qid
  const photo = (sp.photo_url ?? sp.photo ?? sp.image) as string | undefined
  const districts = [...(d.districts ?? [])].sort((a, b) => b.count - a.count)
  const maxD = districts[0]?.count ?? 0
  const total = districts.reduce((a, x) => a + x.count, 0)
  const traits = d.traits ?? []

  return (
    <>
      <header className="page-head">
        <div className="page-head-top">
          <div className="page-tab"><span className="tab-num">P12</span><span className="page-title">Species</span>{sp.rank && sp.rank !== 'Species' && <span className="pill">{sp.rank}</span>}</div>
          <div className="badges">{RUBRIC.species.map((r) => <RubricBadge key={r} id={r} />)}</div>
        </div>
        <div className="sp-head">
          <div>
            <h1 className="sp-zh">{sp.zh_label ?? sp.taxon_id}</h1>
            <div className="sp-sci">{sp.accepted_name ?? '—'}{sp.name_author && <span className="author">{sp.name_author}</span>}</div>
            <div className="sp-path">
              {sp.order && <><span>{sp.order_zh ?? ''} <span className="sci">{sp.order}</span></span><span className="sep">›</span></>}
              {sp.family && <><span>{sp.family_zh ?? ''} <span className="sci">{sp.family}</span></span><span className="sep">›</span></>}
              {sp.genus && <span>{sp.genus_zh ?? ''} <span className="sci">{sp.genus}</span></span>}
              {sp.cultivar_of && <span>cultivar of <Link to={`/species/${encodeURIComponent(sp.cultivar_of)}`}>{sp.cultivar_of}</Link></span>}
            </div>
            <div className="chips" style={{ marginTop: 14 }}>
              {originPill(sp.alien_type, sp.is_endemic)}
              {sp.redlist && <span className="pill">Red list: {sp.redlist}</span>}
              {d.community && <Link className="pill slate" to="/graph-ml">Community {d.community.id}{d.community.size ? `, ${d.community.size} species` : ''}</Link>}
            </div>
          </div>
          <div className="card" style={{ minWidth: 260 }}>
            <dl className="kv">
              <dt>Taxon ID</dt><dd className="mono">{sp.taxon_id}</dd>
              <dt>Also called</dt><dd>{sp.alt_labels?.length ? sp.alt_labels.join(', ') : '—'}</dd>
              <dt>Synonyms</dt><dd>{sp.synonyms?.length ? <span className="sci">{sp.synonyms.slice(0, 4).join('; ')}</span> : '—'}</dd>
              <dt>Links</dt>
              <dd className="chips">
                {!sp.taxon_id.startsWith('cv:') && <a href={`https://taicol.tw/zh-hant/taxon/${sp.taxon_id}`} target="_blank" rel="noreferrer">TaiCOL</a>}
                {qid && <a href={`https://www.wikidata.org/wiki/${qid}`} target="_blank" rel="noreferrer">Wikidata {qid}</a>}
                {sp.zh_label && <a href={`https://zh.wikipedia.org/wiki/${encodeURIComponent(sp.zh_label)}`} target="_blank" rel="noreferrer">Wikipedia</a>}
              </dd>
              <dt>Photo</dt>
              <dd>{photo ? <a href={photo} target="_blank" rel="noreferrer">View photo</a> : sp.accepted_name ? <span className="muted">No photo on file — <a href={`https://www.inaturalist.org/taxa/search?q=${encodeURIComponent(sp.accepted_name)}`} target="_blank" rel="noreferrer">search iNaturalist</a></span> : <span className="muted">No photo</span>}</dd>
            </dl>
          </div>
        </div>
      </header>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title="Description"><div className="card"><Description id={sp.taxon_id} /></div></Section>
        <Section title="Traits" sub="Each fact with the source that states it.">
          {traits.length ? (
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>Property</th><th>Value</th><th>Source</th></tr></thead>
                <tbody>{traits.map((t, i) => <tr key={i}><td>{t.predicate_label ?? t.predicate}</td><td><span className={`pill ${t.source === 'inferred' ? 'amber' : 'green'}`}>{t.value_label ?? t.value}</span></td><td className="small">{SRC_NAME[t.source ?? ''] ?? t.source ?? '—'}</td></tr>)}</tbody>
              </table>
            </div>
          ) : <NoData>No trait data</NoData>}
        </Section>
      </div>

      <Section title="Flowering and fruiting" sub="Months by source; sources that disagree are listed as data issues below.">
        <Phenology d={d} />
      </Section>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title="Where it grows" sub={total ? `${fmt(total)} inventory records across ${districts.length} districts` : undefined}>
          <div className="card">
            {districts.length ? districts.slice(0, 12).map((x) => <HBar key={x.city + x.district} label={`${x.district}`} value={x.count} max={maxD} />) : <NoData>No street-tree records</NoData>}
            {districts.length > 12 && <p className="small muted" style={{ marginTop: 6, marginBottom: 0 }}>and {districts.length - 12} more districts</p>}
          </div>
        </Section>
        <Section title="On the NTUST campus">
          <div className="card">
            {d.campus?.length ? (
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {d.campus.map((c, i) => <li key={i}>{c.zone}{c.scene_ids?.length ? <> — panorama {c.scene_ids.map((x) => <span key={x} className="pill" style={{ marginLeft: 4 }}>{x}</span>)}</> : null}</li>)}
              </ul>
            ) : <NoData>Not planted on the NTUST campus</NoData>}
            <p className="small" style={{ marginTop: 10, marginBottom: 0 }}><Link to="/campus">Campus species and virtual tour</Link></p>
          </div>
        </Section>
      </div>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title="Similar species" sub="node2vec neighbours, trained without taxonomy edges.">
          <div className="card">
            {d.similar?.length ? d.similar.slice(0, 8).map((x) => <HBar key={x.taxon_id} label={<Link to={`/species/${encodeURIComponent(x.taxon_id)}`}>{x.zh_label ?? x.taxon_id}</Link>} value={x.score ?? 0} max={1} display={typeof x.score === 'number' ? x.score.toFixed(2) : '—'} />) : <NoData>No similar species computed</NoData>}
          </div>
        </Section>
        <Section title="Data issues">
          {d.issues?.length ? (
            <div className="stack">{d.issues.map((x, i) => <div key={i} className="card insight issue small"><span className="pill brick">{ISSUE_TEXT[x.type] ?? x.type}</span> {x.detail ?? ''}{x.sources?.length ? <span className="muted"> ({x.sources.join(', ')})</span> : null}</div>)}</div>
          ) : <NoData>No data issues about this species</NoData>}
        </Section>
      </div>

      <Section title="Knowledge-graph neighbourhood" sub="Click a related species to open it. Amber dashed edges are inferred.">
        <GraphView elements={d.graph ?? {}} height={440} center={(d.graph?.nodes ?? []).map((n) => (n as { data?: { id: string } }).data?.id ?? '').find((x) => x.endsWith(sp.taxon_id))} />
        <Legend types={['Taxon', 'Place', 'Trait', 'Month', 'Source', 'DataIssue']} />
      </Section>

      <Section title="Sources">
        <div className="chips">{(sp.sources ?? []).length ? (sp.sources ?? []).map((x) => <span className="pill" key={x}>{SRC_NAME[x] ?? x}</span>) : <span className="muted">—</span>}</div>
      </Section>
      <How>
        <p>This page is a view of one node in the graph and is the stable link target for the iStaging campus tour: <span className="mono">/species/{sp.taxon_id}</span>. Sections without data say so instead of disappearing, so a missing Wikipedia article or flowering record is visible.</p>
      </How>
    </>
  )
}
