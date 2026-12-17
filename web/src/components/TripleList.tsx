import { useT } from '../i18n'
import type { Triple } from '../api'
import { shortIri } from './common'

export default function TripleList({ triples, cite = true }: { triples: Triple[]; cite?: boolean }) {
  const tr = useT()
  const labels: Record<string, string> = {
    'taipei': tr('dataset.taipei'),
    'newtaipei': tr('dataset.newtaipei'),
    'taicol': tr('dataset.taicol'),
    'campus': tr('dataset.campus'),
    'forestry': tr('dataset.forestry'),
    'wiki': tr('dataset.wiki'),
    'inaturalist': tr('dataset.inaturalist'),
    'wikidata': tr('dataset.wikidata'),
    'panorama': tr('dataset.panorama'),
    'istaging': tr('dataset.istaging'),
    'inferred': tr('dataset.inferred'),
    'asserted': tr('dataset.asserted'),
    'aggregate': tr('dataset.aggregate'),
    'query result': tr('dataset.query result'),
    'inventory': tr('dataset.inventory'),
    'campus-name': tr('dataset.campus-name'),
    'llm': tr('dataset.llm'),
    'llm:wiki': tr('dataset.llm:wiki'),
    'llm:forestry': tr('dataset.llm:forestry'),
    sparql: tr('dataset.query result'),
  }
  const sourceName = (source: string) => source.split(', ').map(id => labels[id] ?? id).join(tr('tripleList.separator'))
  if (!triples.length) return <div className="nodata">{tr('tripleList.noTriples')}</div>
  return (
    <ol className="triples">
      {triples.map((t, i) => (
        <li key={i} className={`triple${t.inferred ? ' inferred' : ''}`} data-inferred={t.inferred ? 'true' : 'false'}>
          <span className="cite">{cite ? `[t${i + 1}]` : t.inferred ? tr('tripleList.inferred') : ''}</span>
          <span>
            {shortIri(t.s)} <span className="p">{shortIri(t.p)}</span> {shortIri(t.o)}
            <span className="src">{t.inferred ? tr('tripleList.inferredByReasoner') : t.source ? tr('tripleList.source', { name: sourceName(t.source) }) : ''}</span>
          </span>
        </li>
      ))}
    </ol>
  )
}
