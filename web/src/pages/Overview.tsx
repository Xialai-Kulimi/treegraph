import { useT } from '../i18n'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { useAsync, fmt, pct, Section, How, ErrorBox } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'

export function Pipeline() {
  const tr = useT()
  const PIPE: { n: string; t: string; d: string; to: string; cls?: string }[] = [
    { n: 'P1', t: tr('overview.sources'), d: tr('overview.4OpenDatasetsReferences'), to: '/sources' },
    { n: 'P2', t: tr('overview.cleaning'), d: tr('overview.normaliseNamesEDA'), to: '/eda' },
    { n: 'P3', t: tr('overview.entityResolution'), d: tr('overview.taicolTaxonIDs'), to: '/entity-resolution' },
    { n: 'P5', t: tr('overview.ontologyGuidedExtraction'), d: tr('overview.llmSchemaChecked'), to: '/construction' },
    { n: 'P4·P6', t: tr('overview.knowledgeGraph'), d: tr('overview.owlRDFStore'), to: '/ontology', cls: 'kg' },
    { n: 'P7', t: tr('overview.reasoner'), d: tr('overview.owlRLSHACL'), to: '/reasoning', cls: 'reason' },
    { n: 'P8', t: tr('overview.graphrag'), d: tr('overview.vsPlainRAG'), to: '/ask' },
    { n: 'P10', t: tr('overview.graphML'), d: tr('overview.communitiesNode2vec'), to: '/graph-ml' },
    { n: 'P12', t: tr('overview.apps'), d: tr('overview.speciesPagesCampusTour'), to: '/species/t0046305' },
  ]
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
  const tr = useT()
  const stats = useAsync(() => api.stats(), [])
  const c = stats.data?.contributions ?? {}
  const v = (n: number | null | undefined) => (stats.loading ? '…' : fmt(n ?? undefined))
  const trees = (c.street_trees ?? 0) + (c.street_tree_groups ?? 0)

  const metrics = c.link_prediction?.mrr != null ? tr('overview.metrics', {
    hits: pct(c.link_prediction.hits_at_10, 2), mrr: c.link_prediction.mrr.toFixed(4),
    without: pct(c.family_purity?.without_taxonomy, 2), with: pct(c.family_purity?.with_taxonomy, 2),
  }) : ''
  const cards = [
    { v: v(c.species), t: tr('overview.oneSpeciesListFromFourSources'), d: tr('overview.sourceSummary', { sources: v(c.sources) }), to: '/entity-resolution' },
    { v: v(c.classes), t: tr('overview.anOWLOntologyWithDesignReasons'), d: tr('overview.ontologySummary', { classes: v(c.classes), objectProperties: v(c.object_properties), dataProperties: v(c.data_properties), rules: v(c.rules) }), to: '/ontology' },
    { v: v(c.triples), t: tr('overview.aReasonedKnowledgeGraph'), d: tr('overview.tripleSummary', { triples: v(c.triples), inferred: v(c.inferred_triples) }), to: '/reasoning' },
    { v: c.graphrag_correct == null ? '—' : `${c.graphrag_correct}/${c.graded ?? '?'}`, t: tr('overview.graphragAgainstPlainRAG'), d: c.rag_correct == null ? tr('overview.sameCorpusSameModelFiveQuestions') : tr('overview.retrievalResults', { graphCorrect: c.graphrag_correct, questions: c.graded, ragCorrect: c.rag_correct }), to: '/comparison' },
    { v: v(c.issues), t: tr('overview.discoveriesInTheDataItself'), d: tr('overview.discoverySummary', { issues: v(c.issues), communities: v(c.communities), groups: v(c.cross_family_groups) }) + metrics, to: '/discoveries' },
  ]

  return (
    <>
      <PageHeader
        page="overview"
        lede={<>{tr.rich('overview.hero', { species: <N>{v(c.species)}</N>, trees: <N>{trees ? fmt(trees) : v(c.street_trees)}</N>, sources: <N>{v(c.sources)}</N> })}</>}
        intro={<>{tr('overview.intro')}</>}
      />
      {stats.error && <div style={{ marginBottom: 24 }}><ErrorBox error={stats.error} what={tr('overview.liveStatistics')} /></div>}

      <Section title={tr('overview.whatTheGraphContributes')} sub={tr('overview.everyNumberIsCountedFromThe')}>
        <div className="contrib">
          {cards.map((k) => (
            <Link className="card" to={k.to} key={k.t}>
              <div className="v">{k.v}</div>
              <div className="t">{k.t}</div>
              <div className="d">{k.d}</div>
              <div className="go">{tr('overview.seeTheEvidence')}</div>
            </Link>
          ))}
        </div>
      </Section>

      <Section title={tr('overview.howTheSystemIsBuilt')} sub={tr('overview.clickAStepToOpenIts')}>
        <div className="card"><Pipeline /></div>
      </Section>

      <div className="grid two">
        <Section title={tr('overview.questionsTheGraphAnswers')}>
          <ol className="questions">
            <li>{tr.rich('overview.aggregationQuestion', { category: <strong>{tr('overview.aggregation')}</strong> })}</li>
            <li>{tr.rich('overview.multiHopQuestion', { category: <strong>{tr('overview.multiHop')}</strong> })}</li>
            <li>{tr.rich('overview.hierarchyQuestion', { category: <strong>{tr('overview.classHierarchy')}</strong> })}</li>
            <li>{tr.rich('overview.descriptionQuestion', { category: <strong>{tr('overview.description')}</strong>, species: <span className="sci">{tr('overview.ficusMicrocarpa')}</span> })}</li>
            <li>{tr.rich('overview.discoveryQuestion', { category: <strong>{tr('overview.discovery')}</strong> })}</li>
          </ol>
        </Section>
        <Section title={tr('overview.team')}>
          <div className="card">
            <p style={{ marginBottom: 6 }}><strong>{tr('overview.group5')}</strong> — 曹禕中, 陳怡蓁, 廖子儀, 王怡璇</p>
            <p className="muted small" style={{ marginBottom: 10 }}>{tr('overview.finalProjectDataMiningAndKnowledge')}</p>
            <Link to="/about">{tr('overview.dataLicencesLimitationsAndRelatedWork')}</Link>
          </div>
        </Section>
      </div>

      <How>
        <p>{tr.rich('overview.how', { endpoint: <code>/api/stats</code> })}</p>
      </How>
    </>
  )
}
