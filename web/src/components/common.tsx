import { useT } from '../i18n'
import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, errorText } from '../api'

export interface Async<T> { data: T | null; error: Error | null; loading: boolean }

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): Async<T> {
  const [state, setState] = useState<Async<T>>({ data: null, error: null, loading: true })
  useEffect(() => {
    let live = true
    setState((s) => ({ data: s.data, error: null, loading: true }))
    fn().then(
      (data) => live && setState({ data, error: null, loading: false }),
      (error) => live && setState({ data: null, error, loading: false }),
    )
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps)
  return state
}

export const fmt = (n: unknown, digits = 0): string => {
  if (typeof n !== 'number' || Number.isNaN(n)) return '—'
  return n.toLocaleString(typeof document === 'undefined' ? 'en' : document.documentElement.lang, { maximumFractionDigits: digits, minimumFractionDigits: digits })
}
export const pct = (n: unknown, digits = 0): string => (typeof n === 'number' ? `${(n * 100).toFixed(digits)}%` : '—')

export function Loading({ what }: { what?: string }) {
  const tr = useT()
  return <div className="loading" role="status">{what ?? tr('common.loading')}…</div>
}

export function ErrorBox({ error, what }: { error: Error; what?: string }) {
  const tr = useT()
  const notReady = error instanceof ApiError && (error.status === 404 || error.status === 503)
  if (notReady) return <NoData>{what ? tr('common.notReady', { resource: what }) : tr('common.noData')} {tr('common.thisArtifactHasNotBeenGenerated')}</NoData>
  return <div className="errorbox">{tr('common.couldNotLoad', { resource: what ?? tr('common.thisSection'), message: errorText(error, tr) })}</div>
}

export function NoData({ children }: { children?: ReactNode }) {
  const tr = useT()
  return <div className="nodata">{children ?? tr('common.noData')}</div>
}

/** Renders loading / error / content for one async resource. */
export function Load<T>({ state, what, children }: { state: Async<T>; what?: string; children: (d: T) => ReactNode }) {
  const tr = useT()
  if (state.loading && !state.data) return <Loading what={what ? tr('common.loadingResource', { resource: what }) : tr('common.loading')} />
  if (state.error) return <ErrorBox error={state.error} what={what} />
  if (!state.data) return <NoData />
  return <>{children(state.data)}</>
}

export function Section({ title, sub, right, children, id }: { title: string; sub?: ReactNode; right?: ReactNode; children: ReactNode; id?: string }) {
  return (
    <section className="section" id={id}>
      <div className="section-head">
        <div>
          <h2 className="section-title">{title}</h2>
          {sub && <div className="section-sub">{sub}</div>}
        </div>
        {right}
      </div>
      {children}
    </section>
  )
}

export function How({ children }: { children: ReactNode }) {
  const tr = useT()
  return (
    <aside className="how">
      <strong>{tr('common.howThisWorks')}</strong>
      {children}
    </aside>
  )
}

export function Stat({ value, label, tone }: { value: ReactNode; label: ReactNode; tone?: 'amber' | 'brick' }) {
  return (
    <div className={`stat ${tone ?? ''}`}>
      <div className="v">{value}</div>
      <div className="l">{label}</div>
    </div>
  )
}

export function SpeciesName({ zh, sci, id }: { zh?: string; sci?: string; id?: string | null }) {
  const body = (
    <>
      {zh ?? id ?? '—'}
      {sci && <> <span className="sci">{sci}</span></>}
    </>
  )
  return id ? <Link to={`/species/${encodeURIComponent(id)}`}>{body}</Link> : <span>{body}</span>
}

export function HBar({ label, value, max, display, tone }: { label: ReactNode; value: number; max: number; display?: string; tone?: 'brick' }) {
  const w = max > 0 ? Math.max(0, Math.min(100, (value / max) * 100)) : 0
  return (
    <div className="hbar">
      <div className="k">{label}</div>
      <div className="track"><div className={`fill ${tone ?? ''}`} style={{ width: `${w}%` }} /></div>
      <div className="v">{display ?? fmt(value)}</div>
    </div>
  )
}

/** Shorten an IRI or CURIE for display. */
export function shortIri(iri: unknown): string {
  if (typeof iri !== 'string') return String(iri ?? '')
  return iri
    .replace('https://treegraph.kulimi.tw/ontology#', 'tg:')
    .replace('https://treegraph.kulimi.tw/id/', 'id:')
    .replace('http://www.w3.org/2000/01/rdf-schema#', 'rdfs:')
    .replace('http://www.w3.org/1999/02/22-rdf-syntax-ns#', 'rdf:')
    .replace('http://www.w3.org/2004/02/skos/core#', 'skos:')
    .replace('http://www.w3.org/2002/07/owl#', 'owl:')
    .replace('http://www.wikidata.org/entity/', 'wd:')
}

export function taxonFromIri(id: string | undefined | null): string | null {
  if (!id) return null
  const m = id.match(/(?:^|\/)(t\d{7})$/) ?? id.match(/species\/((?:cv:|cv%3A)[^/]+)$/)
  return m ? decodeURIComponent(m[1]) : null
}

const ORIGIN_KEYS: Record<string, 'origin.native' | 'origin.naturalized' | 'origin.invasive' | 'origin.cultured'> = {
  native: 'origin.native', naturalized: 'origin.naturalized', invasive: 'origin.invasive', cultured: 'origin.cultured',
}

export function OriginPill({ alien, endemic }: { alien?: string; endemic?: boolean }) {
  const tr = useT()
  return (
    <>
      {endemic && <span className="pill green">{tr('common.endemicToTaiwan')}</span>}
      {alien && <span className={`pill ${alien === 'native' ? 'green' : alien === 'invasive' ? 'brick' : 'slate'}`}>{ORIGIN_KEYS[alien] ? tr(ORIGIN_KEYS[alien]) : alien[0].toUpperCase() + alien.slice(1)}</span>}
    </>
  )
}
