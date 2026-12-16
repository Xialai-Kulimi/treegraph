import { useT } from '../i18n'
import { useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'
import { useNavigate } from 'react-router-dom'
import type { GraphElements } from '../api'
import { taxonFromIri } from './common'

export const TYPE_COLORS: Record<string, string> = {
  Taxon: '#2f5d3a', Species: '#2f5d3a', Family: '#234a2c', Genus: '#3f7a4c', Order: '#1d3a24',
  Place: '#4f6d7a', District: '#4f6d7a', City: '#3d5763', Campus: '#4f6d7a', CampusZone: '#6d8a96',
  Trait: '#7fa35b', Month: '#9bb87a', Use: '#7fa35b', OriginStatus: '#a3b98a',
  Source: '#9aa59c', DataIssue: '#a5452f', Class: '#2f5d3a', External: '#9aa59c', Other: '#b8b0a0',
}
const TAXON_TYPES = new Set(['Taxon', 'Species'])

export function Legend({ types }: { types?: string[] }) {
  const tr = useT()
  const labels: Record<string, string> = {
    Taxon: tr('legend.Taxon'),
    Species: tr('legend.Species'),
    Family: tr('legend.Family'),
    Genus: tr('legend.Genus'),
    Order: tr('legend.Order'),
    Place: tr('legend.Place'),
    District: tr('legend.District'),
    City: tr('legend.City'),
    Campus: tr('legend.Campus'),
    CampusZone: tr('legend.CampusZone'),
    Trait: tr('legend.Trait'),
    Month: tr('legend.Month'),
    Use: tr('legend.Use'),
    OriginStatus: tr('legend.OriginStatus'),
    Source: tr('legend.Source'),
    DataIssue: tr('legend.DataIssue'),
    Class: tr('legend.Class'),
    External: tr('legend.External'),
    Other: tr('legend.Other'),
  }
  const shown = types ?? ['Taxon', 'Place', 'Trait', 'Source', 'DataIssue']
  return (
    <div className="graph-legend">
      {shown.map((t) => <span key={t}><i className="dot" style={{ background: TYPE_COLORS[t] ?? '#b8b0a0' }} />{labels[t] ?? t}</span>)}
      <span><i className="line" />{tr('graphView.assertedEdge')}</span>
      <span><i className="dash" />{tr('graphView.inferredEdge')}</span>
    </div>
  )
}

interface Props { elements: GraphElements; height?: number; center?: string; onNodeClick?: (id: string, type?: string) => void; layout?: 'cose' | 'breadthfirst'; edgeLabels?: boolean; dense?: boolean }

/** Accept both cytoscape-shaped ({data:{...}}) and flat node/edge objects. */
function norm(els: GraphElements) {
  const unwrap = (x: unknown) => ((x as { data?: unknown })?.data ?? x) as Record<string, unknown>
  const nodes = (els.nodes ?? []).map(unwrap).filter((d) => d && d.id != null)
  const ids = new Set(nodes.map((n) => String(n.id)))
  const edges = (els.edges ?? []).map(unwrap)
    .filter((d) => d && ids.has(String(d.source)) && ids.has(String(d.target)))
    .map((d, i): Record<string, unknown> => ({ ...d, id: String(d.id ?? `e${i}`) }))
  return [
    ...nodes.map((d) => ({ group: 'nodes' as const, data: { ...d, id: String(d.id), label: String(d.label ?? d.id), type: String(d.type ?? 'Other') } })),
    ...edges.map((d) => ({ group: 'edges' as const, data: { ...d, label: String(d.label ?? ''), inferred: d.inferred ? 1 : 0 } })),
  ]
}

export default function GraphView({ elements, height = 460, center, onNodeClick, layout = 'cose', edgeLabels = true, dense = false }: Props) {
  const tr = useT()
  const ref = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()
  const clickRef = useRef(onNodeClick)
  clickRef.current = onNodeClick

  useEffect(() => {
    if (!ref.current) return
    const els = norm(elements)
    const cy = cytoscape({
      container: ref.current,
      elements: els,
      wheelSensitivity: 0.25,
      minZoom: 0.2,
      maxZoom: 3,
      style: [
        { selector: 'node', style: {
          'background-color': (n: cytoscape.NodeSingular) => TYPE_COLORS[n.data('type')] ?? '#b8b0a0',
          label: 'data(label)', 'font-family': getComputedStyle(ref.current).fontFamily, 'font-size': dense ? 13 : 11, color: '#1d2b22',
          'text-valign': 'bottom', 'text-margin-y': 4, 'text-wrap': 'ellipsis', 'text-max-width': '110px',
          'text-background-color': '#fdfcf8', 'text-background-opacity': 0.8, 'text-background-padding': '1px',
          width: 16, height: 16, 'border-width': 1, 'border-color': '#fdfcf8',
        } },
        { selector: 'node[type = "Taxon"], node[type = "Species"]', style: { width: 22, height: 22, cursor: 'pointer' } as cytoscape.Css.Node },
        { selector: 'node[type = "DataIssue"]', style: { shape: 'diamond' } },
        { selector: 'node[type = "Source"]', style: { shape: 'round-rectangle', width: 14, height: 12 } },
        { selector: 'node.center', style: { width: 32, height: 32, 'border-width': 3, 'border-color': '#c9852b', 'font-weight': 700, 'font-size': 13 } },
        { selector: 'edge', style: {
          width: 1.2, 'line-color': '#9aa59c', 'target-arrow-color': '#9aa59c', 'target-arrow-shape': 'triangle', 'arrow-scale': 0.7,
          'curve-style': 'bezier', label: edgeLabels ? 'data(label)' : '', 'font-size': dense ? 10 : 9, color: '#7b867e',
          'text-rotation': 'autorotate', 'text-background-color': '#fdfcf8', 'text-background-opacity': 0.85,
          'font-family': 'JetBrains Mono Variable, monospace',
        } },
        { selector: 'edge[inferred = 1]', style: { 'line-color': '#c9852b', 'target-arrow-color': '#c9852b', 'line-style': 'dashed', width: 1.8, color: '#8a5814' } },
        { selector: 'edge[kind = "subclass"]', style: { 'line-color': '#c9c2b2', 'target-arrow-shape': 'triangle-backcurve', 'line-style': 'dotted' } },
        { selector: 'node:selected', style: { 'border-color': '#1d2b22', 'border-width': 2 } },
      ],
      layout: layout === 'cose'
        ? ({ name: 'cose', animate: false, randomize: true, nodeDimensionsIncludeLabels: true, nodeRepulsion: () => (dense ? 9000 : 30000), nodeOverlap: 20, idealEdgeLength: () => (dense ? 45 : 70), edgeElasticity: () => 100, gravity: dense ? 1.2 : 0.3, componentSpacing: 60, padding: 28, numIter: 2500 } as cytoscape.LayoutOptions)
        : { name: 'breadthfirst', directed: true, padding: 20, spacingFactor: 1.1 },
    })
    if (center) cy.$id(center).addClass('center')
    cy.on('tap', 'node', (evt) => {
      const d = evt.target.data()
      if (clickRef.current) return clickRef.current(d.id, d.type)
      const tid = d.taxon_id ?? taxonFromIri(d.id)
      if (tid && TAXON_TYPES.has(d.type)) navigate(`/species/${encodeURIComponent(tid)}`)
    })
    return () => cy.destroy()
  }, [elements, center, layout, edgeLabels, dense, navigate, tr])

  const empty = !(elements.nodes?.length)
  return (
    <div className="graph-box" style={{ height }}>
      {empty ? <div className="nodata" style={{ margin: 16 }}>{tr('graphView.noGraphData')}</div> : <div ref={ref} style={{ width: '100%', height: '100%' }} data-testid="graph" />}
    </div>
  )
}
