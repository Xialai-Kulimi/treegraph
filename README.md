# Taiwan Tree Graph

臺灣行道樹與景觀樹木知識圖譜。這是臺科大「資料探勘與知識開發」2026 期末專題（第 5 組）。

**Live site:** <https://treegraph.kulimi.tw> （中文版加 `?lang=zh`）

Taipei, New Taipei, the Forestry and Nature Conservation Agency, and the NTUST campus each keep their own list of trees. Each list uses different names for the same species, so no single list can answer "which native street trees flower in spring in Daan District?". This project resolves every name to a TaiCOL taxon and joins the lists through an OWL ontology. It then uses the resulting knowledge graph for reasoning, question answering, and graph machine learning.

| | |
|---|---|
| Triples | 806,646 asserted, plus 130,493 inferred by the reasoner (937,139 in total) |
| Species | 270; 269 resolve to a TaiCOL taxon ID, and the cultivar 墨染櫻 has none (it links to its parent taxon t0133636) |
| Individual trees | 88,262 (88,224 street trees and 38 campus trees), plus 1,736 New Taipei street-tree groups counted per road segment |
| Ontology | 59 classes, 26 object properties, 14 data properties, 9 rules (5 OWL, 1 SHACL, 3 custom) |
| Data issues found | 70 (inconsistent names, outdated scientific names, conflicting sources) |

## What it does

1. **Entity resolution.** Every source name is resolved to TaiCOL, trying in order:
   - the scientific name;
   - the Chinese name and its variants;
   - the Wikidata P225 property.

   Common-name matches are restricted to the plant kingdom. Without that restriction, 木瓜 resolves to a boxfish.
2. **Ontology and graph.** The ontology reuses SKOS, PROV-O and Darwin Core terms. Every fact keeps its source through PROV. Traits are extracted from Chinese Wikipedia and forestry pages by a local LLM, guided by the ontology. Each extracted fact must cite its source sentence, and facts the ontology rejects are dropped.
3. **Reasoning.** owlrl computes the OWL-RL closure. Custom SPARQL rules (for example `occursIn` and flowering-season inference) and pySHACL then run on top of it. The inferred triples are kept in their own named graph, `tg:inferred`.
4. **RAG vs GraphRAG.** Both use the same local model and the same raw facts.
   - GraphRAG links the entities in the question, writes SPARQL, runs it on Oxigraph, and answers with `[tN]` triple citations.
   - On five questions, GraphRAG answered all four that have SPARQL-computed gold answers correctly; plain RAG answered none of them. Plain RAG did better on the fifth, a free-text description question.
5. **Graph ML.** Louvain communities, node2vec similarity, and link prediction (Hits@10 0.65, MRR 0.36).
   - Communities are compared with and without taxonomy edges. Family purity is 0.11 without them and 0.26 with them, so the clusters reflect where and why trees are planted, not their lineage.
6. **Campus and VR.** Eight iStaging 360° panoramas of the NTUST campus are modeled as `tg:Scene`. Each annotated tree links to its scene through `tg:depictedIn`.

## Layout

```
treegraph/      pipeline: fetch/, resolve, enrich, extract, build, reason, rag, graphrag, compare, graphml
ontology/       treegraph.ttl (OWL), shapes.ttl (SHACL)
server/         FastAPI app: /api/* plus the built web site; SPARQL via Oxigraph
web/            React 19 + Vite site (English / 繁體中文), Cytoscape, ECharts, Playwright tests
data/raw/       redistributable source snapshots (private snapshots stay in data/raw/private, git-ignored)
data/artifacts/ built outputs the site reads: kg_stats.json, species.json, graphml.json, comparison.json, …
docs/           design spec, ontology design, implementation plan
materials/      slide notes and screenshots for the presentation
deploy/         systemd user unit
```

## Running it

Requires Python 3.12+ with [uv](https://docs.astral.sh/uv/), and Node 20+.

```bash
make fetch      # download the source datasets (network)
make build      # ontology → EDA → resolve → enrich → extract → build + reason → graph ML
make index      # RAG embeddings (bge-m3)
make compare    # RAG vs GraphRAG on the five questions
make web        # build the site
make run        # serve API + site at http://127.0.0.1:8650
make export     # static copy of the site with precomputed answers (web/dist-static)
make test       # backend tests
```

The LLM steps (`extract`, `compare`, live Q&A) call an OpenAI-compatible endpoint:

| Variable | Default | |
|---|---|---|
| `TREEGRAPH_LLM_BASE` | `https://promus.kulimi.tw/v1` | any OpenAI-compatible `/v1` |
| `TREEGRAPH_LLM_MODEL` | `qwen3.8-flash-next-zh-hant` | |
| `PROMUS_API_KEY` | — | bearer token for that endpoint |
| `TREEGRAPH_LLM_TIMEOUT` | `120` | seconds per call |
| `TREEGRAPH_SPARQL_TIMEOUT` | `10` | seconds per SPARQL query |
| `TREEGRAPH_SPARQL_THINKING` | `0` | `1` lets the model reason before writing SPARQL (≈ 2 min vs ≈ 5 s, same queries) |

Everything except the LLM steps runs offline once the data is fetched. The static export needs no server at all.

## Data sources and licences

- 臺北市行道樹清冊、新北市行道樹清冊 — Government Open Data Licence v1.0.
- TaiCOL 臺灣物種名錄 — taxonomy, names and status (CC BY).
- Wikidata (CC0), Chinese Wikipedia (CC BY-SA), iNaturalist observation counts.
- 林業及自然保育署原生樹種資料、臺科大校園植物網頁 — used for extraction only. Raw copies are not redistributed, and the site links to the original pages.

The code is for coursework. The data keeps the licence of each source.

## Team

臺科大「資料探勘與知識開發」2026，第 5 組。
