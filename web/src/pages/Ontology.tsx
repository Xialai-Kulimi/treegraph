import { useT } from '../i18n'
import { useMemo, useState } from 'react'
import { api, STATIC, type OntClass, type Ontology as Ont, type OntProp, type GraphElements } from '../api'
import { useAsync, Load, fmt, Section, How, NoData, Stat } from '../components/common'
import PageHeader, { N } from '../components/PageHeader'
import GraphView from '../components/GraphView'

const cur = (iri?: string | null) => (iri ?? '').replace('https://treegraph.kulimi.tw/ontology#', 'tg:')

function ClassTree({ classes }: { classes: OntClass[] }) {
  const tr = useT()
  const byId = useMemo(() => new Map(classes.map((c) => [cur(c.iri), c])), [classes])
  const children = useMemo(() => {
    const m = new Map<string, OntClass[]>()
    for (const c of classes) {
      const p = cur(c.parent) || 'owl:Thing'
      if (!m.has(p)) m.set(p, [])
      m.get(p)!.push(c)
    }
    for (const list of m.values()) list.sort((a, b) => (a.label ?? '').localeCompare(b.label ?? ''))
    return m
  }, [classes])
  const roots = [...children.keys()].filter((k) => !byId.has(k)).sort()
  const [closed, setClosed] = useState<Set<string>>(new Set())
  const toggle = (id: string) => setClosed((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n })

  const render = (c: OntClass) => {
    const id = cur(c.iri)
    const kids = children.get(id) ?? []
    const open = !closed.has(id)
    return (
      <li key={id}>
        <div className="tree-node">
          <button className={`tree-toggle${kids.length ? '' : ' leaf'}`} onClick={() => kids.length && toggle(id)} aria-expanded={kids.length ? open : undefined} aria-label={kids.length ? tr(open ? 'ontology.collapse' : 'ontology.expand', { label: c.label }) : undefined} tabIndex={kids.length ? 0 : -1}>
            {kids.length ? (open ? '−' : '+') : '·'}
          </button>
          <span className="tree-label">{c.label ?? id}</span>
          {c.label_zh && <span className="tree-zh">{c.label_zh}</span>}
          {kids.length > 0 && <span className="tree-ext">{kids.length}</span>}
          {c.rationale && <span className="tree-why">{c.rationale}</span>}
        </div>
        {kids.length > 0 && open && <ul>{kids.map(render)}</ul>}
      </li>
    )
  }
  return (
    <ul className="tree" data-testid="class-tree">
      {roots.map((r) => (
        <li key={r}>
          <div className="tree-node"><span className="tree-toggle leaf">◦</span><span className="tree-ext">{r}</span><span className="tree-zh">{tr('ontology.reusedParent')}</span></div>
          <ul>{(children.get(r) ?? []).map(render)}</ul>
        </li>
      ))}
    </ul>
  )
}

function PropTable({ props, kind }: { props: OntProp[]; kind: 'object' | 'data' }) {
  const tr = useT()
  if (!props.length) return <NoData />
  return (
    <div className="table-wrap table-scroll">
      <table className="t">
        <thead><tr><th>{tr('ontology.property')}</th><th>{tr('ontology.domain')}</th><th>{tr('ontology.range')}</th><th>{tr('ontology.characteristics')}</th><th>{tr('ontology.source')}</th></tr></thead>
        <tbody>
          {props.map((p) => (
            <tr key={p.iri}>
              <td><span className="mono">{cur(p.iri)}</span><div className="small muted">{p.label}{p.label_zh ? ` · ${p.label_zh}` : ''}</div></td>
              <td className="mono">{cur(p.domain)}</td>
              <td className="mono">{kind === 'data' ? p.range : cur(p.range)}</td>
              <td>{p.characteristics?.length ? <div className="chips">{p.characteristics.map((c) => <span key={c} className={`pill ${/transitive|chain|inverse/.test(c) ? 'amber' : ''}`}>{c}</span>)}</div> : <span className="muted">—</span>}</td>
              <td>{p.source ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function schemaGraph(o: Ont): GraphElements {
  // Classes that take part in an object property, plus subclass links among them.
  const classIds = new Set((o.classes ?? []).map((c) => cur(c.iri)))
  const nodes = new Map<string, { data: { id: string; label: string; type: string } }>()
  const add = (id: string) => {
    if (!nodes.has(id)) nodes.set(id, { data: { id, label: id.replace(/^tg:/, ''), type: classIds.has(id) ? 'Class' : 'External' } })
  }
  const edges: { data: { id: string; source: string; target: string; label: string; kind?: string } }[] = []
  for (const p of o.object_properties ?? []) {
    const doms = (p.domain ?? '').split(/\s+or\s+/).map(cur).filter((x) => x.startsWith('tg:'))
    const rans = (p.range ?? '').split(/\s+or\s+/).map(cur).filter((x) => x.startsWith('tg:'))
    for (const d of doms) for (const r of rans) {
      add(d); add(r)
      edges.push({ data: { id: `op-${cur(p.iri)}-${d}-${r}`, source: d, target: r, label: cur(p.iri).replace('tg:', '') } })
    }
  }
  for (const c of o.classes ?? []) {
    const id = cur(c.iri)
    const p = cur(c.parent)
    if (nodes.has(id) && nodes.has(p)) edges.push({ data: { id: `sc-${id}`, source: id, target: p, label: 'subClassOf', kind: 'subclass' } })
  }
  return { nodes: [...nodes.values()], edges }
}

export default function Ontology() {
  const tr = useT()
  const s = useAsync(() => api.ontology(), [])
  const o = s.data
  const graph = useMemo(() => (o ? schemaGraph(o) : { nodes: [], edges: [] }), [o])
  const added = (o?.alignments ?? []).filter((a) => a.reused_or_added === 'added').length
  const reused = (o?.alignments ?? []).filter((a) => a.reused_or_added === 'reused').length
  const counts = o?.counts ?? {}
  return (
    <>
      <PageHeader
        page="ontology"
        lede={<>{tr.rich('ontology.hero', { classes: <N>{fmt(counts.classes ?? o?.classes?.length)}</N>, properties: <N>{fmt((counts.object_properties ?? 0) + (counts.data_properties ?? 0) || undefined)}</N>, rules: <N>{fmt(counts.rules ?? o?.rules?.length)}</N>, terms: <N>{s.loading ? '…' : reused}</N> })}</>}
        intro={<>{tr.rich('ontology.intro', { download: <a href={STATIC ? '/static-api/ontology.ttl' : '/api/ontology.ttl'} download="treegraph.ttl">{tr('ontology.downloadTreegraphTtl')}</a> })}</>}
      />
      <Load state={s} what={tr('ontology.theOntology')}>
        {(o) => (
          <>
            <div className="stats" style={{ marginBottom: 32 }}>
              <Stat value={fmt(o.classes?.length)} label={tr('ontology.classes')} />
              <Stat value={fmt(o.object_properties?.length)} label={tr('ontology.objectProperties')} />
              <Stat value={fmt(o.data_properties?.length)} label={tr('ontology.dataProperties')} />
              <Stat value={fmt(o.rules?.length)} label={tr('ontology.rules')} tone="amber" />
              <Stat value={`${reused} + ${added}`} label={tr('ontology.alignmentsToOtherVocabularies')} />
            </div>

            <Section title={tr('ontology.schemaGraph')} sub={tr('ontology.everyClassThatTakesPartIn')}>
              <GraphView elements={graph} height={600} onNodeClick={() => {}} />
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title={tr('ontology.classHierarchy')} sub={tr('ontology.withTheDesignReasonForEach')}>
                <div className="card" style={{ maxHeight: 720, overflowY: 'auto' }}>{o.classes?.length ? <ClassTree classes={o.classes} /> : <NoData />}</div>
              </Section>
              <Section title={tr('ontology.rules2')} sub={tr('ontology.owlAxiomsSHACLShapesAndCustom')}>
                <div className="stack">
                  {(o.rules ?? []).map((r) => (
                    <div className="card" key={r.id}>
                      <div className="row" style={{ marginBottom: 4 }}><strong>{r.id}</strong><span className={`pill ${r.kind === 'owl' ? 'green' : r.kind === 'shacl' ? 'slate' : 'amber'}`}>{r.kind?.toUpperCase()}</span></div>
                      <div className="small">{r.text}</div>
                      {r.example_fact && <div className="small muted" style={{ marginTop: 6 }}>{tr('ontology.example')} {r.example_fact}</div>}
                    </div>
                  ))}
                  {!o.rules?.length && <NoData />}
                </div>
              </Section>
            </div>

            <Section title={tr('ontology.objectProperties2')} sub={tr('ontology.domainRangeOWLCharacteristicsAndThe')}>
              <PropTable props={o.object_properties ?? []} kind="object" />
            </Section>
            <Section title={tr('ontology.dataProperties2')} sub={tr('ontology.literalValuedAttributesWithTheirXSD')}>
              <PropTable props={o.data_properties ?? []} kind="data" />
            </Section>

            <div className="grid two" style={{ alignItems: 'start' }}>
              <Section title={tr('ontology.alignmentWithExistingVocabularies')} sub={tr('ontology.alignmentSummary', { reused, added })}>
                {o.alignments?.length ? (
                  <div className="table-wrap table-scroll">
                    <table className="t">
                      <thead><tr><th>{tr('ontology.ourTerm')}</th><th>{tr('ontology.theirTerm')}</th><th>{tr('ontology.relation')}</th><th></th></tr></thead>
                      <tbody>{o.alignments.map((a, i) => <tr key={i}><td>{a.ours}</td><td className="mono">{a.theirs}</td><td>{a.relation}</td><td><span className={`pill ${a.reused_or_added === 'reused' ? 'green' : 'amber'}`}>{a.reused_or_added}</span></td></tr>)}</tbody>
                    </table>
                  </div>
                ) : <NoData />}
              </Section>
              <Section title={tr('ontology.sourceAbbreviations')} sub={tr('ontology.usedInTheSourceColumnOf')}>
                {o.sources?.length ? (
                  <div className="table-wrap table-scroll">
                    <table className="t">
                      <thead><tr><th>{tr('ontology.abbr')}</th><th>{tr('ontology.what')}</th><th>{tr('ontology.how')}</th></tr></thead>
                      <tbody>{o.sources.map((x) => <tr key={x.abbr}><td><strong>{x.abbr}</strong></td><td className="small">{x.what}</td><td className="small">{x.how}</td></tr>)}</tbody>
                    </table>
                  </div>
                ) : <NoData />}
              </Section>
            </div>

            <Section title={tr('ontology.fieldMapping')} sub={tr('ontology.howEachRawFieldBecomesClasses')}>
              {o.field_mapping?.length ? (
                <div className="table-wrap">
                  <table className="t">
                    <thead><tr><th>{tr('ontology.source')}</th><th>{tr('ontology.field')}</th><th>{tr('ontology.mapsTo')}</th></tr></thead>
                    <tbody>{o.field_mapping.map((f, i) => <tr key={i}><td>{f.source}</td><td className="mono">{f.field}</td><td>{f.maps_to}</td></tr>)}</tbody>
                  </table>
                </div>
              ) : <NoData />}
            </Section>
          </>
        )}
      </Load>
      <How>
        <p>{tr('ontology.theOntologyIsWrittenInTurtle')}</p>
      </How>
    </>
  )
}
