# Taiwan Tree Graph Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Taiwan Tree Graph — a knowledge graph of Taiwan's landscape and street trees (ontology + KG + reasoning + GraphRAG vs RAG + graph ML) served as an "evidence wall" website where every DMKD rubric item has a page that proves it.

**Architecture:** A Python pipeline (`treegraph/`) fetches and caches raw sources, cleans and resolves species names to TaiCOL IDs, enriches them, runs ontology-guided LLM extraction, builds an RDF graph (rdflib), materializes inferences, runs graph ML on a NetworkX projection, and precomputes artifacts as JSON. A FastAPI server exposes those artifacts plus live `/api/ask` and `/api/sparql`, and serves a Vite + React + TypeScript single-page site with a demo mode. Everything the site shows also exists as precomputed JSON so a static export works offline.

**Tech Stack:** Python 3.12, uv, rdflib, owlrl, pyshacl, networkx, python-louvain, node2vec, sentence-transformers (`BAAI/bge-m3`), numpy, httpx, FastAPI, uvicorn, pytest; Vite, React, TypeScript, Cytoscape.js, ECharts, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-16-treegraph-design.md` (system design, including the rubric checklist in §7 and decisions in §8.5 and §9) and `docs/superpowers/specs/2026-12-16-treegraph-ontology.md` (ontology v3). Read both before any task.

## Global Constraints

- Repo: `~/GitHub/treegraph`, public on GitHub at the end; never commit secrets.
- Site name "Taiwan Tree Graph"; served on host k at `127.0.0.1:8650` (Cloudflare Tunnel to subdomain `treegraph` is set up by the owner).
- LLM: OpenAI-compatible `https://promus.kulimi.tw/v1`, model `qwen3.8-flash-next-zh-hant`, key from env `PROMUS_API_KEY`. Same LLM for extraction, RAG and GraphRAG.
- Embeddings: `BAAI/bge-m3` on CPU (host k).
- UI text in English; plant names shown as Chinese + scientific name; no Simplified Chinese anywhere in output (convert with OpenCC `s2twp` where sources contain it).
- Species primary key: TaiCOL `taxon_id`; species page URL `/species/<taxon_id>` is stable (iStaging links to it).
- Core species = Taipei street-tree species with ≥10 trees ∪ New Taipei street-tree species ∪ forestry native-tree platform (133) ∪ NTUST campus 23, after TaiCOL resolution.
- Plain-RAG corpus contains source facts only, never inferred triples (spec §8.5.3).
- Random seed 42 for every stochastic step.
- Licensing (spec §8.5.5): do not commit raw snapshots of the forestry platform or the NTUST site; commit their fetch scripts; photos are links only.
- Every page shows a "Rubric x.x" badge for the items it evidences (spec §6, §7).

## Review Focus

1. PROMUS model is stopped or cold-starting (minutes) when someone asks a question → `/api/ask` returns the cached answer for preset questions within 15 s and marks it `cached`, or a clear "model warming up" message for free questions; never hangs or 500s. (Task 11)
2. A free question names a plant by a variant (臺/台, alias, scientific name with author or ×/x) → entity linking finds the right species. (Task 10)
3. A question about something not in the graph (e.g. "durian") → GraphRAG says it found no matching entity instead of inventing an answer or erroring. (Task 10)
4. A visitor types a heavy or mutating SPARQL query in the explorer → only SELECT/ASK run, 5 s timeout, max 500 rows. (Task 11)
5. A species with no Wikipedia text, no flowering data or no photo (e.g. gymnosperms) → species page renders "no data" sections, never a blank page. (Task 12)

---

### Task 1: Repo skeleton and raw source fetchers

**Files:**
- Create: `pyproject.toml`, `README.md` (stub), `.gitignore` (`data/cache/`, `data/raw/private/`, `.env`), `treegraph/__init__.py`, `treegraph/paths.py`, `treegraph/fetch/taipei.py`, `treegraph/fetch/newtaipei.py`, `treegraph/fetch/forestry.py`, `treegraph/fetch/campus.py`
- Test: `tests/test_fetch.py`, fixtures in `tests/fixtures/`

**Interfaces:**
- Produces: `paths.RAW`, `paths.CACHE`, `paths.ARTIFACTS` (Path constants under `data/`); `load_taipei_trees() -> pandas.DataFrame` with columns `TreeID, Dist, Region, TreeType, Diameter, TreeHeight, TWD97X, TWD97Y`; `load_newtaipei_trees() -> DataFrame` with `town_na, road_na, site, species_name`; `load_forestry_native() -> list[dict]` (keys `common_name, scientific_name, growth_name, flower_phase, fruit_phase, announcement, url`); `load_campus_plants() -> list[dict]` (keys `title, scientific_name, aliases, features, planting_sites, zone, page_url`). Each loader downloads once into `data/raw/` (public sources) or `data/raw/private/` (forestry, campus) and reads from disk afterwards.

Source URLs are in `期末專題/資料/資料來源調查_擴大範圍.md` (Taipei: `https://tppkl.blob.core.windows.net/blobfs/TaipeiTree.csv`); campus parsing rules are in `資料/網站格式說明.md`; `資料/fetch_plants.py` already parses the campus site and can be ported.

- [ ] **Step 1: Write tests** `test_taipei_columns_and_size` (fixture of 20 real rows: columns exact as above; full file when present has 89713 rows), `test_forestry_fields` (fixture JSON from `資料/raw/nativetree_133.json`: 133 items, `flower_phase` like `"5~8"`), `test_campus_parse` (fixture HTML of 大王椰子 page → `scientific_name == "Roystonea regia (H. B. et K.) Cook."`, `planting_sites == ["大門口兩側", "學生第二宿舍周邊"]`).
- [ ] **Step 2: Run** `uv run pytest tests/test_fetch.py -v` → FAIL (modules missing).
- [ ] **Step 3: Implement** the four loaders and `paths.py`; `git init`, add `pyproject.toml` with the tech-stack Python deps.
- [ ] **Step 4: Run** `uv run pytest tests/test_fetch.py -v` → PASS.
- [ ] **Step 5: Commit** `feat: raw source fetchers`.

### Task 2: Cleaning, name normalization and EDA stats

**Files:**
- Create: `treegraph/clean.py`, `treegraph/eda.py`
- Test: `tests/test_clean.py`

**Interfaces:**
- Consumes: Task 1 loaders.
- Produces: `normalize_zh(name: str) -> str` (台→臺 canonical form, strip spaces/full-width punctuation); `normalize_sci(name: str) -> str` (ᵡ/x between epithets → `×`, drop author citation, drop `cv.`/quoted cultivar part, collapse spaces); `core_species_candidates() -> list[Candidate]` where `Candidate = {zh: str, sci: str|None, sources: list[str], counts: dict}`; `eda_stats() -> dict` written to `data/artifacts/eda.json` with keys `sources` (name, rows, fields, license, fetched_at), `top_species` (top 20 Taipei by count), `species_per_district`, `missing_rates`, `cleaning_steps` (list of {step, before_example, after_example, affected_rows}).

- [ ] **Step 1: Write tests** `test_normalize_sci_cases`: `"Bauhinia ᵡ blakeana"→"Bauhinia × blakeana"`, `"Roystonea regia (H. B. et K.) Cook."→"Roystonea regia"`, `"Prunus lannesiana var. speciosa cv. Shin-sumizome"→"Prunus lannesiana var. speciosa"`; `test_normalize_zh`: `"台灣欒樹"→"臺灣欒樹"`; `test_core_candidates_threshold`: Taipei species with <10 trees are excluded unless present in another source; `test_eda_keys`.
- [ ] **Step 2: Run** `uv run pytest tests/test_clean.py -v` → FAIL.
- [ ] **Step 3: Implement** `clean.py` and `eda.py`.
- [ ] **Step 4: Run** → PASS; also `uv run python -m treegraph.eda` writes `data/artifacts/eda.json`.
- [ ] **Step 5: Commit** `feat: cleaning, normalization, EDA`.

### Task 3: Entity resolution to TaiCOL

**Files:**
- Create: `treegraph/resolve.py`, `treegraph/http.py` (cached GET with 1 req/s per host, User-Agent `treegraph-course-project/0.1`, disk cache in `data/cache/`)
- Test: `tests/test_resolve.py` with recorded TaiCOL responses in `tests/fixtures/taicol/`

**Interfaces:**
- Consumes: `core_species_candidates()`.
- Produces: `resolve_all() -> list[Species]` and `data/artifacts/species.json`; `Species = {taxon_id, accepted_name, name_author, zh_label, alt_labels: list[str], synonyms: list[str], genus, genus_zh, family, family_zh, order, order_zh, alien_type, is_endemic, redlist, rank, cultivar_of: str|None, sources: list[str]}`; merge log `data/artifacts/merges.json` as list of `{raw_name, source, normalized, method: "sci"|"zh"|"manual", taxon_id, result, note}`; unresolved names in `data/artifacts/unresolved.json`.
- Rules: query sci name first, then zh name; multiple hits → `taxon_status=accepted` and species rank (keep infraspecific if the source names one); cultivars (墨染櫻) become a `Cultivar` record with `cultivar_of` = parent species `taxon_id`, never merged into it.

- [ ] **Step 1: Write tests** with fixtures: 麵包樹 `Artocarpus incisa` → `t0104511`, method `zh`; 印度紫檀 → accepted `Pterocarpus indica`, `Pterocarpus indicus` in synonyms; 臺灣欒樹 and 台灣欒樹 → same `taxon_id`; 墨染櫻 → cultivar with `cultivar_of` set and a distinct id `cv:墨染櫻`; merges.json has one entry per raw name.
- [ ] **Step 2: Run** `uv run pytest tests/test_resolve.py -v` → FAIL.
- [ ] **Step 3: Implement** `http.py` and `resolve.py`.
- [ ] **Step 4: Run** tests → PASS; run `uv run python -m treegraph.resolve` live; expect 250–380 species and the unresolved list printed.
- [ ] **Step 5: Commit** `feat: TaiCOL entity resolution with merge log`.

### Task 4: Enrichment (Wikidata, iNaturalist, Chinese Wikipedia)

**Files:**
- Create: `treegraph/enrich.py`
- Test: `tests/test_enrich.py` with fixtures

**Interfaces:**
- Consumes: `species.json`, `http.py`.
- Produces: fields added to each species in `data/artifacts/species.json`: `wikidata_qid, uses_zh: list[str]` (OpenCC s2twp applied), `inat_id, inat_obs_count, flowering_months: list[int]` (months with ≥30% of the max monthly flowering count, place 7887), `wiki_title, wiki_text` (plain extract via MediaWiki API, zh variant zh-tw; lookup by normalized zh name then accepted name), `forestry: {growth_name, flower_months, fruit_months, announcement}|None`.

- [ ] **Step 1: Write tests** `test_flowering_threshold` (counts `[0,10,40,100,35,0,...]` → `[3,4,5]`... compute exactly: max 100, threshold 30 → months 3,4,5), `test_uses_traditional` (`"纤维"` → `"纖維"`), `test_phase_parse` (`"5~8"` → `[5,6,7,8]`, `"11~2"` → `[11,12,1,2]`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `enrich.py`.
- [ ] **Step 4: Run** tests → PASS; live run prints coverage (% with wiki text, flowering, QID) into `eda.json` under `coverage`.
- [ ] **Step 5: Commit** `feat: enrichment from Wikidata, iNaturalist, Wikipedia`.

### Task 5: Ontology (OWL) and SHACL shapes

**Files:**
- Create: `ontology/treegraph.ttl`, `ontology/shapes.ttl`, `treegraph/ontology.py`
- Test: `tests/test_ontology.py`

**Interfaces:**
- Produces: namespace `TG = Namespace("https://treegraph.kulimi.tw/ontology#")` (instances under `https://treegraph.kulimi.tw/id/`); `load_ontology() -> rdflib.Graph`; `ontology_summary() -> dict` written to `data/artifacts/ontology.json` with `classes` (iri, label, parent, rationale), `object_properties` (iri, domain, range, characteristics, source), `data_properties`, `rules` (id, kind, text, example_fact), `alignments` (ours, theirs, relation, reused_or_added), `field_mapping` (source, field, maps_to) — all content taken from the ontology spec §2–§6.
- `treegraph.ttl` encodes spec §2–§5: class hierarchy, object/data properties with `rdfs:domain`/`rdfs:range`, `owl:TransitiveProperty` on `parentTaxon` and `partOf`, `owl:inverseOf` (`locatedIn`/`hasIndividual`), `owl:propertyChainAxiom` for `occursIn`, `owl:AllDisjointClasses` (Native, Naturalized, Cultivated) and (Evergreen, Deciduous, SemiDeciduous), `rdfs:subClassOf` Endemic ⊑ Native, alignments via `owl:equivalentClass`/`owl:equivalentProperty`/`rdfs:subClassOf`/`skos:closeMatch` to dwc, dsw, schema, prov, wd. `shapes.ttl` encodes the cardinalities of spec §4.6.

- [ ] **Step 1: Write tests** `test_ontology_parses`, `test_transitive_and_chain_declared`, `test_disjoint_origin`, `test_endemic_subclass_of_native`, `test_summary_counts` (≥25 classes, ≥15 object properties, ≥7 rules).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Write** the two TTL files and `ontology.py`.
- [ ] **Step 4: Run** → PASS; open `ontology/treegraph.ttl` with `uv run python -c "import owlrl"` check passes; (manual, later) screenshot in Protégé.
- [ ] **Step 5: Commit** `feat: OWL ontology and SHACL shapes`.

### Task 6: Ontology-guided LLM trait extraction

**Files:**
- Create: `treegraph/llm.py`, `treegraph/extract.py`
- Test: `tests/test_extract.py` (LLM mocked)

**Interfaces:**
- Consumes: `species.json` (`wiki_text`, `forestry.announcement`), ontology enumerations from `ontology.json`.
- Produces: `chat(messages: list[dict], *, json_schema: dict|None=None, timeout: float=120) -> str` in `llm.py` (OpenAI-compatible, Global Constraints endpoint/model/key); `extract_traits(species: dict) -> ExtractionResult` where `ExtractionResult = {taxon_id, accepted: list[Fact], rejected: list[{fact, reason}]}` and `Fact = {predicate, value, source_id, evidence: str}`; batch output `data/artifacts/extractions.json`.
- Allowed predicates and values come only from the ontology (`hasLeafType`, `hasLeafArrangement`, `hasFlowerColor`, `hasFruitType`, `hasLeafHabit`, `floweringIn`, `fruitingIn`, `hasUse`). Validation rejects a fact when its value is not an allowed enum, or its `evidence` is not a verbatim substring of the source text; rejections are kept for the evidence page.

- [ ] **Step 1: Write tests** `test_rejects_value_not_in_enum`, `test_rejects_evidence_not_in_text`, `test_accepts_valid_fact`, `test_prompt_lists_allowed_values` (the prompt string contains every enum value).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `llm.py` and `extract.py`.
- [ ] **Step 4: Run** tests → PASS; then live on 5 species, print accepted/rejected counts; full run later in Task 8 build.
- [ ] **Step 5: Commit** `feat: ontology-guided LLM extraction with validation`.

### Task 7: KG build, reasoning and data issues

**Files:**
- Create: `treegraph/build.py`, `treegraph/reason.py`
- Test: `tests/test_reason.py`

**Interfaces:**
- Consumes: `species.json`, `extractions.json`, Taipei/New Taipei/campus loaders, ontology.
- Produces: `build_graph() -> rdflib.Graph` serialized to `data/artifacts/kg.ttl`; every asserted triple also gets provenance (`tg:assertedBy` via RDF-star-free reification: one `tg:Assertion` node per fact with `rdf:subject/predicate/object` and `tg:source`). Street trees: one `StreetTree` per row (Taipei, New Taipei) with `ofSpecies`, `locatedIn` Road, Road `partOf` District `partOf` City `partOf` Taiwan. Campus: `CampusTree` per campus species with `locatedIn` CampusZone `partOf` NTUST `partOf` 大安區.
- `materialize(g) -> InferenceReport` in `reason.py`: (a) run owlrl `OWLRL_Semantics` on the species-level graph (taxa, origin, traits, places without individuals) to get transitive/subclass inferences and disjointness conflicts; (b) compute `occursIn` with a SPARQL CONSTRUCT implementing the property chain plus `partOf+` over all individuals (owlrl over ~90k individuals is too slow); (c) run pyshacl with `shapes.ttl`; (d) generate `DataIssue` nodes: `OutdatedName` (campus site sci name ≠ accepted, after normalization), `NameInconsistency` (same taxon_id, different zh labels across sources), `SourceConflict` (disjoint origin or leaf-habit values from two sources). `InferenceReport = {new_triples: int, examples: list[{rule_id, premises: list[str], conclusion: str}], shacl: {conforms: bool, violations: list}, issues: list[{type, entity, detail, sources}]}` written to `data/artifacts/reasoning.json`. Inferred triples go to a separate named graph `tg:inferred`.

- [ ] **Step 1: Write tests** on a small fixture graph: `test_family_inferred` (榕樹 parentTaxon+ 桑科), `test_campus_in_taipei` (NTUST partOf+ 臺北市), `test_occurs_in_district` (a street tree of 榕樹 on a road in 大安區 → 榕樹 occursIn 大安區 and 臺北市), `test_origin_conflict_flagged` (two sources Native vs Cultivated → one SourceConflict), `test_outdated_name` (麵包樹 → OutdatedName), `test_inferred_in_named_graph`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `build.py`, `reason.py`; add `uv run python -m treegraph.build` that runs Tasks 3–7 end to end and writes `data/artifacts/kg_stats.json` (`classes_used, entities, triples, inferred_triples, species, individuals`).
- [ ] **Step 4: Run** tests → PASS; full build prints stats.
- [ ] **Step 5: Commit** `feat: KG build, reasoning, data issues`.

### Task 8: Graph machine learning

**Files:**
- Create: `treegraph/graphml.py`
- Test: `tests/test_graphml.py`

**Interfaces:**
- Consumes: `kg.ttl` + inferred graph.
- Produces: `project(g, include_taxonomy: bool) -> networkx.Graph` (species nodes + trait, month, use, origin, district nodes; edges from species to those; taxonomy edges only when `include_taxonomy`); `communities(G) -> list[set[str]]` (Louvain, seed 42); `cross_family_groups(comms, species) -> list[{community, families: list[str], species: list[str], shared_features: list[str]}]` (communities whose species span ≥3 families, ranked by size, with the features most over-represented in the community); `node2vec_similar(taxon_id, k=5) -> list[(taxon_id, score)]`; `link_prediction_eval() -> {hits_at_10: float, mrr: float}` (hide 10% of species→trait edges, seed 42, score by embedding cosine). All written to `data/artifacts/graphml.json` with `insights: list[str]` left for a human to write and `limitations`.

- [ ] **Step 1: Write tests** on a fixture graph: `test_projection_excludes_taxonomy`, `test_louvain_deterministic` (two runs equal), `test_cross_family_detects` (fixture where 3 families share flower color/month), `test_link_prediction_metrics_in_range`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `graphml.py`.
- [ ] **Step 4: Run** tests → PASS; full run on the real KG; read the cross-family groups and write 1–3 sentences into `insights` (human judgment; flag in the PR if nothing interesting appears so the owner can choose the "data issues" discovery instead).
- [ ] **Step 5: Commit** `feat: graph ML (Louvain, node2vec, link prediction)`.

### Task 9: Plain RAG

**Files:**
- Create: `treegraph/rag.py`
- Test: `tests/test_rag.py`

**Interfaces:**
- Consumes: `species.json`, `kg.ttl` (asserted graph only), `llm.chat`.
- Produces: `build_corpus() -> list[Chunk]` (`Chunk = {id, text, source, taxon_id|None}`): wiki text split into ~400-character chunks, forestry announcements, campus page text, and one English+Chinese sentence per asserted fact group (e.g. per species origin/taxonomy, per species–district tree count); `build_index()` saves `data/artifacts/rag_index.npz` (bge-m3 embeddings) + `rag_chunks.json`; `rag_answer(question: str, k: int=8) -> {answer, chunks: list[{id, text, score}]}`.

- [ ] **Step 1: Write tests** `test_corpus_has_no_inferred_facts` (no chunk mentions an `occursIn` fact unless that species–district pair is directly in the inventory facts; check by building from a fixture where inference adds 臺北市 and asserting no chunk says the species occurs in 臺北市 as a city-level claim), `test_corpus_includes_structured_facts`, `test_answer_returns_chunks` (LLM mocked).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `rag.py`.
- [ ] **Step 4: Run** → PASS; build index on k.
- [ ] **Step 5: Commit** `feat: plain RAG baseline on shared corpus`.

### Task 10: GraphRAG

**Files:**
- Create: `treegraph/graphrag.py`, `treegraph/linking.py`
- Test: `tests/test_graphrag.py`

**Interfaces:**
- Consumes: KG (asserted + inferred), ontology summary, `llm.chat`, `normalize_zh`, `normalize_sci`.
- Produces: `link_entities(question: str) -> list[{iri, label, type, matched_text}]` (label index over zh labels, alt labels, synonyms, accepted names, district/place names, family/genus zh and Latin names; normalize both sides; longest match first); `graphrag_answer(question: str) -> {answer, entities, sparql: str|None, path: list[triple], triples: list[{s,p,o,source}], status: "ok"|"no_entity"|"error"}`. Strategy: link entities → LLM writes a SPARQL SELECT given the ontology summary (classes, properties, prefixes) and linked IRIs → run it (5 s, 500 rows) → if it fails or returns nothing, fall back to 2-hop neighborhood expansion of linked entities → LLM answers only from returned triples and cites them.

- [ ] **Step 1: Write tests** `test_link_variants` (`台灣欒樹`, `Koelreuteria`, `Pterocarpus indicus`, `大安區` all link), `test_no_entity` ("durian" → `status == "no_entity"` and no LLM call), `test_fallback_expansion_when_sparql_fails` (LLM mocked to return invalid SPARQL → path non-empty), `test_answer_cites_triples` (mocked).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `linking.py`, `graphrag.py`.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat: GraphRAG with entity linking and SPARQL fallback`.

### Task 11: Comparison set, API server and cache

**Files:**
- Create: `treegraph/compare.py`, `server/app.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Tasks 2–10 artifacts and functions.
- Produces: `data/artifacts/comparison.json` — 5 questions following ontology spec §1 (aggregation, multi-hop ×2, class hierarchy, single-species description), each `{id, question_en, question_zh, rag: {answer, chunks}, graphrag: {answer, path, triples, sparql}, winner, reason, ontology_role, faithfulness: {rag: float, graphrag: float}}`; `winner/reason/ontology_role` filled by the implementer after reading the answers (human judgment). Faithfulness = share of answer sentences the LLM judge marks as supported by the retrieved evidence.
- FastAPI endpoints (all JSON): `GET /api/stats` (kg_stats + contribution numbers), `/api/sources`, `/api/eda`, `/api/merges`, `/api/ontology`, `/api/ontology.ttl` (file), `/api/extractions?taxon_id=`, `/api/reasoning`, `/api/graphml`, `/api/comparison`, `/api/species` (list), `/api/species/{taxon_id}` (all fields + 1-hop KG neighborhood), `GET /api/graph?center=&depth=` (Cytoscape elements, ≤300 nodes), `POST /api/sparql {query}` (SELECT/ASK only, 5 s, 500 rows), `POST /api/ask {question, mode: "rag"|"graphrag"}` → result + `cached: bool`. Preset questions answer from `comparison.json` when the LLM call fails or exceeds 15 s; free questions then return `{status: "model_unavailable"}`. Serves the built frontend from `web/dist` with SPA fallback; listens on `127.0.0.1:8650`.

- [ ] **Step 1: Write tests** with FastAPI TestClient: `test_sparql_rejects_update` (INSERT → 400), `test_sparql_row_limit` (≤500), `test_ask_preset_falls_back_to_cache` (LLM mocked to time out → `cached: true` within the timeout), `test_ask_free_question_model_down` (→ `model_unavailable`), `test_species_unknown_404`, `test_species_page_payload_has_neighbors`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `compare.py` and `server/app.py`.
- [ ] **Step 4: Run** → PASS; run `uv run python -m treegraph.compare` live and fill in judgments.
- [ ] **Step 5: Commit** `feat: comparison set and API server`.

### Task 12: Evidence-wall website with demo mode

**Files:**
- Create: `web/` (Vite + React + TS), pages `web/src/pages/{Overview,Sources,Eda,EntityResolution,Ontology,Construction,Explorer,Reasoning,Ask,Comparison,GraphMl,Discoveries,Species,Campus,About}.tsx`, `web/src/components/{RubricBadge,DemoBar,TripleList,GraphView,Chart}.tsx`, `web/src/demo.ts`
- Test: `web/tests/smoke.spec.ts` (Playwright)

**Interfaces:**
- Consumes: Task 11 API.
- Produces: routes `/` (P0), `/sources` (P1), `/eda` (P2), `/entity-resolution` (P3), `/ontology` (P4), `/construction` (P5), `/explorer` (P6), `/reasoning` (P7), `/ask` (P8), `/comparison` (P9), `/graph-ml` (P10), `/discoveries` (P11), `/species/:taxonId` (P12), `/campus` (P13), `/about` (P14); content per spec §6. `RubricBadge` shows the rubric ids per page from one map in `demo.ts`. Demo mode (`?demo=1` or header button) per spec "Demo 模式": route order `/ → /ontology → /construction → /reasoning → /ask → /graph-ml → /discoveries → /species/<demo taxon> → /campus`, Next/Prev bar with step count, speaker note per step (hideable), large-font class on `<body>`, enlarged badges. `/ask` shows two columns (RAG chunks left, GraphRAG path + triples right), five preset buttons, and a `cached` label when applicable.
- Static export: `npm run export` builds `web/dist` and copies `data/artifacts/*.json` so the site works with `VITE_STATIC=1` from a local file server (Ask page then shows only preset answers).

- [ ] **Step 1: Write tests** `every route renders its title and at least one RubricBadge`, `demo mode Next walks the 9 steps in order`, `ask page shows both columns for preset question 1`, `species page for a gymnosperm shows "No flowering data"` (Review Focus 5), `cached label visible when API returns cached`.
- [ ] **Step 2: Run** `npx playwright test` → FAIL.
- [ ] **Step 3: Implement** the pages and components.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat: evidence-wall website and demo mode`.

### Task 13: Deploy on k, README, materials for teammates

**Files:**
- Create: `deploy/treegraph.service` (systemd user unit running `uv run uvicorn server.app:app --host 127.0.0.1 --port 8650`, `EnvironmentFile=%h/.config/treegraph/env` holding `PROMUS_API_KEY`), `README.md` (setup, `make build`, run, data and ontology description, licensing notes), `Makefile` (`fetch`, `build`, `index`, `compare`, `web`, `run`, `export`, `screenshots`), `scripts/screenshots.ts` (Playwright: full-page PNG of every route at 1920×1080 into `materials/screenshots/`), `materials/slides.md`
- Test: verification commands below

**Interfaces:**
- Consumes: everything.
- Produces: running site at `127.0.0.1:8650` on k; `materials/` folder copied to the vault at `期末專題/簡報素材/` containing screenshots, `slides.md` (contributions in the HackMD template with numbers from `/api/stats`, problem statement, 5 questions, comparison table, insight, limitations, English talk outline, likely Q&A), and the ontology PNG exported from the Ontology page.

- [ ] **Step 1: Deploy** — rsync repo to k, `uv sync`, build index, `systemctl --user enable --now treegraph`.
- [ ] **Step 2: Verify** on k: `curl -s 127.0.0.1:8650/api/stats` returns JSON with `triples > 0`; `curl -s 127.0.0.1:8650/ | grep -c "Taiwan Tree Graph"` ≥ 1.
- [ ] **Step 3: Generate materials** — `make screenshots`, write `materials/slides.md`, copy to the vault.
- [ ] **Step 4: Fallback check** — (a) laptop fallback: on the owner's Mac, `make run` starts the same server on `127.0.0.1:8650` from the committed artifacts (no rebuild, LLM still via PROMUS, preset answers cached); the owner points a Cloudflare Tunnel from the laptop at it when k is unreachable. (b) full offline: `make export`, serve `web/dist` with `python -m http.server`; all pages render, Ask shows preset answers.
- [ ] **Step 5: Commit and push** to a new public GitHub repo `treegraph` (owner confirms before the first push).

## Delivery order (deadline-driven, spec §8.5.1)
Tonight (12/16): Tasks 1–5 plus Task 12 pages P0, P4 with real ontology data and a partial P5 (live extraction on a few species) → screenshots to teammates. By 12/17 noon: Tasks 6–11 full runs, remaining pages, Task 13.
