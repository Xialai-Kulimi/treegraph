"""GraphRAG: entity linking → LLM-written SPARQL → (fallback) 2-hop expansion → grounded answer."""
import json
import os
import re
import threading
from collections import defaultdict
from functools import cache

from rdflib import BNode, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS, XSD
from rdflib.plugins.sparql import prepareQuery

from . import llm, oxstore, provenance
from .build import node
from .linking import get_kg, label_of, link_entities
from .ontology import ID, TG
from .paths import ARTIFACTS

TIMEOUT, MAX_ROWS, MAX_TRIPLES = float(os.getenv("TREEGRAPH_SPARQL_TIMEOUT", "10")), 500, 200
NAMESPACES = dict(tg=TG, id=ID, rdf=RDF, rdfs=RDFS, skos=SKOS, xsd=XSD, owl=OWL)
PREFIXES = "\n".join(f"PREFIX {k}: <{v}>" for k, v in NAMESPACES.items())
INDIVIDUALS = (TG.StreetTree, TG.StreetTreeGroup, TG.CampusTree)
SKIP = {RDFS.label, SKOS.altLabel, OWL.sameAs, TG.wikidataQID, TG.inatId, TG.gbifId, TG.taicolId, TG.source,
        TG.assertedBy, TG.describedBy, RDFS.comment, TG.inatObservationCount}
PRIORITY = {TG.occursIn: 0, TG.treeCount: 0, TG.parentTaxon: 1, TG.scientificName: 1, TG.hasOriginStatus: 1,
            TG.cultivarOf: 1, TG.floweringIn: 2, TG.fruitingIn: 2, TG.hasUse: 2, TG.hasGrowthForm: 2,
            TG.hasFlowerColor: 2, TG.hasLeafHabit: 2, TG.hasLeafType: 2, TG.hasFruitType: 2,
            TG.hasLeafArrangement: 2, TG.hasConservationStatus: 2, TG.synonym: 3, RDF.type: 3,
            TG.description: 4, TG.partOf: 5}
NO_ENTITY = "在知識圖譜中找不到與問題相符的植物、地點或特徵，因此無法回答。"
NO_FACTS = "知識圖譜中沒有與這些實體相關的事實，因此無法回答。"


@cache
def ontology_text() -> str:
    data = json.loads((ARTIFACTS / "ontology.json").read_bytes())

    def short(iri):
        return "tg:" + iri.rsplit("#", 1)[1] if iri.startswith(str(TG)) else iri
    classes = [f"{short(c['iri'])} ⊑ {', '.join(c.get('parents') or [c.get('parent')])}" for c in data["classes"]]
    props = [f"{short(p['iri'])}: {p['domain']} → {p['range']}"
             for p in data["object_properties"] + data["data_properties"]]
    return "Classes:\n" + "\n".join(classes) + "\n\nProperties (domain → range):\n" + "\n".join(props)


def _examples() -> str:
    ficus, daan, moraceae = node("species", "t0046305"), node("District", "臺北市", "大安區"), node("family", "Moraceae")
    return f"""Example 1 — 大安區有哪些樹種的行道樹最多？
SELECT ?species ?name (SUM(COALESCE(?c, 1)) AS ?trees) WHERE {{
  VALUES ?kind {{ tg:StreetTree tg:StreetTreeGroup }}
  ?tree a ?kind ; tg:ofSpecies ?species ; tg:locatedIn ?road .
  OPTIONAL {{ ?tree tg:individualCount ?c }}
  ?road tg:partOf <{daan}> .
  ?species rdfs:label ?name . FILTER(langMatches(lang(?name), "zh-Hant"))
}} GROUP BY ?species ?name ORDER BY DESC(?trees) LIMIT 20

Example 2 — 榕樹（<{ficus}>）分布在哪些行政區、各有幾棵行道樹？
SELECT ?district ?name (SUM(COALESCE(?c, 1)) AS ?trees) WHERE {{
  VALUES ?kind {{ tg:StreetTree tg:StreetTreeGroup }}
  ?tree a ?kind ; tg:ofSpecies <{ficus}> ; tg:locatedIn ?road .
  OPTIONAL {{ ?tree tg:individualCount ?c }}
  ?road tg:partOf ?district . ?district a tg:District ; rdfs:label ?name .
}} GROUP BY ?district ?name ORDER BY DESC(?trees)
(Species-level presence without counts: <{ficus}> tg:occursIn ?district .)

Example 3 — 桑科有哪些樹在 3 月開花？
SELECT DISTINCT ?species ?name WHERE {{
  ?species tg:parentTaxon+ <{moraceae}> ; tg:floweringIn tg:Month3 ; rdfs:label ?name .
  FILTER(langMatches(lang(?name), "zh-Hant"))
}}"""


SPARQL_SYSTEM = ("You write one SPARQL 1.1 SELECT query for an RDF knowledge graph of Taiwanese trees. "
                 "Use only the listed classes, properties and the given entity IRIs. Months are tg:Month1 … "
                 "tg:Month12. Chinese labels use the language tag zh-Hant; filter them with langMatches(lang(?x), \"zh-Hant\"), never lang(?x) = \"zh-Hant\". Return only the query in a ```sparql "
                 "block, without PREFIX lines (they are added automatically). For ranking questions (which … most / top) use "
                 "ORDER BY with LIMIT 10, never LIMIT 1, so the answer can compare the leaders. "
                 "Seasons: spring = tg:Month3 tg:Month4 tg:Month5; summer = Month6–8; autumn = Month9–11; "
                 "winter = Month12, Month1, Month2. 'Same family' means sharing the tg:Family reached by tg:parentTaxon+. "
                 "Campus trees: ?tree a tg:CampusTree ; tg:locatedIn ?zone . ?zone tg:partOf <campus IRI>. "
                 "Street trees come in two classes: tg:StreetTree (one tree, mostly Taipei) and tg:StreetTreeGroup (a road segment "
                 "with tg:individualCount trees, New Taipei); always match both: VALUES ?kind { tg:StreetTree tg:StreetTreeGroup } "
                 "?tree a ?kind ; tg:locatedIn ?road . ?road tg:partOf <district IRI>. To count trees use "
                 "OPTIONAL { ?tree tg:individualCount ?c } and SUM(COALESCE(?c, 1)), not COUNT(?tree). "
                 "Same family: ?sp tg:parentTaxon+ ?fam . ?fam a tg:Family . <given species> tg:parentTaxon+ ?fam. "
                 "Never invent IRIs; use only the linked entity IRIs. Match species by IRI, never by comparing labels: "
                 "when a name links to several species, use VALUES ?sp { <iri1> <iri2> } and let the other patterns decide. "
                 "Any ?district must be typed: ?district a tg:District. Genus and family: ?sp tg:parentTaxon+ ?g . ?g a tg:Genus . "
                 "?sp tg:parentTaxon+ ?f . ?f a tg:Family. Origin status: ?sp tg:hasOriginStatus ?o . ?o rdfs:label ?oName. "
                 "When the question is about species, also SELECT their tg:scientificName. When it names two places, "
                 "add a column saying which place each row belongs to (BIND(\"台科大\" AS ?where) inside each UNION branch). "
                 "Apply these rules directly; do not deliberate over conventions. For list questions return DISTINCT "
                 "name columns only (no counts unless asked).")


REASONING_FORMAT = """

Think in exactly this format, each step once, then stop thinking:
1. Entities: the linked IRIs this question needs.
2. Pattern: which example or rule above matches (one line).
3. Query: write the query once.
4. Check: one line — every IRI is from the linked entities, every variable in SELECT is bound.
Example of the thinking:
1. Entities: 樟樹 <…/species/t0054151>, 大安區 <…/District/臺北市/大安區>.
2. Pattern: street trees in a district — rule "Street trees".
3. Query: SELECT (COUNT(?t) AS ?n) WHERE { ?t a tg:StreetTree ; tg:ofSpecies <…t0054151> ; tg:locatedIn ?r . ?r tg:partOf <…大安區> }
4. Check: IRIs linked, ?n bound. Done."""


def generate_sparql(question: str, entities: list[dict]) -> str:
    linked = "\n".join(f"- {e['matched_text']} → <{e['iri']}> ({e['type']}, {e['label']})" for e in entities)
    prompt = (f"{PREFIXES}\n\n{ontology_text()}\n\n{_examples()}\n\nLinked entities:\n{linked}\n\n"
              f"Question: {question}")
    # The examples carry the patterns; with thinking on, the model rewrote the same query a dozen times.
    thinking = os.getenv("TREEGRAPH_SPARQL_THINKING", "0") == "1"
    system = SPARQL_SYSTEM + (REASONING_FORMAT if thinking else "")
    text = llm.chat([{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    thinking=thinking)
    block = re.search(r"```(?:sparql)?\s*(.*?)```", text, re.S | re.I)
    return (block.group(1) if block else text).strip()


def run_sparql(query: str, *, timeout=TIMEOUT, limit=MAX_ROWS, graph=None) -> dict:
    """Run a SELECT/ASK query in a worker thread; ``status`` is ``ok`` or ``error``."""
    try:
        prepared = prepareQuery(query, initNs=NAMESPACES)
    except Exception as exc:  # parse errors from pyparsing / rdflib
        return dict(status="error", error=f"parse error: {exc}", vars=[], rows=[])
    kind = prepared.algebra.name
    if kind not in ("SelectQuery", "AskQuery"):
        return dict(status="error", error=f"only SELECT/ASK are allowed, got {kind}", vars=[], rows=[])
    g = graph if graph is not None else get_kg()
    box = {}

    def work():
        try:
            names, rows = oxstore.query(g, query, PREFIXES, limit)
            box.update(vars=names, rows=rows)
        except Exception as exc:
            box["error"] = f"{type(exc).__name__}: {exc}"

    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(timeout)
    if worker.is_alive():
        return dict(status="error", error=f"timeout after {timeout:g} s", vars=[], rows=[])
    if "error" in box:
        return dict(status="error", error=box["error"], vars=[], rows=[])
    return dict(status="ok", error=None, **box)


def _source(ds, triple):
    if triple in ds.graph(TG.asserted):
        return "asserted"
    if triple in ds.graph(TG.inferred):
        return "inferred"
    return "aggregate"


def _is_individual(ds, term):
    return any((term, RDF.type, cls) in ds for cls in INDIVIDUALS)


def _keep(p, o):
    if p in SKIP or isinstance(o, BNode) or str(p).startswith(str(OWL)):
        return False
    if p == RDF.type:
        return isinstance(o, URIRef) and str(o).startswith(str(TG))
    return not (isinstance(o, URIRef) and str(o).startswith((str(OWL), str(RDFS))))


def _clip(o):
    if isinstance(o, Literal) and len(str(o)) > 160:
        return Literal(str(o)[:160] + "…", lang=o.language)
    return o


def expand(ds, iris, cap=MAX_TRIPLES) -> list[tuple]:
    """2-hop neighbourhood; plant individuals are aggregated into tree counts instead of listed."""
    hop1, seen = [], set()

    def add(bucket, s, p, o):
        if (s, p, o) not in seen:
            seen.add((s, p, o))
            bucket.append((s, p, o))

    for e in map(URIRef, iris):
        counts = defaultdict(int)
        for p, o in ds.predicate_objects(e):
            if _is_individual(ds, o):
                counts[p] += 1
            elif _keep(p, o):
                add(hop1, e, p, _clip(o))
        for s, p in ds.subject_predicates(e):
            if isinstance(s, BNode) or p in SKIP or str(p).startswith(str(OWL)):
                continue
            if _is_individual(ds, s):
                counts[p] += int(ds.value(s, TG.individualCount) or 1)
            else:
                add(hop1, s, p, e)
        for p, n in counts.items():
            if p in (TG.ofSpecies,):
                add(hop1, e, TG.treeCount, Literal(n))
            else:
                add(hop1, e, TG.individualsRecorded, Literal(n))
    hop1.sort(key=lambda t: PRIORITY.get(t[1], 6))
    triples = hop1[:cap]
    linked = set(map(URIRef, iris))
    frontier = []
    for s, p, o in triples:
        for n in (s, o):
            if isinstance(n, URIRef) and n not in linked and n not in frontier and not str(n).startswith(str(TG)):
                frontier.append(n)
    hop2 = []
    for n in frontier:
        for p, o in ds.predicate_objects(n):
            if p in (TG.parentTaxon, TG.occursIn, TG.hasOriginStatus, TG.floweringIn, TG.partOf) and _keep(p, o) \
                    and not _is_individual(ds, o):
                add(hop2, n, p, o)
    hop2.sort(key=lambda t: PRIORITY.get(t[1], 6))
    return (triples + hop2)[:cap]


def _short(p):
    text = str(p)
    for prefix, ns in NAMESPACES.items():
        if text.startswith(str(ns)):
            return f"{prefix}:{text[len(str(ns)):]}"
    return text


def _rows_to_triples(ds, result, query=""):
    triples, path = [], []
    names = result["vars"]
    for i, row in enumerate(result["rows"]):
        values = [row.get(n) for n in names]
        head = values[0] if len(names) > 1 else Literal(f"row {i + 1}")
        others = list(zip(names[1:], values[1:])) if len(names) > 1 else [(names[0], values[0])]
        for name, value in others:
            if value is None:
                continue
            triples.append(dict(s=label_of(ds, head) if head is not None else "", p=name,
                                o=label_of(ds, value), via="sparql"))
            path.append([str(head), name, str(value)])
    return provenance.enrich(ds, triples, path, query), path


ANSWER_SYSTEM = ("你是臺灣樹木知識圖譜助理。只能根據提供的三元組回答，不得加入三元組以外的知識。"
                 "每個敘述後面用方括號標註所依據的三元組編號，例如 [t3]。"
                 "標示為 inferred 的三元組是推理得到的，可以使用。標示為 via sparql 的三元組是下方查詢的完整結果："
                 "查詢有 ORDER BY 時，結果已依該欄排序，第一列就是排名最高者。若三元組不足以回答，請直接說明。請一律使用繁體中文回答。")


def graphrag_answer(question: str) -> dict:
    entities = link_entities(question)
    if not entities:
        return dict(answer=NO_ENTITY, entities=[], sparql=None, path=[], triples=[], status="no_entity")
    ds = get_kg()
    query = generate_sparql(question, entities)
    result = run_sparql(query, graph=ds)
    sparql = None
    if result["status"] == "ok" and result["rows"]:
        triples, path = _rows_to_triples(ds, result, query)
        sparql = query
    else:
        raw = expand(ds, [e["iri"] for e in entities])
        triples = [dict(s=label_of(ds, s), p=_short(p), o=label_of(ds, o), source=_source(ds, (s, p, o)))
                   for s, p, o in raw]
        path = [[str(s), str(p), str(o)] for s, p, o in raw]
    if not triples:
        return dict(answer=NO_FACTS, entities=entities, sparql=sparql, path=[], triples=[], status="error")
    via = ", via sparql" if sparql else ""
    facts = "\n".join(f"[t{i + 1}] {t['s']} | {t['p']} | {t['o']} ({t['source']}{via})" for i, t in enumerate(triples))
    answer = llm.chat([{"role": "system", "content": ANSWER_SYSTEM},
                       {"role": "user", "content": (f"查詢：\n{sparql}\n\n" if sparql else "") + f"三元組：\n{facts}\n\n問題：{question}"}],
                      thinking=False)
    return dict(answer=answer, entities=entities, sparql=sparql, path=path, triples=triples, status="ok")
