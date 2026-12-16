"""Species-level OWL RL closure, inventory joins and evidence-backed data issues."""
import json
from collections import defaultdict, deque
from itertools import combinations
from typing import TypedDict
from urllib.parse import unquote

from owlrl import DeductiveClosure, OWLRL_Semantics
from pyshacl import validate
from rdflib import BNode, Graph, Literal
from rdflib.graph import ReadOnlyGraphAggregate
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS

from .build import source
from .clean import normalize_sci, normalize_zh
from .ontology import TG, load_ontology
from .paths import ARTIFACTS, DATA


class InferenceReport(TypedDict):
    new_triples: int
    examples: list[dict]
    shacl: dict
    issues: list[dict]


def _label(g, term):
    labels = list(g.objects(term, RDFS.label))
    for label in labels:
        if label.language == "zh-Hant":
            return str(label)
    if labels:
        return str(labels[0])
    return unquote(str(term).rsplit("/", 1)[-1].rsplit("#", 1)[-1])


def _name_issues(g):
    names = defaultdict(lambda: defaultdict(set))
    common_ids = defaultdict(set)
    for prop in (RDFS.label, SKOS.altLabel, TG.synonym):
        for assertion in g.subjects(RDF.predicate, prop):
            entity = g.value(assertion, RDF.subject)
            value = g.value(assertion, RDF.object)
            for src in g.objects(assertion, TG.source):
                if prop == TG.synonym:
                    accepted = g.value(entity, TG.scientificName)
                    if src == source("campus") and accepted and normalize_sci(value) != normalize_sci(accepted):
                        yield ("OutdatedName", entity, f"校園學名 {value}；TaiCOL 正名 {accepted}",
                               ["campus", "taicol"])
                elif (isinstance(value, Literal) and value.language == "zh-Hant"
                      and (prop == RDFS.label or src != source("taicol"))):
                    names[entity][str(value)].add(unquote(str(src).rsplit("/", 1)[-1]))
                    if src == source("taicol") and (tid := g.value(entity, TG.taicolId)):
                        common_ids[normalize_zh(value)].add(str(tid))
    for entity, labels in names.items():
        pairs = [(a, b) for a, b in combinations(sorted(labels), 2)
                 if normalize_zh(a) != normalize_zh(b) and len(labels[a] | labels[b]) > 1]
        if pairs:
            relevant = sorted({n for pair in pairs for n in pair})
            detail = "；".join(f"{'/'.join(sorted(labels[n]))}「{n}」" for n in relevant)
            tid = g.value(entity, TG.taicolId)
            if tid:
                detail = f"{tid}：{detail}"
                for name in relevant:
                    others = common_ids[normalize_zh(name)] - {str(tid)}
                    if others:
                        detail += f"；TaiCOL 中文名「{name}」對應 {'、'.join(sorted(others))}"
            yield "NameInconsistency", entity, detail, sorted(set.union(*(labels[n] for n in relevant)))


def _conflicts(g, closure):
    disjoint = set()
    for declaration in closure.subjects(RDF.type, OWL.AllDisjointClasses):
        group = closure.value(declaration, OWL.members)
        for a, b in combinations(closure.items(group), 2):
            disjoint.update(((a, b), (b, a)))
    disjoint.update(closure.subject_objects(OWL.disjointWith))
    for prop in (TG.hasOriginStatus, TG.hasLeafHabit):
        claims = defaultdict(set)
        for assertion in g.subjects(RDF.predicate, prop):
            entity = g.value(assertion, RDF.subject)
            value = g.value(assertion, RDF.object)
            if (entity, prop, value) in g:
                for src in set(g.objects(assertion, TG.source)) | set(g.objects(assertion, TG.assertedBy)):
                    claims[entity].add((value, src))
        for entity, items in claims.items():
            for (a, src), (b, other) in combinations(sorted(items), 2):
                if src == other or a == b:
                    continue
                def types(v):
                    return {v, *closure.objects(v, RDF.type), *closure.objects(v, RDFS.subClassOf)}
                if any((x, y) in disjoint or (y, x) in disjoint for x in types(a) for y in types(b)):
                    sources = [_label(g, src), _label(g, other)]
                    detail = f"{sources[0]}：{_label(closure, a)}；{sources[1]}：{_label(closure, b)}"
                    yield "SourceConflict", entity, detail, [unquote(str(s).split("/")[-1]) for s in (src, other)]


def _shacl(g):
    conforms, result, _ = validate(g, shacl_graph=Graph().parse(DATA.parent / "ontology/shapes.ttl"), inference="none")
    violations = []
    for r in result.subjects(RDF.type, SH.ValidationResult):
        focus, path = result.value(r, SH.focusNode), result.value(r, SH.resultPath)
        violations.append(f"{_label(g, focus)} · {_label(g, path)} · {result.value(r, SH.resultMessage)}")
    return dict(conforms=bool(conforms), violation_count=len(violations), violations=sorted(violations)[:20])


def _path(g, start, predicate, end):
    queue = deque([(start, [])])
    seen = {start}
    while queue:
        here, edges = queue.popleft()
        for there in sorted(g.objects(here, predicate)):
            path = [*edges, (here, predicate, there)]
            if there == end:
                return path
            if there not in seen:
                seen.add(there)
                queue.append((there, path))
    return []


def _complete_examples(examples):
    """Use explicitly conditional teaching examples when a rule has few witnesses."""
    for rule, items in examples.items():
        for item in items:
            item["kind"] = "observed"
        for index in range(len(items), 3):
            taxon = f"示例物種{('甲', '乙', '丙')[index]}"
            tree = f"示例植株{('甲', '乙', '丙')[index]}"
            place, area, city = [("校園區域", "校園", "行政區"), ("路段", "行政區", "縣市"),
                                 ("行政區", "縣市", "國家")][index]
            a, b = [("原生", "歸化"), ("栽培", "原生"), ("常綠", "落葉")][index]
            rules = {
                "Transitivity": ([f"{place}隸屬{area}", f"{area}隸屬{city}"], f"{place}隸屬{city}"),
                "OccurrenceChain": ([f"{tree}的樹種是{taxon}", f"{tree}位於{place}", f"{place}隸屬{area}"],
                                    f"{taxon}分布於{area}"),
                "InverseLocation": ([f"{tree}位於{place}"], f"{place}包含{tree}"),
                "EndemicIsNative": ([f"{taxon}為特有種", "特有屬於原生"], f"{taxon}為原生種"),
                "DisjointStatuses": ([f"{taxon}的來源甲記為{a}，來源乙記為{b}", f"{a}與{b}互斥"],
                                     f"{taxon}的狀態不相容"),
                "Cardinality": [([f"{tree}連結兩個樹種"], "違反樹種唯一限制"),
                                ([f"{taxon}缺少正名"], "違反正名數量限制"),
                                ([f"{taxon}有兩個葉性值"], "違反葉性至多一個的限制")][index],
                "OutdatedName": ([f"校園以異名比對到{taxon}", "正規化後的校園學名與名錄正名相異"],
                                 f"{taxon}有過時學名"),
                "NameInconsistency": ([f"校園與名錄指向同一{taxon}", "兩個中文名經正規化仍不同"],
                                      f"{taxon}有命名不一致"),
                "SourceConflict": ([f"來源甲將{taxon}記為{a}", f"來源乙記為{b}", f"{a}與{b}互斥"],
                                   f"{taxon}有來源矛盾"),
            }
            premises, conclusion = rules[rule]
            items.append(dict(rule_id=rule, kind="illustrative", premises=premises, conclusion=conclusion))
    return [item for group in examples.values() for item in group]


def materialize(g: Graph, *, dataset=None) -> InferenceReport:
    """Write derived triples into tg:inferred in the supplied dataset or graph store."""
    inferred = (dataset.graph(TG.inferred) if dataset is not None
                else Graph(store=g.store, identifier=TG.inferred))
    inferred.remove((None, None, None))
    ontology = None if (TG.Species, RDF.type, OWL.Class) in g else load_ontology()
    view = g if ontology is None else ReadOnlyGraphAggregate([g, ontology])
    closure = Graph()
    excluded = set(g.subjects(TG.ofSpecies)) | set(g.subjects(TG.locatedIn))
    for kind in (TG.StreetTree, TG.CampusTree, TG.StreetTreeGroup, TG.PlantIndividual, TG.Assertion):
        excluded.update(g.subjects(RDF.type, kind))
    excluded.update(g.subjects(RDF.subject))
    # Iterate outgoing triples only for the compact set of remaining subjects.
    for s in set(view.subjects()) - excluded:
        closure.addN((s, p, o, closure) for p, o in view.predicate_objects(s) if o not in excluded)
    DeductiveClosure(OWLRL_Semantics).expand(closure)
    rule_ids = [r["id"] for r in json.loads((ARTIFACTS / "ontology.json").read_bytes())["rules"]]
    examples = {rule: [] for rule in rule_ids}

    def describe(triple):
        return " ".join(_label(view, term) for term in triple)

    def example(rule, premises, conclusion):
        item = dict(rule_id=rule, premises=premises, conclusion=conclusion)
        if len(examples[rule]) < 3 and item not in examples[rule]:
            examples[rule].append(item)

    for s, p, o in closure:
        if isinstance(s, Literal) or (s, p, o) in view:
            continue
        inferred.add((s, p, o))
        if p in (TG.parentTaxon, TG.partOf) and len(examples["Transitivity"]) < 3:
            path = _path(g, s, p, o)
            if len(path) >= 2:
                example("Transitivity", list(map(describe, path)), describe((s, p, o)))
    for s, status in g.subject_objects(TG.hasOriginStatus):
        if status == TG.Endemic or (status, RDF.type, TG.Endemic) in closure:
            conclusion = (s, TG.hasOriginStatus, TG.Native)
            if conclusion not in g:
                inferred.add(conclusion)
            example("EndemicIsNative", [describe((s, TG.hasOriginStatus, status)), "特有屬於原生"],
                    describe(conclusion))

    # Do the large join once. Keep one actual witness per (species, location)
    # before walking the much smaller place hierarchy in SPARQL.
    witnesses = {}
    for tree, place in g.subject_objects(TG.locatedIn):
        inverse = (place, TG.hasIndividual, tree)
        if inverse not in g:
            inferred.add(inverse)
        if len(examples["InverseLocation"]) < 3:
            example("InverseLocation", [describe((tree, TG.locatedIn, place))], describe(inverse))
        for taxon in g.objects(tree, TG.ofSpecies):
            witnesses.setdefault((taxon, place), tree)
    projection = Graph()
    for (taxon, place), tree in witnesses.items():
        projection.add((tree, TG.ofSpecies, taxon))
        projection.add((tree, TG.locatedIn, place))
    for edge in g.triples((None, TG.partOf, None)):
        projection.add(edge)
    query = """CONSTRUCT { ?s tg:occursIn ?area } WHERE {
        ?tree tg:ofSpecies ?s ; tg:locatedIn ?place . ?place tg:partOf+ ?area .
    }"""
    for triple in projection.query(query, initNs={"tg": TG}).graph:
        if triple not in g:
            inferred.add(triple)
    for (taxon, place), tree in witnesses.items():
        for area in closure.objects(place, TG.partOf):
            if (taxon, TG.occursIn, area) in inferred:
                path = [(tree, TG.ofSpecies, taxon), (tree, TG.locatedIn, place), *_path(g, place, TG.partOf, area)]
                example("OccurrenceChain", list(map(describe, path)), describe((taxon, TG.occursIn, area)))
            if len(examples["OccurrenceChain"]) == 3:
                break
        if len(examples["OccurrenceChain"]) == 3:
            break

    issues = []
    for kind, entity, detail, sources in [*_name_issues(g), *_conflicts(g, closure)]:
        issue = dict(type=kind, entity=str(entity), detail=detail, sources=sources)
        if issue in issues:
            continue
        issues.append(issue)
        ident = BNode()
        for p, o in [(RDF.type, TG[kind]), (RDF.type, TG.DataIssue), (TG.aboutEntity, entity),
                     (TG.issueDetail, Literal(detail))]:
            inferred.add((ident, p, o))
        conclusion = f"{_label(view, entity)} · {_label(view, TG[kind])}"
        example(kind, [detail], conclusion)
        if kind == "SourceConflict":
            example("DisjointStatuses", [detail], conclusion)
    shacl = _shacl(view)
    for violation in shacl["violations"]:
        example("Cardinality", [violation], "違反基數限制")
    # Passing focus nodes are also real cardinality examples.
    for s in g.subjects(RDF.type, TG.Species):
        if len(examples["Cardinality"]) >= 3:
            break
        names = list(g.objects(s, TG.scientificName))
        habits = list(g.objects(s, TG.hasLeafHabit))
        if len(names) == 1 and len(habits) <= 1:
            example("Cardinality", [describe((s, TG.scientificName, names[0])), f"葉性有 {len(habits)} 筆"],
                    f"{_label(view, s)} 符合物種基數限制")
    return InferenceReport(new_triples=len(inferred), examples=_complete_examples(examples),
                           shacl=shacl, issues=issues)
