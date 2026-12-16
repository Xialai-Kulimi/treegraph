import { useT } from '../i18n'
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type SearchResult } from '../api'

export default function Search() {
  const tr = useT()
  const [q, setQ] = useState('')
  const [results, setResults] = useState<SearchResult[] | null>(null)
  const [open, setOpen] = useState(false)
  const [hl, setHl] = useState(0)
  const navigate = useNavigate()
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const term = q.trim()
    if (!term) { setResults(null); return }
    let live = true
    const t = setTimeout(() => {
      api.search(term).then((r) => live && (setResults(r.results ?? []), setHl(0))).catch(() => live && setResults([]))
    }, 180)
    return () => { live = false; clearTimeout(t) }
  }, [q])

  useEffect(() => {
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false) }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const pick = (r: SearchResult) => {
    navigate(`/species/${encodeURIComponent(r.taxon_id)}`)
    setQ(''); setOpen(false)
  }

  return (
    <div className="search" ref={box}>
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
      <input
        type="search" value={q} placeholder={tr('search.findASpeciesFicus')} aria-label={tr('search.searchSpecies')}
        onChange={(e) => { setQ(e.target.value); setOpen(true) }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (!results?.length) return
          if (e.key === 'ArrowDown') { e.preventDefault(); setHl((h) => Math.min(h + 1, results.length - 1)) }
          if (e.key === 'ArrowUp') { e.preventDefault(); setHl((h) => Math.max(h - 1, 0)) }
          if (e.key === 'Enter') { e.preventDefault(); pick(results[hl]) }
          if (e.key === 'Escape') setOpen(false)
        }}
      />
      {open && results && (
        <ul className="search-results" role="listbox">
          {results.length === 0 && <li className="empty">{tr.rich('search.noMatches', { query: q.trim() })}</li>}
          {results.map((r, i) => (
            <li key={r.taxon_id}>
              <button className={i === hl ? 'hl' : ''} onMouseEnter={() => setHl(i)} onClick={() => pick(r)} role="option" aria-selected={i === hl}>
                {r.zh_label} <span className="sci">{r.accepted_name}</span>
                {r.match && <span className="match">{r.match === 'name' ? tr('search.name') : r.match}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
