import { useT } from '../i18n'
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type SpeciesDetail } from '../api'
import { useAsync, Section, How, NoData, Loading, ErrorBox, OriginPill } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const ISTAGING = (import.meta.env.VITE_ISTAGING_URL as string | undefined) ?? ''
const SCENES = ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07', 'S08']
const PENDING = new Set<string>()  // every scene is annotated (team annotations, 2026-12-16)

export default function Campus() {
  const tr = useT()
  const SCENE_NAMES: Record<string, string> = {
    S01: tr('campus.aroundTheAdministrationBuilding'),
    S02: tr('campus.inFrontOfTheAdministrationBuilding'),
    S03: tr('campus.mainGate'),
    S04: tr('campus.inFrontOfTheLibrary'),
    S05: tr('campus.besideEngineeringBuildingI'),
    S06: tr('campus.fourBigTreesOnTheLawn'),
    S07: tr('campus.sidewalkInFrontOfTheBuildings'),
    S08: tr('campus.lawn'),
  }
  const s = useAsync(async () => {
    const { species = [] } = await api.species()
    const campus = species.filter((x) => x.campus)
    const details = await Promise.all(campus.map((x) => api.speciesDetail(x.taxon_id).catch(() => null)))
    return { campus, details: details.filter(Boolean) as SpeciesDetail[] }
  }, [])

  const zones = useMemo(() => {
    const m = new Map<string, SpeciesDetail[]>()
    for (const d of s.data?.details ?? []) {
      const zs = d.campus?.length ? d.campus.map((c) => c.zone) : [tr('campus.zoneNotRecorded')]
      for (const z of new Set(zs)) { if (!m.has(z)) m.set(z, []); m.get(z)!.push(d) }
    }
    return [...m.entries()].sort((a, b) => b[1].length - a[1].length)
  }, [s.data, tr])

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
        lede={<>{tr.rich('campus.hero', { count: <N>{s.loading ? '…' : s.data?.campus.length ?? '—'}</N> })}</>}
        intro={ISTAGING
          ? <>{tr.rich('campus.tourPrompt', { tour: <a href={ISTAGING} target="_blank" rel="noreferrer">{tr('campus.istagingVirtualTour')}</a> })}</>
          : <>{tr('campus.theIStagingVirtualTourIsComing')}</>}
      />
      {s.loading ? <Loading what={tr('campus.loadingCampusSpecies')} /> : s.error ? <ErrorBox error={s.error} what={tr('campus.campusSpecies')} /> : (
        <>
          <Section title={tr('campus.speciesByCampusZone')} sub={tr('campus.zonesAsWrittenOnTheNTUST')}>
            {zones.length ? (
              <div className="grid two">
                {zones.map(([zone, list]) => (
                  <div className="card" key={zone}>
                    <div className="card-title">{zone} <span className="muted small">({list.length})</span></div>
                    <ul style={{ margin: 0, paddingLeft: 18 }}>
                      {list.map((d) => (
                        <li key={d.species.taxon_id} style={{ marginBottom: 4 }}>
                          <Link to={`/species/${encodeURIComponent(d.species.taxon_id)}`}>{d.species.zh_label}</Link> <span className="sci muted">{d.species.accepted_name}</span> <span className="chips" style={{ display: 'inline-flex' }}><OriginPill alien={d.species.alien_type} endemic={d.species.is_endemic} /></span>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            ) : <NoData>{tr('campus.noCampusSpeciesInTheGraph')}</NoData>}
          </Section>

          <Section title={tr('campus.panoramaScenes')} sub={tr('campus.eight360ScenesS03S05Stay')}>
            <div className="grid four">
              {scenes.map(([sc, e]) => (
                <div className="card scene" key={sc}>
                  <div className="row"><span className="sid">{sc}</span>{PENDING.has(sc) && <span className="pill amber">{tr('campus.pendingVerification')}</span>}</div>
                  <div className="small muted" style={{ margin: '4px 0 6px' }}>{SCENE_NAMES[sc]}{e.zones.size ? ` · ${[...e.zones].join(', ')}` : ''}</div>
                  {!PENDING.has(sc) && e.species.length ? (
                    <div className="chips">{e.species.map((d) => <Link key={d.species.taxon_id} className="pill green" to={`/species/${encodeURIComponent(d.species.taxon_id)}`}>{d.species.zh_label}</Link>)}</div>
                  ) : <div className="small muted">{PENDING.has(sc) ? tr('campus.plantsNotYetAssigned') : tr('campus.noTreesMappedYet')}</div>}
                </div>
              ))}
            </div>
          </Section>

          <Section title={tr('campus.virtualTour')}>
            <div className="card row">
              {ISTAGING ? <a className="btn primary" href={ISTAGING} target="_blank" rel="noreferrer">{tr('campus.openTheIStagingTour')}</a> : <span className="pill amber">{tr('campus.comingSoon')}</span>}
              <span className="small muted">{tr('campus.hotspotLinksUseTheStableAddress')} <span className="mono">/species/&lt;{tr('campus.taxonId')}&gt;</span>{tr('campus.eG')} <Link to="/species/t0046305">/species/t0046305</Link>.</span>
            </div>
          </Section>
        </>
      )}
      <How>
        <p>{tr('campus.campusSpeciesComeFromTheNTUST')}</p>
      </How>
    </>
  )
}
