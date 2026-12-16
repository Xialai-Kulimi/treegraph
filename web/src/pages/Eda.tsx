import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { api, type EdaResponse } from '../api'
import { useAsync, Load, fmt, pct, Section, How, NoData } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import Chart, { hbarOption } from '../components/Chart'

const STEP_TEXT: Record<string, string> = {
  normalize_zh: 'Unify Chinese names: Simplified to Traditional, 台 to 臺, variant characters',
  normalize_sci: 'Strip authors, hybrid signs and extra spaces from scientific names',
}

function missingTop(d: EdaResponse) {
  const out: { name: string; value: number }[] = []
  for (const [src, fields] of Object.entries(d.missing_rates ?? {})) {
    const entries = Object.entries(fields)
    // New Taipei stores species in tree_1..tree_N columns — summarise them as one.
    const treeCols = entries.filter(([k]) => /^tree_\d+$/.test(k))
    if (treeCols.length > 3) {
      const avg = treeCols.reduce((a, [, v]) => a + v, 0) / treeCols.length
      out.push({ name: `${src} · tree_1…${treeCols.length} (avg)`, value: avg })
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
  const s = useAsync(() => api.eda(), [])
  const d = s.data
  const top = useMemo(() => (d?.top_species ?? []).slice(0, 20).map((x) => ({ name: x.species_name, value: x.count })), [d])
  const districts = useMemo(() => Object.entries(d?.species_per_district ?? {}).map(([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value), [d])
  const missing = useMemo(() => (d ? missingTop(d) : []), [d])
  const coverage = useMemo(() => coverageItems(d?.coverage), [d])
  const topShare = d?.top_species?.[0] && d.sources?.[0]?.rows ? d.top_species[0].count / d.sources[0].rows : null

  return (
    <>
      <PageHeader
        page="eda"
        lede={top[0] ? <>One species, <N>{top[0].name}</N>, makes up <N>{pct(topShare)}</N> of Taipei’s street trees; cleaning touched <N>{fmt((d?.cleaning_steps ?? []).reduce((a, x) => a + (x.affected_rows ?? 0), 0))}</N> rows.</> : <>How the raw data looks before and after cleaning.</>}
        intro="Cleaning normalises names so the same tree written two ways becomes one row. The charts below describe the cleaned data that feeds entity resolution."
      />
      <Load state={s} what="EDA results">
        {(d) => (
          <>
            <Section title="Cleaning steps" sub="Each step with a real before and after example from the data.">
              {d.cleaning_steps?.length ? (
                <div className="table-wrap">
                  <table className="t">
                    <thead><tr><th>Step</th><th>What it does</th><th>Before</th><th>After</th><th className="num">Rows affected</th></tr></thead>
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
              ) : <NoData>No cleaning steps recorded</NoData>}
            </Section>

            <div className="grid two">
              <Section title="Top 20 species in Taipei" sub="Number of trees in the Taipei inventory.">
                <div className="card">{top.length ? <Chart option={hbarOption(top)} height={520} label="Top 20 species bar chart" /> : <NoData />}</div>
              </Section>
              <Section title="Species per district" sub="Distinct core species in each Taipei district.">
                <div className="card">{districts.length ? <Chart option={hbarOption(districts, { color: '#4f6d7a' })} height={520} label="Species per district bar chart" /> : <NoData />}</div>
              </Section>
            </div>

            <div className="grid two">
              <Section title="Missing values" sub="Share of empty cells per field; fields with no gaps are omitted.">
                <div className="card">{missing.length ? <Chart option={hbarOption(missing, { color: '#a5452f', percent: true })} height={420} label="Missing rate bar chart" /> : <NoData>No missing values recorded</NoData>}</div>
              </Section>
              <Section title="Enrichment coverage" sub="Share of core species with a Wikipedia article, flowering data and a Wikidata QID.">
                <div className="card">{coverage.length ? <Chart option={hbarOption(coverage, { color: '#7fa35b', percent: true })} height={420} label="Coverage bar chart" /> : <NoData>No coverage data yet — enrichment has not run.</NoData>}</div>
              </Section>
            </div>

            <Section title="Limitations">
              <ul>
                <li>New Taipei publishes species per road segment, not per tree, so its counts are groups of trees rather than individuals.</li>
                <li>District rankings count only core species resolved to TaiCOL, so a few rare or unresolved names are left out (see <Link to="/entity-resolution">Entity Resolution</Link>).</li>
                <li>Inventories record planting, not natural occurrence; a species absent from a district may still grow there.</li>
              </ul>
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>The cleaning code applies OpenCC Simplified-to-Traditional conversion, a 臺/台 rule and author stripping, and counts every row it changed. The charts read <code>eda.json</code>, produced by the same pipeline run as the graph.</p>
      </How>
    </>
  )
}
