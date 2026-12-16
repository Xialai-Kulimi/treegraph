import { useT } from '../i18n'
import type { Triple } from '../api'
import { shortIri } from './common'

export default function TripleList({ triples, cite = true }: { triples: Triple[]; cite?: boolean }) {
  const tr = useT()
  if (!triples.length) return <div className="nodata">{tr('tripleList.noTriples')}</div>
  return (
    <ol className="triples">
      {triples.map((t, i) => (
        <li key={i} className={`triple${t.inferred ? ' inferred' : ''}`} data-inferred={t.inferred ? 'true' : 'false'}>
          <span className="cite">{cite ? `[t${i + 1}]` : t.inferred ? tr('tripleList.inferred') : ''}</span>
          <span>
            {shortIri(t.s)} <span className="p">{shortIri(t.p)}</span> {shortIri(t.o)}
            <span className="src">{t.inferred ? tr('tripleList.inferredByReasoner') : t.source ? tr('tripleList.source', { name: t.source }) : ''}</span>
          </span>
        </li>
      ))}
    </ol>
  )
}
