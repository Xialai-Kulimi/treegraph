import { useT } from '../i18n'
import { api } from '../api'
import { useAsync, Load, fmt, Section, How, NoData } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

export default function Sources() {
  const tr = useT()
  const NAMES: Record<string, string> = {
    taipei: tr('sources.taipeiCityStreetTreeInventory'),
    newtaipei: tr('sources.newTaipeiCityStreetTreeInventory'),
    forestry: tr('sources.forestryAgencyNativeTreePlatform'),
    campus: tr('sources.ntustCampusPlantGuide'),
    taicol: tr('sources.taicolCatalogueOfLifeInTaiwan'),
    wikidata: tr('sources.wikidata'),
    wikipedia: tr('sources.chineseWikipedia'),
    inaturalist: tr('sources.inaturalist'),
  }
  const s = useAsync(() => api.sources(), [])
  const sources = s.data?.sources ?? []
  const totalRows = sources.reduce((a, x) => a + (x.rows ?? 0), 0)
  return (
    <>
      <PageHeader
        page="sources"
        lede={<>{tr.rich('sources.hero', { sources: <N>{s.loading ? '…' : sources.length}</N>, rows: <N>{s.loading ? '…' : fmt(totalRows)}</N> })}</>}
        intro={tr('sources.intro')}
      />
      <Load state={s} what={tr('sources.sources')}>
        {(d) => (
          <>
            <Section title={tr('sources.datasets')}>
              <div className="table-wrap">
                <table className="t">
                  <thead><tr><th>{tr('sources.source')}</th><th className="num">{tr('sources.rows')}</th><th className="num">{tr('sources.fields')}</th><th>{tr('sources.licence')}</th><th>{tr('sources.fetched')}</th></tr></thead>
                  <tbody>
                    {(d.sources ?? []).map((x) => (
                      <tr key={x.name}>
                        <td><strong>{NAMES[x.name] ?? x.name}</strong> <span className="muted mono">{x.name}</span></td>
                        <td className="num">{fmt(x.rows)}</td>
                        <td className="num">{fmt(x.fields?.length)}</td>
                        <td>{x.license ?? '—'}</td>
                        <td className="mono">{x.fetched_at ? x.fetched_at.slice(0, 16).replace('T', ' ') : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Section>

            <Section title={tr('sources.oneRawRecordPerSource')} sub={tr('sources.verbatimFromTheDownloadedFileField')}>
              <div className="grid two">
                {(d.sources ?? []).map((x) => {
                  const sample = d.samples?.[x.name]
                  return (
                    <div className="card" key={x.name}>
                      <div className="card-title">{NAMES[x.name] ?? x.name}</div>
                      <div className="chips" style={{ marginBottom: 10 }}>
                        <span className="pill">{fmt(x.rows)} {tr('sources.rows2')}</span>
                        <span className="pill">{x.license ?? tr('sources.licenceUnknown')}</span>
                      </div>
                      {sample ? <pre className="raw mono">{JSON.stringify(sample, null, 2)}</pre> : <NoData>{tr('sources.noSampleRecord')}</NoData>}
                      {x.fields && x.fields.length > 0 && (
                        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>{tr.rich('sources.fieldsList', { fields: <span className="mono">{x.fields.length > 14 ? tr('sources.moreFields', { fields: x.fields.slice(0, 12).join(', '), count: x.fields.length - 12 }) : x.fields.join(', ')}</span> })}</p>
                      )}
                    </div>
                  )
                })}
              </div>
            </Section>

            <Section title={tr('sources.sourceAbbreviationsUsedInTheOntology')} sub={tr('sources.eachPropertyAndFactInThe')}>
              {d.abbreviations?.length ? (
                <div className="table-wrap">
                  <table className="t">
                    <thead><tr><th>{tr('sources.abbreviation')}</th><th>{tr('sources.whatItIs')}</th><th>{tr('sources.howWeObtainIt')}</th></tr></thead>
                    <tbody>{d.abbreviations.map((a) => <tr key={a.abbr}><td><strong>{a.abbr}</strong></td><td>{a.what}</td><td>{a.how}</td></tr>)}</tbody>
                  </table>
                </div>
              ) : <NoData />}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>{tr('sources.governmentInventoriesAreDownloadedAsCSV')}</p>
      </How>
    </>
  )
}
