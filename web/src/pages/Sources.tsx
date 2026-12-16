import { api } from '../api'
import { useAsync, Load, fmt, Section, How, NoData } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const NAMES: Record<string, string> = {
  taipei: 'Taipei City street-tree inventory (臺北市行道樹)',
  newtaipei: 'New Taipei City street-tree inventory (新北市行道樹)',
  forestry: 'Forestry Agency native-tree platform (林業保育署)',
  campus: 'NTUST campus plant guide (台科大校園植物)',
  taicol: 'TaiCOL Catalogue of Life in Taiwan',
  wikidata: 'Wikidata',
  wikipedia: 'Chinese Wikipedia',
  inaturalist: 'iNaturalist',
}

export default function Sources() {
  const s = useAsync(() => api.sources(), [])
  const sources = s.data?.sources ?? []
  const totalRows = sources.reduce((a, x) => a + (x.rows ?? 0), 0)
  return (
    <>
      <PageHeader
        page="sources"
        lede={<>We start from <N>{s.loading ? '…' : sources.length}</N> raw datasets with <N>{s.loading ? '…' : fmt(totalRows)}</N> rows, shown here exactly as downloaded.</>}
        intro="Each card lists the size, fields, licence and fetch time of one source, then one record in its original form — before any cleaning."
      />
      <Load state={s} what="sources">
        {(d) => (
          <>
            <Section title="Datasets">
              <div className="table-wrap">
                <table className="t">
                  <thead><tr><th>Source</th><th className="num">Rows</th><th className="num">Fields</th><th>Licence</th><th>Fetched</th></tr></thead>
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

            <Section title="One raw record per source" sub="Verbatim from the downloaded file. Field names are the publisher’s own.">
              <div className="grid two">
                {(d.sources ?? []).map((x) => {
                  const sample = d.samples?.[x.name]
                  return (
                    <div className="card" key={x.name}>
                      <div className="card-title">{NAMES[x.name] ?? x.name}</div>
                      <div className="chips" style={{ marginBottom: 10 }}>
                        <span className="pill">{fmt(x.rows)} rows</span>
                        <span className="pill">{x.license ?? 'licence unknown'}</span>
                      </div>
                      {sample ? <pre className="raw mono">{JSON.stringify(sample, null, 2)}</pre> : <NoData>No sample record</NoData>}
                      {x.fields && x.fields.length > 0 && (
                        <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
                          Fields: <span className="mono">{x.fields.length > 14 ? `${x.fields.slice(0, 12).join(', ')} … +${x.fields.length - 12} more` : x.fields.join(', ')}</span>
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>
            </Section>

            <Section title="Source abbreviations used in the ontology" sub="Each property and fact in the graph names the source it came from.">
              {d.abbreviations?.length ? (
                <div className="table-wrap">
                  <table className="t">
                    <thead><tr><th>Abbreviation</th><th>What it is</th><th>How we obtain it</th></tr></thead>
                    <tbody>{d.abbreviations.map((a) => <tr key={a.abbr}><td><strong>{a.abbr}</strong></td><td>{a.what}</td><td>{a.how}</td></tr>)}</tbody>
                  </table>
                </div>
              ) : <NoData />}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>Government inventories are downloaded as CSV from the open-data portals. The Forestry Agency platform and the NTUST site are read by fetch scripts in the repository; we show short excerpts and link to the original pages rather than redistributing them.</p>
      </How>
    </>
  )
}
