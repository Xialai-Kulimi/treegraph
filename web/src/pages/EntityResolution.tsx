import { useT, useLang } from '../i18n'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

export default function EntityResolution() {
  const tr = useT()
  const { lang } = useLang()
  const METHOD: Record<string, string> = { sci: tr('entityResolution.scientificName'), zh: tr('entityResolution.chineseName'), wiki: tr('entityResolution.wikipediaRedirect') }
  const s = useAsync(() => api.merges(), [])
  const [q, setQ] = useState('')
  const [method, setMethod] = useState('')
  const merges = useMemo(() => s.data?.merges ?? [], [s.data])
  const resolved = merges.filter((m) => m.result === 'resolved')
  const taxa = new Set(resolved.map((m) => m.taxon_id))
  const spellings = new Set(resolved.map((m) => `${m.raw_name}|${m.raw_sci ?? ''}`))
  const filtered = useMemo(() => {
    const t = q.trim().toLowerCase()
    return merges.filter((m) =>
      (!method || m.method === method) &&
      (!t || [m.raw_name, m.raw_sci, m.normalized, m.taxon_id, m.source].some((x) => (x ?? '').toLowerCase().includes(t))))
  }, [merges, q, method])

  return (
    <>
      <PageHeader
        page="entity-resolution"
        lede={<>{tr.rich('entityResolution.hero', { spellings: <N>{s.loading ? '…' : fmt(spellings.size)}</N>, species: <N>{s.loading ? '…' : fmt(taxa.size)}</N> })}</>}
        intro={tr('entityResolution.intro')}
      />
      <Load state={s} what={tr('entityResolution.mergeRecords')}>
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={fmt(merges.length)} label={tr('entityResolution.nameRecordsExamined')} />
              <Stat value={fmt(resolved.length)} label={tr('entityResolution.resolvedToATaiCOLTaxon')} />
              <Stat value={fmt(taxa.size)} label={tr('entityResolution.distinctSpeciesNodes')} />
              <Stat value={fmt(d.unresolved?.length ?? merges.length - resolved.length)} label={tr('entityResolution.leftUnresolved')} tone="brick" />
            </div>

            {(d.featured ?? []).slice(0, 1).map((f, i) => (
              <Section key={i} title={(lang === 'zh' ? f.title_zh : undefined) ?? f.title ?? tr('entityResolution.theTrap')} sub={tr('entityResolution.whyAChineseNameAloneIs')}>
                <div className="card" data-testid="featured-case">
                  <p style={{ maxWidth: '70ch' }}>{(lang === 'zh' ? f.explanation_zh : undefined) ?? f.explanation ?? tr('entityResolution.matchingByChineseNameAloneLinks')}</p>
                  <div className="featured">
                    <div className="side wrong">
                      <div className="k">{tr('entityResolution.matchedByChineseNameOnly')}</div>
                      <div className="n">{f.zh_only?.name ?? '—'}</div>
                      <div className="mono small">{f.zh_only?.taxon_id ?? '—'}</div>
                    </div>
                    <div className="side right">
                      <div className="k">{tr('entityResolution.matchedByScientificName')}</div>
                      <div className="n">{f.with_sci?.name ?? '—'}</div>
                      <div className="mono small">{f.with_sci?.taxon_id ? <Link to={`/species/${encodeURIComponent(f.with_sci.taxon_id)}`}>{f.with_sci.taxon_id}</Link> : '—'}</div>
                    </div>
                  </div>
                </div>
              </Section>
            ))}
            {!d.featured?.length && <Section title={tr('entityResolution.featuredCase')}><NoData>{tr('entityResolution.noFeaturedCaseRecorded')}</NoData></Section>}

            <Section
              title={tr('entityResolution.mergeRecords2')}
              sub={tr('entityResolution.recordCount', { shown: fmt(filtered.length), total: fmt(merges.length) })}
              right={
                <div className="row">
                  <input className="field" placeholder={tr('entityResolution.filterByNameIDOrSource')} value={q} onChange={(e) => setQ(e.target.value)} aria-label={tr('entityResolution.filterMerges')} />
                  <select className="field" value={method} onChange={(e) => setMethod(e.target.value)} aria-label={tr('entityResolution.matchMethod')}>
                    <option value="">{tr('entityResolution.allMethods')}</option>
                    <option value="sci">{tr('entityResolution.scientificName2')}</option>
                    <option value="zh">{tr('entityResolution.chineseName')}</option>
                    <option value="wiki">{tr('entityResolution.wikipediaRedirect')}</option>
                  </select>
                </div>
              }
            >
              <div className="table-wrap table-scroll">
                <table className="t">
                  <thead><tr><th>{tr('entityResolution.rawName')}</th><th>{tr('entityResolution.source')}</th><th>{tr('entityResolution.normalised')}</th><th>{tr('entityResolution.matchedBy')}</th><th>{tr('entityResolution.taxonID')}</th><th>{tr('entityResolution.result')}</th></tr></thead>
                  <tbody>
                    {filtered.slice(0, 400).map((m, i) => (
                      <tr key={i}>
                        <td>{m.raw_name}{m.raw_sci && <div className="sci small muted">{m.raw_sci}</div>}</td>
                        <td className="mono">{m.source}</td>
                        <td>{m.normalized ?? '—'}</td>
                        <td>{METHOD[m.method ?? ''] ?? m.method ?? '—'}</td>
                        <td className="mono">{m.taxon_id ? <Link to={`/species/${encodeURIComponent(m.taxon_id)}`}>{m.taxon_id}</Link> : '—'}</td>
                        <td>
                          <span className={`pill ${m.result === 'resolved' ? 'green' : 'brick'}`}>{m.result ?? '—'}</span>
                          {m.note && (m.note.length < 20 ? <span className="pill amber" style={{ marginLeft: 4 }}>{m.note}</span> : <div className="small muted" style={{ marginTop: 4, maxWidth: 320 }}>{m.note}</div>)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {filtered.length > 400 && <p className="small muted" style={{ marginTop: 6 }}>{tr('entityResolution.showingTheFirst400NarrowThe')}</p>}
            </Section>

            <Section title={tr('entityResolution.unresolvedNames')} sub={tr('entityResolution.noAcceptedTaiCOLTaxonWasFound')}>
              {d.unresolved?.length ? (
                <div className="chips">
                  {d.unresolved.map((u, i) => <span key={i} className="pill brick" title={u.note}>{u.raw_name}{u.raw_sci ? ` (${u.raw_sci})` : ''} <span className="muted">{u.source}</span></span>)}
                </div>
              ) : <NoData>{tr('entityResolution.everyNameWasResolved')}</NoData>}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>{tr.rich('entityResolution.how', { status: <span className="pill amber">{tr('entityResolution.notAccepted')}</span>, altLabel: <code>skos:altLabel</code> })}</p>
      </How>
    </>
  )
}
