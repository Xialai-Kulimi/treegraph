import Answer from '../components/Answer'
import { useT } from '../i18n'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, errorText, STATIC, type AskGraph, type AskRag, type Preset } from '../api'
import { useAsync, Section, How, NoData, Loading, shortIri, taxonFromIri } from '../components/common'
import PageHeader from '../components/PageHeader'
import TripleList from '../components/TripleList'

type Res<T> = { loading: boolean; data?: T; error?: Error }

function entityView(e: unknown, i: number) {
  if (typeof e === 'string') {
    const tid = taxonFromIri(e)
    return tid ? <Link key={i} to={`/species/${encodeURIComponent(tid)}`} className="pill green">{shortIri(e)}</Link> : <span key={i} className="pill green">{shortIri(e)}</span>
  }
  const o = (e ?? {}) as Record<string, unknown>
  const label = String(o.label ?? o.zh_label ?? o.name ?? o.mention ?? o.iri ?? o.id ?? '?')
  const tid = (o.taxon_id as string | undefined) ?? taxonFromIri(String(o.iri ?? o.id ?? ''))
  return tid ? <Link key={i} to={`/species/${encodeURIComponent(tid)}`} className="pill green">{label}</Link> : <span key={i} className="pill green">{label}</span>
}

function hopView(h: unknown): string {
  if (typeof h === 'string') return shortIri(h)
  if (Array.isArray(h)) return h.map(hopView).join(' → ')
  const o = (h ?? {}) as Record<string, unknown>
  return String(o.label ?? o.zh_label ?? (o.s && o.p && o.o ? `${shortIri(o.s)} ${shortIri(o.p)} ${shortIri(o.o)}` : shortIri(o.id ?? JSON.stringify(h))))
}

function Cached({ on }: { on?: boolean }) {
  const tr = useT()
  return on ? <span className="pill cached" data-testid="cached-pill" title={tr('ask.answerServedFromThePrecomputedCache')}>{tr('ask.cached')}</span> : null
}

function RagCol({ r }: { r: Res<AskRag> | null }) {
  const tr = useT()
  return (
    <div className="ask-col rag" data-testid="col-rag">
      <div className="row"><h3>{tr('ask.plainRAG')}</h3><span className="spacer" /><Cached on={r?.data?.cached} /></div>
      <p className="small muted" style={{ margin: '4px 0 0' }}>{tr('ask.retrievesTheMostSimilarTextChunks')}</p>
      {!r ? <div className="nodata" style={{ marginTop: 16 }}>{tr('ask.askAQuestionToSeeThe')}</div>
        : r.loading ? <Loading what={tr('ask.retrievingAndAnswering')} />
        : r.error ? <div className="errorbox" style={{ marginTop: 14 }}>{STATIC ? errorText(r.error, tr) : tr('ask.answerError', { message: errorText(r.error, tr) })}</div>
        : r.data?.status === 'model_unavailable' ? <div className="notice" style={{ marginTop: 14 }}>{tr('ask.warming')}</div>
        : (
          <>
            <div className="answer"><Answer text={r.data?.answer || tr('ask.noAnswerReturned')} /></div>
            <div className="label-sm">{tr('ask.retrievedChunks')}</div>
            {(r.data?.chunks ?? []).length ? (r.data?.chunks ?? []).map((c, i) => (
              <div className="chunk" key={c.id ?? i}>
                <div className="meta"><span>{c.source ?? c.id ?? tr('ask.chunk', { index: i + 1 })}</span><span>{tr('ask.score')} {typeof c.score === 'number' ? c.score.toFixed(3) : '—'}</span></div>
                {c.text}
              </div>
            )) : <NoData>{tr('ask.noChunksRetrieved')}</NoData>}
          </>
        )}
    </div>
  )
}

function GraphCol({ r }: { r: Res<AskGraph> | null }) {
  const tr = useT()
  const d = r?.data
  return (
    <div className="ask-col graphrag" data-testid="col-graphrag">
      <div className="row"><h3>{tr('ask.graphrag')}</h3><span className="spacer" /><Cached on={d?.cached} /></div>
      <p className="small muted" style={{ margin: '4px 0 0' }}>{tr('ask.linksEntitiesWritesSPARQLWalksThe')}</p>
      {!r ? <div className="nodata" style={{ marginTop: 16 }}>{tr('ask.askAQuestionToSeeThe2')}</div>
        : r.loading ? <Loading what={tr('ask.linkingEntitiesAndQueryingTheGraph')} />
        : r.error ? <div className="errorbox" style={{ marginTop: 14 }}>{STATIC ? errorText(r.error, tr) : tr('ask.answerError', { message: errorText(r.error, tr) })}</div>
        : d?.status === 'model_unavailable' ? <div className="notice" style={{ marginTop: 14 }}>{tr('ask.warming')}</div>
        : d?.status === 'no_entity' ? <div className="notice" style={{ marginTop: 14 }}>{tr('ask.noPlantInTheQuestionMatches')} {d.answer}</div>
        : (
          <>
            {d?.status === 'error' && <div className="errorbox" style={{ marginTop: 14 }}>{tr('ask.theGraphQueryFailed')}{d.answer ? `: ${d.answer}` : '.'}</div>}
            {d?.status !== 'error' && <div className="answer"><Answer text={d?.answer || tr('ask.noAnswerReturned')} /></div>}
            <div className="label-sm">{tr('ask.linkedEntities')}</div>
            {(d?.entities ?? []).length ? <div className="chips">{(d?.entities ?? []).map(entityView)}</div> : <NoData>{tr('ask.noEntitiesLinked')}</NoData>}
            <div className="label-sm">{tr('ask.generatedSPARQL')}</div>
            {d?.sparql ? <pre className="code">{d.sparql}</pre> : <NoData>{tr('ask.noQuery')}</NoData>}
            <div className="label-sm">{tr('ask.pathThroughTheGraph')}</div>
            {(d?.path ?? []).length ? (
              <div className="path">{(d?.path ?? []).map((h, i) => <span key={i} className="row" style={{ gap: 4 }}>{i > 0 && <span className="arr">→</span>}<span className="hop">{hopView(h)}</span></span>)}</div>
            ) : <NoData>{tr('ask.noPath')}</NoData>}
            <div className="label-sm">{tr('ask.triplesCitedInTheAnswer')}</div>
            <TripleList triples={d?.triples ?? []} />
          </>
        )}
    </div>
  )
}

export default function Ask({ demo }: { demo: boolean }) {
  const tr = useT()
  const presets = useAsync(() => api.presets(), [])
  const list: Preset[] = presets.data?.presets ?? []
  const [q, setQ] = useState('')
  const [presetId, setPresetId] = useState<number | undefined>()
  const [rag, setRag] = useState<Res<AskRag> | null>(null)
  const [graph, setGraph] = useState<Res<AskGraph> | null>(null)

  const preselected = useRef(false)
  useEffect(() => {
    if (!demo || preselected.current || !list.length) return
    preselected.current = true
    setQ(list[0].question_en); setPresetId(list[0].id)
  }, [demo, list])

  const ask = (question: string, pid?: number) => {
    if (!question.trim()) return
    setRag({ loading: true }); setGraph({ loading: true })
    api.askRag(question, pid).then((data) => setRag({ loading: false, data }), (e) => setRag({ loading: false, error: e }))
    api.askGraph(question, pid).then((data) => setGraph({ loading: false, data }), (e) => setGraph({ loading: false, error: e }))
  }
  const choose = (p: Preset) => { setQ(p.question_en); setPresetId(p.id); ask(p.question_en, p.id) }
  const submit = (e: FormEvent) => { e.preventDefault(); ask(q, list.find((p) => p.question_en === q)?.id ?? presetId) }

  return (
    <>
      <PageHeader
        page="ask"
        lede={tr('ask.lede')}
        intro={tr('ask.intro')}
      />
      <Section title={tr('ask.askTheGraph')} sub={tr('ask.pickAPresetOrTypeYour')}>
        <form className="ask-form" onSubmit={submit}>
          <input className="field" value={q} onChange={(e) => { setQ(e.target.value); setPresetId(undefined) }} placeholder={STATIC ? tr('ask.chooseOneOfThePresetQuestions') : tr('ask.eGWhichNativeTreesOn')} aria-label={tr('ask.question')} disabled={STATIC} />
          <button className="btn primary" type="submit" disabled={!q.trim()}>{tr('ask.askBoth')}</button>
        </form>
        {STATIC && <div className="notice" style={{ marginTop: 10 }}>{tr('ask.thisIsTheOfflineCopyOf')}</div>}
        <div className="presets" data-testid="presets">
          {presets.loading ? <Loading what={tr('ask.loadingPresets')} /> : list.length ? list.map((p, i) => (
            <button key={p.id} className={`btn preset${presetId === p.id ? ' active' : ''}${demo && i === 0 ? ' primary' : ''}`} onClick={() => choose(p)} data-testid={`preset-${i + 1}`}>
              <span><span className="pid">{tr('ask.q')}{i + 1}</span> {p.question_en}</span>
            </button>
          )) : <NoData>{tr('ask.noPresetQuestionsAvailable')}</NoData>}
        </div>
        <div className="ask-cols">
          <RagCol r={rag} />
          <GraphCol r={graph} />
        </div>
      </Section>
      <How>
        <p>{tr.rich('ask.how', { cached: <span className="pill cached">{tr('ask.cached')}</span> })}</p>
      </How>
    </>
  )
}
