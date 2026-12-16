import { api } from '../api'
import { useAsync, Load, Section, How, NoData, Stat, pct } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const mark = (v: boolean | null | undefined) => (v == null ? <span className="muted">—</span> : v ? <span className="ok" aria-label="correct">✓</span> : <span className="bad" aria-label="wrong">✗</span>)
const dash = (s: string | null | undefined) => (s ? s : '—')
const f2 = (v: number | null | undefined) => (typeof v === 'number' ? v.toFixed(2) : '—')

export default function Comparison() {
  const s = useAsync(() => api.comparison(), [])
  const sum = s.data?.summary ?? {}
  const n = s.data?.questions?.length ?? 0
  return (
    <>
      <PageHeader
        page="comparison"
        lede={sum.graphrag_correct != null ? <>On {n} questions, GraphRAG answered <N>{sum.graphrag_correct}</N> correctly and plain RAG <N>{sum.rag_correct ?? '—'}</N>, with faithfulness <N>{f2(sum.graphrag_faithfulness)}</N> against <N>{f2(sum.rag_faithfulness)}</N>.</> : <>Five questions, two retrievers, one model: where does the graph make the difference?</>}
        intro="The questions cover aggregation, multi-hop, class hierarchy and single-species description. Correctness is checked against a gold answer computed from the graph; faithfulness is the share of answer sentences that an LLM judge finds supported by the evidence each system retrieved. Winners and reasons are our own reading of the answers."
      />
      <Load state={s} what="the comparison">
        {(d) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={sum.graphrag_correct != null ? `${sum.graphrag_correct}/${n}` : '—'} label="GraphRAG correct" />
              <Stat value={sum.rag_correct != null ? `${sum.rag_correct}/${n}` : '—'} label="plain RAG correct" />
              <Stat value={typeof sum.graphrag_faithfulness === 'number' ? pct(sum.graphrag_faithfulness) : '—'} label="GraphRAG faithfulness" />
              <Stat value={typeof sum.rag_faithfulness === 'number' ? pct(sum.rag_faithfulness) : '—'} label="plain RAG faithfulness" />
            </div>
            <Section title="Question by question">
              {d.questions?.length ? (
                <div className="stack">
                  {d.questions.map((q, i) => (
                    <div className="card" key={q.id} data-testid="comparison-row">
                      <div className="row" style={{ marginBottom: 8 }}>
                        <span className="pill">Q{i + 1}</span>
                        <strong style={{ fontSize: 16 }}>{q.question_en}</strong>
                        {q.question_zh && <span className="muted">{q.question_zh}</span>}
                        <span className="spacer" />
                        {q.winner && <span className={`pill ${/graph/i.test(q.winner) ? 'green' : /rag/i.test(q.winner) ? 'slate' : ''}`}>Winner: {q.winner}</span>}
                      </div>
                      <div className="table-wrap">
                        <table className="t">
                          <thead><tr><th style={{ width: '16%' }}></th><th>Answer</th><th className="num" style={{ width: 80 }}>Correct</th><th className="num" style={{ width: 110 }}>Faithfulness</th></tr></thead>
                          <tbody>
                            <tr><td><strong>Gold</strong></td><td>{dash(q.gold)}</td><td></td><td></td></tr>
                            <tr><td>Plain RAG</td><td className="small">{dash(q.rag?.answer)}</td><td className="num">{mark(q.rag?.correct)}</td><td className="num">{f2(q.faithfulness?.rag)}</td></tr>
                            <tr><td>GraphRAG</td><td className="small">{dash(q.graphrag?.answer)}</td><td className="num">{mark(q.graphrag?.correct)}</td><td className="num">{f2(q.faithfulness?.graphrag)}</td></tr>
                          </tbody>
                        </table>
                      </div>
                      <div className="grid two" style={{ marginTop: 12 }}>
                        <div><div className="label-sm" style={{ marginTop: 0 }}>Why this result</div><div className="small">{dash(q.reason)}</div></div>
                        <div><div className="label-sm" style={{ marginTop: 0 }}>What the ontology contributed</div><div className="small">{dash(q.ontology_role)}</div></div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : <NoData>No questions evaluated yet</NoData>}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>Both systems use the same local model. Plain RAG’s corpus holds source facts only — no inferred triples — so the comparison tests whether structure and reasoning help, not whether one side saw more data. Try any of these questions live on the Ask page.</p>
      </How>
    </>
  )
}
