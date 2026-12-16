import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type SpeciesDetail } from '../api'
import { useAsync, Section, How, NoData, Loading, ErrorBox, originPill } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const ISTAGING = (import.meta.env.VITE_ISTAGING_URL as string | undefined) ?? ''
const SCENES = ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08']
const SCENE_NAMES: Record<string, string> = {
  S01: '行政大樓周邊 Around the Administration Building',
  S02: '行政大樓前方 In front of the Administration Building',
  S03: '大門口 Main gate',
  S04: '圖書館前方 In front of the Library',
  S05: '工程一館側邊 Beside Engineering Building I',
  S06: '館院草地四顆大樹 Four big trees on the lawn',
  S07: '館院前方人行道 Sidewalk in front of the buildings',
  S08: '館院草地 Lawn',
}
const PENDING = new Set(['S03', 'S04', 'S05'])

export default function Campus() {
  const s = useAsync(async () => {
    const { species = [] } = await api.species()
    const campus = species.filter((x) => x.campus)
    const details = await Promise.all(campus.map((x) => api.speciesDetail(x.taxon_id).catch(() => null)))
    return { campus, details: details.filter(Boolean) as SpeciesDetail[] }
  }, [])

  const zones = useMemo(() => {
    const m = new Map<string, SpeciesDetail[]>()
    for (const d of s.data?.details ?? []) {
      const zs = d.campus?.length ? d.campus.map((c) => c.zone) : ['Zone not recorded']
      for (const z of new Set(zs)) { if (!m.has(z)) m.set(z, []); m.get(z)!.push(d) }
    }
    return [...m.entries()].sort((a, b) => b[1].length - a[1].length)
  }, [s.data])

  const scenes = useMemo(() => {
    const m = new Map<string, { zones: Set<string>; species: SpeciesDetail[] }>()
    for (const sc of SCENES) m.set(sc, { zones: new Set(), species: [] })
    for (const d of s.data?.details ?? []) for (const c of d.campus ?? []) for (const sc of c.scene_ids ?? []) {
      if (!m.has(sc)) m.set(sc, { zones: new Set(), species: [] })
      const e = m.get(sc)!
      e.zones.add(c.zone)
      if (!e.species.includes(d)) e.species.push(d)
    }
    return [...m.entries()].sort((a, b) => a[0].localeCompare(b[0]))
  }, [s.data])

  return (
    <>
      <PageHeader
        page="campus"
        lede={<>The NTUST campus guide documents <N>{s.loading ? '…' : s.data?.campus.length ?? '—'}</N> species; each panorama hotspot in the virtual tour opens its species page.</>}
        intro={ISTAGING
          ? <>Open the <a href={ISTAGING} target="_blank" rel="noreferrer">iStaging virtual tour</a> and click a tree label to land on its page here.</>
          : <>The iStaging virtual tour is coming soon. Its hotspots will link to the species pages listed below.</>}
      />
      {s.loading ? <Loading what="Loading campus species" /> : s.error ? <ErrorBox error={s.error} what="campus species" /> : (
        <>
          <Section title="Species by campus zone" sub="Zones as written on the NTUST plant guide.">
            {zones.length ? (
              <div className="grid two">
                {zones.map(([zone, list]) => (
                  <div className="card" key={zone}>
                    <div className="card-title">{zone} <span className="muted small">({list.length})</span></div>
                    <ul style={{ margin: 0, paddingLeft: 18 }}>
                      {list.map((d) => (
                        <li key={d.species.taxon_id} style={{ marginBottom: 4 }}>
                          <Link to={`/species/${encodeURIComponent(d.species.taxon_id)}`}>{d.species.zh_label}</Link> <span className="sci muted">{d.species.accepted_name}</span> <span className="chips" style={{ display: 'inline-flex' }}>{originPill(d.species.alien_type, d.species.is_endemic)}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            ) : <NoData>No campus species in the graph</NoData>}
          </Section>

          <Section title="Panorama scenes" sub="Eight 360° scenes; S03–S05 stay empty until the team verifies which trees they show.">
            <div className="grid four">
              {scenes.map(([sc, e]) => (
                <div className="card scene" key={sc}>
                  <div className="row"><span className="sid">{sc}</span>{PENDING.has(sc) && <span className="pill amber">Pending verification</span>}</div>
                  <div className="small muted" style={{ margin: '4px 0 6px' }}>{SCENE_NAMES[sc]}{e.zones.size ? ` · ${[...e.zones].join(', ')}` : ''}</div>
                  {!PENDING.has(sc) && e.species.length ? (
                    <div className="chips">{e.species.map((d) => <Link key={d.species.taxon_id} className="pill green" to={`/species/${encodeURIComponent(d.species.taxon_id)}`}>{d.species.zh_label}</Link>)}</div>
                  ) : <div className="small muted">{PENDING.has(sc) ? 'Plants not yet assigned.' : 'No trees mapped yet.'}</div>}
                </div>
              ))}
            </div>
          </Section>

          <Section title="Virtual tour">
            <div className="card row">
              {ISTAGING ? <a className="btn primary" href={ISTAGING} target="_blank" rel="noreferrer">Open the iStaging tour</a> : <span className="pill amber">Coming soon</span>}
              <span className="small muted">Hotspot links use the stable address <span className="mono">/species/&lt;TaiCOL taxon ID&gt;</span>, e.g. <Link to="/species/t0046305">/species/t0046305</Link>.</span>
            </div>
          </Section>
        </>
      )}
      <How>
        <p>Campus species come from the NTUST General Affairs plant guide, matched to TaiCOL like every other source. Panorama scene IDs are annotated by the team; only verified scene–tree pairs are shown.</p>
      </How>
    </>
  )
}
