import { useT } from '../i18n'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, ApiError, type SpeciesDetail } from '../api'
import { useAsync, Section, How, NoData, Loading, ErrorBox, fmt, OriginPill, HBar } from '../components/common'
import RubricBadge from '../components/RubricBadge'
import GraphView, { Legend } from '../components/GraphView'
import { RUBRIC } from '../demo'
import { useIssueText } from './Reasoning'

function useMonths(): string[] {
  const tr = useT()
  return [tr('species.month1'), tr('species.month2'), tr('species.month3'), tr('species.month4'), tr('species.month5'), tr('species.month6'), tr('species.month7'), tr('species.month8'), tr('species.month9'), tr('species.month10'), tr('species.month11'), tr('species.month12')]
}
const GYMNO = new Set(['Pinaceae', 'Cupressaceae', 'Podocarpaceae', 'Araucariaceae', 'Cycadaceae', 'Taxaceae', 'Ginkgoaceae', 'Taxodiaceae', 'Sciadopityaceae', 'Zamiaceae'])
function useSources(): Record<string, string> {
  const tr = useT()
  return { inaturalist: tr('species.inaturalist'), forestry: tr('species.forestry'), llm: tr('species.llmExtraction'), wiki: tr('species.wikipedia'), taipei: tr('species.taipeiInventory'), newtaipei: tr('species.newTaipeiInventory'), campus: tr('species.ntustCampus'), taicol: tr('species.taicol'), wikidata: tr('species.wikidata') }
}

function MonthRows({ rows, fruit }: { rows: [string, number[]][]; fruit?: boolean }) {
  const SRC_NAME = useSources()
  const MONTHS = useMonths()
  const tr = useT()
  return (
    <>
      {rows.map(([src, months]) => (
        <div key={(fruit ? 'fr-' : '') + src} style={{ display: 'contents' }}>
          <div className="ml">{fruit ? tr('species.fruit') + ' ' : ''}{SRC_NAME[src] ?? src}</div>
          {MONTHS.map((_, i) => <div key={i} className={`mc${months.includes(i + 1) ? ' on' : ''}${fruit ? ' fr' : ''}`} title={tr('species.monthTooltip', { source: SRC_NAME[src] ?? src, month: i + 1 })} />)}
        </div>
      ))}
    </>
  )
}

function Phenology({ d }: { d: SpeciesDetail }) {
  const MONTHS = useMonths()
  const tr = useT()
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
        <div className="nodata" style={{ marginTop: fr.length ? 12 : 0 }}>{tr('species.noFloweringData')}{gymno ? ' ' + tr('species.thisIsAGymnospermWhichBears') : ' ' + tr('species.fromINaturalistTheForestryPlatformOr')}
        </div>
      )}
      {fl.length > 0 && <div className="graph-legend"><span><i className="dot" style={{ background: 'var(--leaf)', borderRadius: 2 }} />{tr('species.flowering')}</span>{fr.length > 0 && <span><i className="dot" style={{ background: 'var(--slate)', borderRadius: 2 }} />{tr('species.fruiting')}</span>}</div>}
    </div>
  )
}

function Description({ id }: { id: string }) {
  const tr = useT()
  const s = useAsync(() => api.extraction(id), [id])
  const [open, setOpen] = useState(false)
  if (s.loading) return <Loading what={tr('species.loadingDescription')} />
  const srcs = (s.data?.sources ?? []).filter((x) => x.text?.trim())
  if (!srcs.length) return <NoData>{tr('species.noDescriptionThisSpeciesHasNo')}</NoData>
  return (
    <div className="stack">
      {srcs.map((x) => {
        const long = x.text.length > 520
        return (
          <div key={x.source_id}>
            <div className="source-text" style={{ maxHeight: 'none' }}>{open || !long ? x.text : `${x.text.slice(0, 520)}…`}</div>
            <div className="small muted" style={{ marginTop: 6 }}>{tr('species.source')} {x.source_id === 'wiki' ? tr('species.chineseWikipediaCCBYSA4') : x.source_id === 'forestry' ? tr('species.forestryAgencyNativeTreePlatformExcerpt') : x.source_id}
              {long && <> — <button className="btn small" onClick={() => setOpen((o) => !o)} style={{ marginLeft: 4 }}>{open ? tr('species.showLess') : tr('species.readAll')}</button></>}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export default function Species() {
  const SRC_NAME = useSources()
  const ISSUE_TEXT = useIssueText()
  const tr = useT()
  const { taxonId = '' } = useParams()
  const id = decodeURIComponent(taxonId)
  const s = useAsync(() => api.speciesDetail(id), [id])

  if (s.loading) return <div style={{ paddingTop: 40 }}><Loading what={tr('species.loadingSpecies')} /></div>
  if (s.error) {
    const missing = s.error instanceof ApiError && s.error.status === 404
    return (
      <div style={{ paddingTop: 40 }}>
        <div className="page-tab" style={{ marginBottom: 12 }}><span className="tab-num">P12</span><h1 className="page-title">{tr('species.species')}</h1></div>
        {missing ? <div className="nodata">{tr('species.thereIsNoSpecies')} <span className="mono">{id}</span> {tr('species.inTheGraphUseTheSearch')}</div> : <ErrorBox error={s.error} what={tr('species.thisSpecies')} />}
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
          <div className="page-tab"><span className="tab-num">P12</span><span className="page-title">{tr('species.species')}</span>{sp.rank && sp.rank !== 'Species' && <span className="pill">{sp.rank}</span>}</div>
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
              {sp.cultivar_of && <span>{tr('species.cultivarOf')} <Link to={`/species/${encodeURIComponent(sp.cultivar_of)}`}>{sp.cultivar_of}</Link></span>}
            </div>
            <div className="chips" style={{ marginTop: 14 }}>
              <OriginPill alien={sp.alien_type} endemic={sp.is_endemic} />
              {sp.redlist && <span className="pill">{tr('species.redList')} {sp.redlist}</span>}
              {d.community && <Link className="pill slate" to="/graph-ml">{tr('species.community')} {d.community.id}{d.community.size ? tr('species.communitySize', { count: d.community.size }) : ''}</Link>}
            </div>
          </div>
          <div className="card" style={{ minWidth: 260 }}>
            <dl className="kv">
              <dt>{tr('species.taxonID')}</dt><dd className="mono">{sp.taxon_id}</dd>
              <dt>{tr('species.alsoCalled')}</dt><dd>{sp.alt_labels?.length ? sp.alt_labels.join(', ') : '—'}</dd>
              <dt>{tr('species.synonyms')}</dt><dd>{sp.synonyms?.length ? <span className="sci">{sp.synonyms.slice(0, 4).join('; ')}</span> : '—'}</dd>
              <dt>{tr('species.links')}</dt>
              <dd className="chips">
                {!sp.taxon_id.startsWith('cv:') && <a href={`https://taicol.tw/zh-hant/taxon/${sp.taxon_id}`} target="_blank" rel="noreferrer">{tr('species.taicol')}</a>}
                {qid && <a href={`https://www.wikidata.org/wiki/${qid}`} target="_blank" rel="noreferrer">{tr('species.wikidata')} {qid}</a>}
                {sp.zh_label && <a href={`https://zh.wikipedia.org/wiki/${encodeURIComponent(sp.zh_label)}`} target="_blank" rel="noreferrer">{tr('species.wikipedia')}</a>}
              </dd>
              <dt>{tr('species.photo')}</dt>
              <dd>{photo ? <a href={photo} target="_blank" rel="noreferrer">{tr('species.viewPhoto')}</a> : sp.accepted_name ? <span className="muted">{tr('species.noPhotoOnFile')} <a href={`https://www.inaturalist.org/taxa/search?q=${encodeURIComponent(sp.accepted_name)}`} target="_blank" rel="noreferrer">{tr('species.searchINaturalist')}</a></span> : <span className="muted">{tr('species.noPhoto')}</span>}</dd>
            </dl>
          </div>
        </div>
      </header>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title={tr('species.description')}><div className="card"><Description id={sp.taxon_id} /></div></Section>
        <Section title={tr('species.traits')} sub={tr('species.eachFactWithTheSourceThat')}>
          {traits.length ? (
            <div className="table-wrap">
              <table className="t">
                <thead><tr><th>{tr('species.property')}</th><th>{tr('species.value')}</th><th>{tr('species.source2')}</th></tr></thead>
                <tbody>{traits.map((t, i) => <tr key={i}><td>{t.predicate_label ?? t.predicate}</td><td><span className={`pill ${t.source === 'inferred' ? 'amber' : 'green'}`}>{t.value_label ?? t.value}</span></td><td className="small">{SRC_NAME[t.source ?? ''] ?? t.source ?? '—'}</td></tr>)}</tbody>
              </table>
            </div>
          ) : <NoData>{tr('species.noTraitData')}</NoData>}
        </Section>
      </div>

      <Section title={tr('species.floweringAndFruiting')} sub={tr('species.monthsBySourceSourcesThatDisagree')}>
        <Phenology d={d} />
      </Section>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title={tr('species.whereItGrows')} sub={total ? tr('species.districtSummary', { records: fmt(total), districts: districts.length }) : undefined}>
          <div className="card">
            {districts.length ? districts.slice(0, 12).map((x) => <HBar key={x.city + x.district} label={`${x.district}`} value={x.count} max={maxD} />) : <NoData>{tr('species.noStreetTreeRecords')}</NoData>}
            {districts.length > 12 && <p className="small muted" style={{ marginTop: 6, marginBottom: 0 }}>{tr.rich('species.moreDistricts', { count: districts.length - 12 })}</p>}
          </div>
        </Section>
        <Section title={tr('species.onTheNTUSTCampus')}>
          <div className="card">
            {d.campus?.length ? (
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {d.campus.map((c, i) => <li key={i}>{c.zone}{c.scene_ids?.length ? <> {tr.rich('species.panorama', { scenes: c.scene_ids.map((x) => <span key={x} className="pill" style={{ marginLeft: 4 }}>{x}</span>) })}</> : null}</li>)}
              </ul>
            ) : <NoData>{tr('species.notPlantedOnTheNTUSTCampus')}</NoData>}
            <p className="small" style={{ marginTop: 10, marginBottom: 0 }}><Link to="/campus">{tr('species.campusSpeciesAndVirtualTour')}</Link></p>
          </div>
        </Section>
      </div>

      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title={tr('species.similarSpecies')} sub={tr('species.node2vecNeighboursTrainedWithoutTaxonomyEdges')}>
          <div className="card">
            {d.similar?.length ? d.similar.slice(0, 8).map((x) => <HBar key={x.taxon_id} label={<Link to={`/species/${encodeURIComponent(x.taxon_id)}`}>{x.zh_label ?? x.taxon_id}</Link>} value={x.score ?? 0} max={1} display={typeof x.score === 'number' ? x.score.toFixed(2) : '—'} />) : <NoData>{tr('species.noSimilarSpeciesComputed')}</NoData>}
          </div>
        </Section>
        <Section title={tr('species.dataIssues')}>
          {d.issues?.length ? (
            <div className="stack">{d.issues.map((x, i) => <div key={i} className="card insight issue small"><span className="pill brick">{ISSUE_TEXT[x.type] ?? x.type}</span> {x.detail ?? ''}{x.sources?.length ? <span className="muted"> ({x.sources.join(', ')})</span> : null}</div>)}</div>
          ) : <NoData>{tr('species.noDataIssuesAboutThisSpecies')}</NoData>}
        </Section>
      </div>

      <Section title={tr('species.knowledgeGraphNeighbourhood')} sub={tr('species.clickARelatedSpeciesToOpen')}>
        <GraphView elements={d.graph ?? {}} height={440} center={(d.graph?.nodes ?? []).map((n) => (n as { data?: { id: string } }).data?.id ?? '').find((x) => x.endsWith(sp.taxon_id))} />
        <Legend types={['Taxon', 'Place', 'Trait', 'Month', 'Source', 'DataIssue']} />
      </Section>

      <Section title={tr('species.sources')}>
        <div className="chips">{(sp.sources ?? []).length ? (sp.sources ?? []).map((x) => <span className="pill" key={x}>{SRC_NAME[x] ?? x}</span>) : <span className="muted">—</span>}</div>
      </Section>
      <How>
        <p>{tr.rich('species.how', { link: <span className="mono">/species/{sp.taxon_id}</span> })}</p>
      </How>
    </>
  )
}
