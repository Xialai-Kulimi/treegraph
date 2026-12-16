import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const METHOD: Record<string, string> = { sci: 'scientific name', zh: 'Chinese name', wiki: 'Wikipedia redirect' }

export default function EntityResolution() {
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
        lede={<><N>{s.loading ? '…' : fmt(spellings.size)}</N> different spellings across sources collapse into <N>{s.loading ? '…' : fmt(taxa.size)}</N> species nodes, each keyed by its TaiCOL taxon ID.</>}
        intro="A tree is the same entity whether a source writes 臺灣欒樹 or 台灣欒樹, uses an outdated Latin name or adds the author. We match the scientific name first, and fall back to the Chinese name only when no scientific name is given."
      />
      <Load state={s} what="merge records">
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={fmt(merges.length)} label="name records examined" />
              <Stat value={fmt(resolved.length)} label="resolved to a TaiCOL taxon" />
              <Stat value={fmt(taxa.size)} label="distinct species nodes" />
              <Stat value={fmt(d.unresolved?.length ?? merges.length - resolved.length)} label="left unresolved" tone="brick" />
            </div>

            {(d.featured ?? []).slice(0, 1).map((f, i) => (
              <Section key={i} title={f.title ?? 'The 麵包樹 trap'} sub="Why a Chinese name alone is not an identifier.">
                <div className="card" data-testid="featured-case">
                  <p style={{ maxWidth: '70ch' }}>{f.explanation ?? 'Matching by Chinese name alone links the tree to the wrong taxon; matching by scientific name finds the right one.'}</p>
                  <div className="featured">
                    <div className="side wrong">
                      <div className="k">Matched by Chinese name only</div>
                      <div className="n">{f.zh_only?.name ?? '—'}</div>
                      <div className="mono small">{f.zh_only?.taxon_id ?? '—'}</div>
                    </div>
                    <div className="side right">
                      <div className="k">Matched by scientific name</div>
                      <div className="n">{f.with_sci?.name ?? '—'}</div>
                      <div className="mono small">{f.with_sci?.taxon_id ? <Link to={`/species/${encodeURIComponent(f.with_sci.taxon_id)}`}>{f.with_sci.taxon_id}</Link> : '—'}</div>
                    </div>
                  </div>
                </div>
              </Section>
            ))}
            {!d.featured?.length && <Section title="Featured case"><NoData>No featured case recorded</NoData></Section>}

            <Section
              title="Merge records"
              sub={`${fmt(filtered.length)} of ${fmt(merges.length)} records`}
              right={
                <div className="row">
                  <input className="field" placeholder="Filter by name, ID or source" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Filter merges" />
                  <select className="field" value={method} onChange={(e) => setMethod(e.target.value)} aria-label="Match method">
                    <option value="">All methods</option>
                    <option value="sci">Scientific name</option>
                    <option value="zh">Chinese name</option>
                    <option value="wiki">Wikipedia redirect</option>
                  </select>
                </div>
              }
            >
              <div className="table-wrap table-scroll">
                <table className="t">
                  <thead><tr><th>Raw name</th><th>Source</th><th>Normalised</th><th>Matched by</th><th>Taxon ID</th><th>Result</th></tr></thead>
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
              {filtered.length > 400 && <p className="small muted" style={{ marginTop: 6 }}>Showing the first 400; narrow the filter to see the rest.</p>}
            </Section>

            <Section title="Unresolved names" sub="No accepted TaiCOL taxon was found; these stay out of the core graph.">
              {d.unresolved?.length ? (
                <div className="chips">
                  {d.unresolved.map((u, i) => <span key={i} className="pill brick" title={u.note}>{u.raw_name}{u.raw_sci ? ` (${u.raw_sci})` : ''} <span className="muted">{u.source}</span></span>)}
                </div>
              ) : <NoData>Every name was resolved</NoData>}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>Names are normalised first (see Cleaning), then looked up in the TaiCOL API. A record marked <span className="pill amber">not-accepted</span> used a synonym that TaiCOL maps to the accepted name; the graph keeps the old name as <code>skos:altLabel</code> and flags it on the Discoveries page.</p>
      </How>
    </>
  )
}
