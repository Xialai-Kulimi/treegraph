import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync, fmt, Section, How, ErrorBox } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

const PIPE: { n: string; t: string; d: string; to: string; cls?: string }[] = [
  { n: 'P1', t: 'Sources', d: '4 open datasets + references', to: '/sources' },
  { n: 'P2', t: 'Cleaning', d: 'normalise names, EDA', to: '/eda' },
  { n: 'P3', t: 'Entity resolution', d: 'TaiCOL taxon IDs', to: '/entity-resolution' },
  { n: 'P5', t: 'Ontology-guided extraction', d: 'LLM, schema-checked', to: '/construction' },
  { n: 'P4·P6', t: 'Knowledge graph', d: 'OWL + RDF store', to: '/ontology', cls: 'kg' },
  { n: 'P7', t: 'Reasoner', d: 'OWL RL + SHACL', to: '/reasoning', cls: 'reason' },
  { n: 'P8', t: 'GraphRAG', d: 'vs plain RAG', to: '/ask' },
  { n: 'P10', t: 'Graph ML', d: 'communities, node2vec', to: '/graph-ml' },
  { n: 'P12', t: 'Apps', d: 'species pages, campus tour', to: '/species/t0046305' },
]

export function Pipeline() {
  return (
    <div className="pipeline" data-testid="pipeline">
      {PIPE.map((p, i) => (
        <div className="pipe-step" key={p.t}>
          <Link to={p.to} className={`pipe-box ${p.cls ?? ''}`}>
            <div className="pn">{p.n}</div>
            <div className="pt">{p.t}</div>
            <div className="pd">{p.d}</div>
          </Link>
          {i < PIPE.length - 1 && <span className="pipe-arrow" aria-hidden="true">→</span>}
        </div>
      ))}
    </div>
  )
}

export default function Overview() {
  const stats = useAsync(() => api.stats(), [])
  const c = stats.data?.contributions ?? {}
  const v = (n: number | null | undefined) => (stats.loading ? '…' : fmt(n ?? undefined))
  const trees = (c.street_trees ?? 0) + (c.street_tree_groups ?? 0)

  const cards = [
    { v: v(c.species), t: 'One species list from four sources', d: `${v(c.sources)} sources merged onto TaiCOL taxon IDs, so 臺/台 spellings, old Latin names and cultivars become one node each.`, to: '/entity-resolution' },
    { v: v(c.classes), t: 'An OWL ontology with design reasons', d: `${v(c.classes)} classes, ${v(c.object_properties)} object and ${v(c.data_properties)} data properties, ${v(c.rules)} rules; SKOS, PROV and Darwin Core reused.`, to: '/ontology' },
    { v: v(c.triples), t: 'A reasoned knowledge graph', d: `${v(c.triples)} triples, of which ${v(c.inferred_triples)} were inferred by the reasoner and checked with SHACL.`, to: '/reasoning' },
    { v: c.graphrag_correct == null ? '—' : `${c.graphrag_correct}/${c.questions ?? '?'}`, t: 'GraphRAG against plain RAG', d: c.rag_correct == null ? 'Same corpus, same model, five questions; results appear when the comparison has run.' : `Same corpus and model: GraphRAG answered ${c.graphrag_correct} of ${c.questions}, plain RAG ${c.rag_correct}.`, to: '/comparison' },
    { v: v(c.issues), t: 'Discoveries in the data itself', d: `${v(c.issues)} data issues found by rules, ${v(c.communities)} trait communities and ${v(c.cross_family_groups)} cross-family groups from graph ML.`, to: '/discoveries' },
  ]

  return (
    <>
      <PageHeader
        page="overview"
        lede={<>A knowledge graph of Taiwan’s landscape and street trees — <N>{v(c.species)}</N> species, <N>{trees ? fmt(trees) : v(c.street_trees)}</N> trees, <N>{v(c.sources)}</N> sources, reasoned with OWL.</>}
        intro={<>Taipei and New Taipei publish tree inventories, the Forestry Agency describes native trees, and NTUST documents its campus. Each source names trees differently and none of them can answer a question that crosses the others. We joined them under one ontology so questions like “which native evergreen trees flower in spring and grow in Daan District?” have one answer with a traceable source.</>}
      />
      {stats.error && <div style={{ marginBottom: 24 }}><ErrorBox error={stats.error} what="live statistics" /></div>}

      <Section title="What the graph contributes" sub="Every number is counted from the graph when this page loads. Each card opens its evidence.">
        <div className="contrib">
          {cards.map((k) => (
            <Link className="card" to={k.to} key={k.t}>
              <div className="v">{k.v}</div>
              <div className="t">{k.t}</div>
              <div className="d">{k.d}</div>
              <div className="go">See the evidence</div>
            </Link>
          ))}
        </div>
      </Section>

      <Section title="How the system is built" sub="Click a step to open its page.">
        <div className="card"><Pipeline /></div>
      </Section>

      <div className="grid two">
        <Section title="Questions the graph answers">
          <ol className="questions">
            <li><strong>Aggregation.</strong> Which species are planted most often in each Taipei district?</li>
            <li><strong>Multi-hop.</strong> Which native trees on the NTUST campus also line Taipei streets, and when do they flower?</li>
            <li><strong>Class hierarchy.</strong> How many Moraceae trees does Taipei plant, counting every genus under the family?</li>
            <li><strong>Description.</strong> What does 榕樹 <span className="sci">Ficus microcarpa</span> look like, according to which source?</li>
            <li><strong>Discovery.</strong> Which trees share traits across unrelated families, and where do the sources contradict each other?</li>
          </ol>
        </Section>
        <Section title="Team">
          <div className="card">
            <p style={{ marginBottom: 6 }}><strong>Group 5</strong> — 曹禕中, 陳怡蓁, 廖子儀, 王怡璇</p>
            <p className="muted small" style={{ marginBottom: 10 }}>Final project, Data Mining and Knowledge Discovery, National Taiwan University of Science and Technology.</p>
            <Link to="/about">Data licences, limitations and related work</Link>
          </div>
        </Section>
      </div>

      <How>
        <p>The numbers come from <code>/api/stats</code>, which counts the live RDF store after reasoning. The pipeline runs end to end with one command; see the About page for how to rebuild it.</p>
      </How>
    </>
  )
}
