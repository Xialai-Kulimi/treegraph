import { useT } from '../i18n'
import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type EdaResponse } from '../api'
import { useAsync, Load, fmt, pct, Section, How, NoData } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import Chart, { hbarOption } from '../components/Chart'

function missingTop(d: EdaResponse, tr: ReturnType<typeof useT>) {
  const out: { name: string; value: number }[] = []
  for (const [src, fields] of Object.entries(d.missing_rates ?? {})) {
    const entries = Object.entries(fields)
    // New Taipei stores species in tree_1..tree_N columns — summarise them as one.
    const treeCols = entries.filter(([k]) => /^tree_\d+$/.test(k))
    if (treeCols.length > 3) {
      const avg = treeCols.reduce((a, [, v]) => a + v, 0) / treeCols.length
      out.push({ name: tr('eda.treeAverage', { source: src, columns: treeCols.length }), value: avg })
    }
    for (const [k, v] of entries) if (!/^tree_\d+$/.test(k) && v > 0) out.push({ name: `${src} · ${k}`, value: v })
  }
  return out.sort((a, b) => b.value - a.value).slice(0, 12)
}

function coverageItems(cov: Record<string, unknown> | undefined) {
  if (!cov) return []
  const items: { name: string; value: number }[] = []
  for (const [k, v] of Object.entries(cov)) {
    if (typeof v === 'number') items.push({ name: k, value: v > 1 ? v / 100 : v })
    else if (v && typeof v === 'object') {
      const o = v as Record<string, number>
      if (typeof o.rate === 'number') items.push({ name: k, value: o.rate })
      else if (typeof o.count === 'number' && typeof o.total === 'number' && o.total) items.push({ name: k, value: o.count / o.total })
    }
  }
  return items
}

export default function Eda() {
  const tr = useT()
  const STEP_TEXT: Record<string, string> = {
    normalize_zh: tr('eda.unifyChineseNamesSimplifiedToTraditional'),
    normalize_sci: tr('eda.stripAuthorsHybridSignsAndExtra'),
  }
  const s = useAsync(() => api.eda(), [])
  const d = s.data
  const top = useMemo(() => (d?.top_species ?? []).slice(0, 20).map((x) => ({ name: x.species_name, value: x.count })), [d])
  const districts = useMemo(() => Object.entries(d?.species_per_district ?? {}).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value), [d])
  const missing = useMemo(() => (d ? missingTop(d, tr) : []), [d, tr])
  const coverage = useMemo(() => coverageItems(d?.coverage), [d])
  const topShare = d?.top_species?.[0] && d.sources?.[0]?.rows ? d.top_species[0].count / d.sources[0].rows : null

  return (
    <>
      <PageHeader
        page="eda"
        lede={top[0] ? <>{tr.rich('eda.hero', { species: <N>{top[0].name}</N>, share: <N>{pct(topShare)}</N>, rows: <N>{fmt((d?.cleaning_steps ?? []).reduce((a, x) => a + (x.affected_rows ?? 0), 0))}</N> })}</> : <>{tr('eda.howTheRawDataLooksBefore')}</>}
        intro={tr('eda.intro')}
      />
      <Load state={s} what={tr('eda.edaResults')}>
        {(d) => (
          <>
            <Section title={tr('eda.cleaningSteps')} sub={tr('eda.eachStepWithARealBefore')}>
              {d.cleaning_steps?.length ? (
                <div className="table-wrap">
                  <table className="t">
                    <thead><tr><th>{tr('eda.step')}</th><th>{tr('eda.whatItDoes')}</th><th>{tr('eda.before')}</th><th>{tr('eda.after')}</th><th className="num">{tr('eda.rowsAffected')}</th></tr></thead>
                    <tbody>
                      {d.cleaning_steps.map((c) => (
                        <tr key={c.step}>
                          <td className="mono">{c.step}</td>
                          <td>{c.description ?? STEP_TEXT[c.step] ?? '—'}</td>
                          <td><span className="pill brick">{c.before_example ?? '—'}</span></td>
                          <td><span className="pill green">{c.after_example ?? '—'}</span></td>
                          <td className="num">{fmt(c.affected_rows)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : <NoData>{tr('eda.noCleaningStepsRecorded')}</NoData>}
            </Section>

            <div className="grid two">
              <Section title={tr('eda.top20SpeciesInTaipei')} sub={tr('eda.numberOfTreesInTheTaipei')}>
                <div className="card">{top.length ? <Chart option={hbarOption(top)} height={520} label={tr('eda.top20SpeciesBarChart')} /> : <NoData />}</div>
              </Section>
              <Section title={tr('eda.speciesPerDistrict')} sub={tr('eda.distinctCoreSpeciesInEachTaipei')}>
                <div className="card">{districts.length ? <Chart option={hbarOption(districts, { color: '#4f6d7a' })} height={520} label={tr('eda.speciesPerDistrictBarChart')} /> : <NoData />}</div>
              </Section>
            </div>

            <div className="grid two">
              <Section title={tr('eda.missingValues')} sub={tr('eda.shareOfEmptyCellsPerField')}>
                <div className="card">{missing.length ? <Chart option={hbarOption(missing, { color: '#a5452f', percent: true })} height={420} label={tr('eda.missingRateBarChart')} /> : <NoData>{tr('eda.noMissingValuesRecorded')}</NoData>}</div>
              </Section>
              <Section title={tr('eda.enrichmentCoverage')} sub={tr('eda.shareOfCoreSpeciesWithA')}>
                <div className="card">{coverage.length ? <Chart option={hbarOption(coverage, { color: '#7fa35b', percent: true })} height={420} label={tr('eda.coverageBarChart')} /> : <NoData>{tr('eda.noCoverageDataYetEnrichmentHas')}</NoData>}</div>
              </Section>
            </div>

            <Section title={tr('eda.limitations')}>
              <ul>
                <li>{tr('eda.newTaipeiPublishesSpeciesPerRoad')}</li>
                <li>{tr.rich('eda.districtLimitations', { link: <Link to="/entity-resolution">{tr('eda.entityResolution')}</Link> })}</li>
                <li>{tr('eda.inventoriesRecordPlantingNotNaturalOccurrence')}</li>
              </ul>
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>{tr.rich('eda.how', { file: <code>eda.json</code> })}</p>
      </How>
    </>
  )
}
