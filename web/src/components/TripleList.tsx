import type { Triple } from '../api'
import { shortIri } from './common'

export default function TripleList({ triples, cite = true }: { triples: Triple[]; cite?: boolean }) {
  if (!triples.length) return <div className="nodata">No triples</div>
  return (
    <ol className="triples">
      {triples.map((t, i) => (
        <li key={i} className={`triple${t.inferred ? ' inferred' : ''}`} data-inferred={t.inferred ? 'true' : 'false'}>
          <span className="cite">{cite ? `[t${i + 1}]` : t.inferred ? 'inferred' : ''}</span>
          <span>
            {shortIri(t.s)} <span className="p">{shortIri(t.p)}</span> {shortIri(t.o)}
            <span className="src">{t.inferred ? 'inferred by reasoner' : t.source ? `source: ${t.source}` : ''}</span>
          </span>
        </li>
      ))}
    </ol>
  )
}
