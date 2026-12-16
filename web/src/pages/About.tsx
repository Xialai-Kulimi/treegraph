import { Section, How } from '../components/common'
import PageHeader from '../components/PageHeader'

const GITHUB = (import.meta.env.VITE_GITHUB_URL as string | undefined) ?? ''

const DATA: { name: string; licence: string; use: string; href?: string }[] = [
  { name: 'Taipei City street-tree inventory', licence: 'Open Government Data Licence 1.0', use: 'Downloaded and redistributed in the repository', href: 'https://data.taipei/' },
  { name: 'New Taipei City street-tree inventory', licence: 'Open Government Data Licence 1.0', use: 'Downloaded and redistributed in the repository', href: 'https://data.ntpc.gov.tw/' },
  { name: 'TaiCOL — Catalogue of Life in Taiwan', licence: 'CC BY 4.0', use: 'Taxon IDs, accepted names, synonyms, classification', href: 'https://taicol.tw/' },
  { name: 'Wikidata', licence: 'CC0', use: 'QIDs and uses (P366)', href: 'https://www.wikidata.org/' },
  { name: 'Chinese Wikipedia', licence: 'CC BY-SA 4.0', use: 'Article text for LLM extraction, shown with attribution', href: 'https://zh.wikipedia.org/' },
  { name: 'iNaturalist', licence: 'Per-observation licences', use: 'Flowering-month histograms; photos are linked, never copied', href: 'https://www.inaturalist.org/' },
  { name: 'Forestry Agency native-tree platform', licence: 'Linked, not redistributed', use: 'Short excerpts with a link to the original page; fetch script in the repository', href: 'https://www.forest.gov.tw/' },
  { name: 'NTUST campus plant guide', licence: 'Linked, not redistributed', use: 'Short excerpts with a link; fetch script in the repository', href: 'https://www.ntust.edu.tw/' },
]

const RELATED: [string, string, string][] = [
  ['Municipal tree inventories (Taipei, New Taipei)', 'Tables of individual trees', 'No species semantics, inconsistent names, no cross-source links'],
  ['TaiCOL', 'Authoritative names and classification', 'No locations, traits or phenology'],
  ['Forestry native-tree platform', 'Curated descriptions of native trees', 'Native species only, free text, no query interface'],
  ['Plant ontologies (Plant Ontology, Darwin Core)', 'Vocabularies for traits and occurrences', 'No Taiwan data; we reuse their terms'],
  ['GraphRAG (Microsoft, 2024)', 'Graph-structured retrieval for LLMs', 'Builds graphs without an ontology; ours is ontology-constrained and reasoned'],
]

export default function About() {
  return (
    <>
      <PageHeader page="about" lede="Built by four students from open data, an OWL ontology and a local language model." intro="Group 5, Data Mining and Knowledge Discovery, National Taiwan University of Science and Technology, fall 2026." />
      <div className="grid two" style={{ alignItems: 'start' }}>
        <Section title="Team">
          <div className="card">
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              <li>曹禕中</li>
              <li>陳怡蓁</li>
              <li>廖子儀</li>
              <li>王怡璇</li>
            </ul>
          </div>
        </Section>
        <Section title="Code">
          <div className="card">
            {GITHUB ? <a className="btn primary" href={GITHUB} target="_blank" rel="noreferrer">Source on GitHub</a> : <span className="pill amber">GitHub link published with the final submission</span>}
            <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>The repository rebuilds every artifact on this site with one command, with a fixed random seed of 42.</p>
          </div>
        </Section>
      </div>

      <Section title="Data sources and licences">
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>Source</th><th>Licence</th><th>How we use it</th></tr></thead>
            <tbody>{DATA.map((d) => <tr key={d.name}><td>{d.href ? <a href={d.href} target="_blank" rel="noreferrer">{d.name}</a> : d.name}</td><td>{d.licence}</td><td className="small">{d.use}</td></tr>)}</tbody>
          </table>
        </div>
      </Section>

      <Section title="Related work">
        <div className="table-wrap">
          <table className="t">
            <thead><tr><th>System</th><th>What it offers</th><th>What it lacks, which we add</th></tr></thead>
            <tbody>{RELATED.map(([a, b, c]) => <tr key={a}><td><strong>{a}</strong></td><td>{b}</td><td>{c}</td></tr>)}</tbody>
          </table>
        </div>
      </Section>

      <Section title="Limitations and future work">
        <ul>
          <li>Coverage is Taipei and New Taipei plus native species; other cities’ inventories would add regional patterns.</li>
          <li>Traits extracted by the LLM depend on what Wikipedia and the forestry text say; species with short articles have few traits.</li>
          <li>The five-question comparison is small; a larger benchmark would make the RAG versus GraphRAG result firmer.</li>
          <li>Panorama scenes S03–S05 await on-site verification before their trees are linked.</li>
        </ul>
      </Section>
      <How>
        <p>Python builds the graph (rdflib, owlrl, pySHACL, networkx), a FastAPI server answers the API, and this React site reads it. If the server is unreachable, a static export of the site still shows every page with precomputed answers.</p>
      </How>
    </>
  )
}
