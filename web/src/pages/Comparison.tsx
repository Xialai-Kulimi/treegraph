import TripleList from '../components/TripleList'
import Answer from '../components/Answer'
import { useT } from '../i18n'
import { api } from '../api'
import { useAsync, Load, Section, How, NoData, Stat, pct } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const dash = (s: string | null | undefined) => (s ? s : '—')
const f2 = (v: number | null | undefined) => (typeof v === 'number' ? v.toFixed(2) : '—')

export default function Comparison() {
  const tr = useT()
  const mark = (v: boolean | null | undefined) => (v == null ? <span className="muted">—</span> : v ? <span className="ok" aria-label={tr('comparison.correct')}>✓</span> : <span className="bad" aria-label={tr('comparison.wrong')}>✗</span>)
  const s = useAsync(() => api.comparison(), [])
  const sum = s.data?.summary ?? {}
  const n = s.data?.questions?.length ?? 0
  const graded = s.data?.questions?.filter(q => q.graphrag?.correct != null).length ?? 0
  return (
    <>
      <PageHeader
        page="comparison"
        lede={sum.graphrag_correct != null ? <>{tr.rich('comparison.hero', { questions: n, graded, graphCorrect: <N>{sum.graphrag_correct}</N>, ragCorrect: <N>{sum.rag_correct ?? '—'}</N>, graphFaithfulness: <N>{f2(sum.graphrag_faithfulness)}</N>, ragFaithfulness: <N>{f2(sum.rag_faithfulness)}</N> })}</> : <>{tr('comparison.fiveQuestionsTwoRetrieversOneModel')}</>}
        intro={tr('comparison.intro')}
      />
      <Load state={s} what={tr('comparison.theComparison')}>
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={sum.graphrag_correct != null ? `${sum.graphrag_correct}/${graded}` : '—'} label={tr('comparison.graphragCorrect')} />
              <Stat value={sum.rag_correct != null ? `${sum.rag_correct}/${graded}` : '—'} label={tr('comparison.plainRAGCorrect')} />
              <Stat value={typeof sum.graphrag_faithfulness === 'number' ? pct(sum.graphrag_faithfulness) : '—'} label={tr('comparison.graphragFaithfulness')} />
              <Stat value={typeof sum.rag_faithfulness === 'number' ? pct(sum.rag_faithfulness) : '—'} label={tr('comparison.plainRAGFaithfulness')} />
            </div>
            <Section title={tr('comparison.questionByQuestion')}>
              {d.questions?.length ? (
                <div className="stack">
                  {d.questions.map((q, i) => (
                    <div className="card" key={q.id} data-testid="comparison-row">
                      <div className="row" style={{ marginBottom: 8 }}>
                        <span className="pill">{tr('comparison.q')}{i + 1}</span>
                        <strong style={{ fontSize: 16 }}>{q.question_en}</strong>
                        {q.question_zh && <span className="muted">{q.question_zh}</span>}
                        <span className="spacer" />
                        {q.winner && <span className={`pill ${/graph/i.test(q.winner) ? 'green' : /rag/i.test(q.winner) ? 'slate' : ''}`}>{tr('comparison.winner')} {q.winner}</span>}
                      </div>
                      <div className="table-wrap">
                        <table className="t">
                          <thead><tr><th style={{ width: '16%' }}></th><th>{tr('comparison.answer')}</th><th className="num" style={{ width: 80 }}>{tr('comparison.correct2')}</th><th className="num" style={{ width: 110 }}>{tr('comparison.faithfulness')}</th></tr></thead>
                          <tbody>
                            <tr><td><strong>{tr('comparison.gold')}</strong></td><td>{dash(q.gold)}</td><td></td><td></td></tr>
                            <tr><td>{tr('comparison.plainRAG')}</td><td className="small"><Answer text={dash(q.rag?.answer)} /></td><td className="num">{mark(q.rag?.correct)}</td><td className="num">{f2(q.faithfulness?.rag)}</td></tr>
                            <tr><td>{tr('comparison.graphrag')}</td><td className="small"><Answer text={dash(q.graphrag?.answer)} /></td><td className="num">{mark(q.graphrag?.correct)}</td><td className="num">{f2(q.faithfulness?.graphrag)}</td></tr>
                          </tbody>
                        </table>
                      </div>
                      {!!q.graphrag?.triples?.length && (
                        <details className="small">
                          <summary>{tr('ask.triplesCitedInTheAnswer')}</summary>
                          <TripleList triples={q.graphrag.triples} />
                        </details>
                      )}
                      <div className="grid two" style={{ marginTop: 12 }}>
                        <div><div className="label-sm" style={{ marginTop: 0 }}>{tr('comparison.whyThisResult')}</div><div className="small">{dash(q.reason)}</div></div>
                        <div><div className="label-sm" style={{ marginTop: 0 }}>{tr('comparison.whatTheOntologyContributed')}</div><div className="small">{dash(q.ontology_role)}</div></div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : <NoData>{tr('comparison.noQuestionsEvaluatedYet')}</NoData>}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>{tr('comparison.bothSystemsUseTheSameLocal')}</p>
      </How>
    </>
  )
}
