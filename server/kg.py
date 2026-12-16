"""The KG held in memory: loaded once in a background thread, with per-species counts precomputed."""
import re
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

from rdflib import BNode, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS

from treegraph import linking
from treegraph.build import node
from treegraph.linking import label_of
from treegraph.ontology import ID, TG

IDS, TGS = str(ID), str(TG)
INDIVIDUAL_KINDS = {"tree", "group", "campus-tree"}
KIND_TYPES = {"species": "Species", "genus": "Genus", "family": "Family", "order": "Order", "District": "District",
              "City": "City", "Country": "Place", "Road": "Place", "Park": "Place", "Campus": "Campus",
              "CampusZone": "CampusZone", "source": "Source", "use": "Use", "redlist": "Trait"}
# Checked in order against the node's classes (rdf:type plus rdfs:subClassOf closure).
CLASS_TYPES = [(TG.Month, "Month"), (TG.OriginStatus, "OriginStatus"), (TG.Use, "Use"), (TG.Trait, "Trait"),
               (TG.ConservationStatus, "Trait"), (TG.DataIssue, "DataIssue"), (TG.InformationSource, "Source"),
               (TG.Species, "Species"), (TG.Genus, "Genus"), (TG.Family, "Family"), (TG.Order, "Order"),
               (TG.Taxon, "Taxon"), (TG.District, "District"), (TG.City, "City"), (TG.CampusZone, "CampusZone"),
               (TG.Campus, "Campus"), (TG.Place, "Place")]
HUBS = {"Month", "Trait", "Use", "OriginStatus", "Source", "DataIssue"}
OUT_SKIP = {RDF.type, RDFS.label, SKOS.altLabel, OWL.sameAs, RDFS.comment, RDFS.subClassOf, TG.source,
            TG.assertedBy, TG.hasIndividual}
IN_PREDICATES = [TG.parentTaxon, TG.cultivarOf, TG.occursIn, TG.partOf, TG.hasOriginStatus, TG.floweringIn,
                 TG.fruitingIn, TG.hasUse, TG.hasGrowthForm, TG.hasLeafHabit, TG.hasFlowerColor, TG.hasLeafType,
                 TG.hasFruitType, TG.hasLeafArrangement, TG.hasBark, TG.hasTrait, TG.hasConservationStatus,
                 TG.describedBy, TG.linkedTo, TG.depictedIn]
PRIORITY = {TG.parentTaxon: 0, TG.cultivarOf: 0, "trees": 1, TG.hasOriginStatus: 2, TG.occursIn: 3,
            TG.floweringIn: 4, TG.fruitingIn: 4, TG.hasGrowthForm: 4, TG.hasLeafHabit: 4, TG.hasFlowerColor: 4,
            TG.hasLeafType: 4, TG.hasFruitType: 4, TG.hasLeafArrangement: 4, TG.hasBark: 4, TG.hasTrait: 4,
            TG.hasUse: 4, TG.hasConservationStatus: 5, TG.partOf: 5, TG.describedBy: 7}
TRAIT_PREDICATES = [TG.hasOriginStatus, TG.hasConservationStatus, TG.hasGrowthForm, TG.hasLeafHabit,
                    TG.hasLeafType, TG.hasLeafArrangement, TG.hasFlowerColor, TG.hasFruitType, TG.hasBark,
                    TG.hasTrait, TG.hasUse]


def id_parts(term) -> list[str] | None:
    text = str(term)
    if not text.startswith(IDS):
        return None
    return [unquote(p) for p in text[len(IDS):].split("/")]


def local(term) -> str:
    text = str(term)
    for ns, prefix in ((TGS, ""), (IDS, "")):
        if text.startswith(ns):
            return prefix + unquote(text[len(ns):])
    return text


def species_iri(taxon_id: str) -> URIRef:
    return node("species", taxon_id)


class KG:
    """Loads the startup KG snapshot in a daemon thread."""

    def __init__(self, path: Path, *, loader=None):
        self.path = Path(path)
        self.loader = loader or linking.load_kg
        self.status, self.error = "idle", None
        self.ds = None
        self.counts: dict = {}
        self.campus: dict = {}
        self.loaded_at = None
        self._started = False
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._types: dict = {}

    @property
    def ready(self) -> bool:
        return self.ds is not None

    def start(self):
        with self._lock:
            if self._started:
                return
            self._started = True
            self.status = "loading"
        threading.Thread(target=self._run, name="kg-loader", daemon=True).start()

    def wait_ready(self, timeout=None) -> bool:
        return self._ready.wait(timeout)

    def _run(self):
        try:
            self._load()
        except Exception as exc:
            self.error = f"{type(exc).__name__}: {exc}"
            self.status = "error"

    def _load(self):
        self.status = "loading" if not self.ready else "reloading"
        ds = self.loader(self.path)
        where = {}
        for tree, _, place in ds.triples((None, TG.locatedIn, None)):
            where[tree] = place
        counts, campus = defaultdict(Counter), defaultdict(lambda: defaultdict(set))
        for ind, _, sp in ds.triples((None, TG.ofSpecies, None)):
            kind, target = id_parts(ind), id_parts(sp)
            if not kind or not target or len(target) < 2:
                continue
            tid, place = "/".join(target[1:]), id_parts(where.get(ind, ""))
            if kind[0] in ("tree", "group") and place and place[0] == "Road" and len(place) >= 3:
                n = int(ds.value(ind, TG.individualCount) or 1) if kind[0] == "group" else 1
                counts[tid][place[1], place[2]] += n
            elif kind[0] == "campus-tree" and place and place[0] == "CampusZone":
                scenes = campus[tid]["/".join(place[1:])]
                scenes.update(local(scene).rsplit("/", 1)[-1] for scene in ds.objects(ind, TG.depictedIn))
        linking.use_kg(ds)
        linking.get_index()  # entity-linking index for /api/ask, built once here
        with self._lock:
            self.ds, self.counts, self.campus = ds, dict(counts), dict(campus)
            self.asserted, self.inferred = ds.graph(TG.asserted), ds.graph(TG.inferred)
            self._types = {}
            self.loaded_at = time.time()
            self.status = "ready"
        self._ready.set()

    # ---- per-species precomputed views -------------------------------------------------------
    def districts(self, tid) -> list[dict]:
        rows = [dict(city=c, district=d, count=n) for (c, d), n in self.counts.get(tid, {}).items()]
        return sorted(rows, key=lambda r: (-r["count"], r["city"], r["district"]))

    def taipei_count(self, tid) -> int:
        return sum(n for (city, _), n in self.counts.get(tid, {}).items() if city == "臺北市")

    def total_count(self, tid) -> int:
        return sum(self.counts.get(tid, {}).values())

    def has(self, term) -> bool:
        return next(self.ds.predicate_objects(term), None) is not None or \
            next(self.ds.subject_predicates(term), None) is not None

    # ---- typing and labels --------------------------------------------------------------------
    def node_type(self, term) -> str:
        if term in self._types:
            return self._types[term]
        parts = id_parts(term)
        kind = KIND_TYPES.get(parts[0], "Other") if parts else None
        if kind is None:
            if re.fullmatch(re.escape(TGS) + r"Month\d+", str(term)):
                kind = "Month"
            else:
                classes = set()
                for c in [term, *self.ds.objects(term, RDF.type)]:
                    classes.update(self.ds.transitive_objects(c, RDFS.subClassOf))
                kind = next((name for cls, name in CLASS_TYPES if cls in classes), "Other")
        self._types[term] = kind
        return kind

    def label(self, term) -> str:
        return label_of(self.ds, term)

    def is_inferred(self, triple) -> bool:
        return triple in self.inferred and triple not in self.asserted

    # ---- Cytoscape neighbourhoods -------------------------------------------------------------
    def _skip_node(self, term, center) -> bool:
        if isinstance(term, (BNode, Literal)):
            return True
        parts = id_parts(term)
        if parts and (parts[0] in INDIVIDUAL_KINDS or (parts[0] == "Road" and term != center)):
            return True
        text = str(term)
        return not (text.startswith(IDS) or text.startswith(TGS))

    def _edges_of(self, n, center):
        out = []
        for p, o in self.ds.predicate_objects(n):
            if p in OUT_SKIP or str(p).startswith(str(OWL)) or self._skip_node(o, center):
                continue
            out.append((n, p, o))
        for p in IN_PREDICATES:
            for s in self.ds.subjects(p, n):
                if not self._skip_node(s, center):
                    out.append((s, p, n))
        parts = id_parts(n)
        if parts and parts[0] == "District" and len(parts) == 3:
            district = tuple(parts[1:])
            for tid, counts in self.counts.items():
                if district in counts:
                    out.append((species_iri(tid), "trees", n, counts[district]))
        if parts and parts[0] == "species":
            tid = "/".join(parts[1:])
            for row in self.districts(tid):
                out.append((n, "trees", node("District", row["city"], row["district"]), row["count"]))
            for zone in self.campus.get(tid, []):
                out.append((n, "campus", node("CampusZone", zone), None))
        return sorted(out, key=lambda e: PRIORITY.get(e[1], 6))

    def _node(self, term):
        return {"data": dict(id=str(term), label=self.label(term), type=self.node_type(term))}

    def _edge(self, edge):
        s, p, o = edge[:3]
        if p == "trees":
            return {"data": dict(id=f"{s} trees {o}", source=str(s), target=str(o),
                                 label=f"{edge[3]} street trees", inferred=False)}
        if p == "campus":
            return {"data": dict(id=f"{s} campus {o}", source=str(s), target=str(o), label="planted at",
                                 inferred=False)}
        return {"data": dict(id=f"{s} {local(p)} {o}", source=str(s), target=str(o), label=local(p),
                             inferred=self.is_inferred((s, p, o)))}

    def neighborhood(self, center, depth=1, max_nodes=300, max_edges=1200) -> dict:
        center = URIRef(str(center))
        nodes, edges = {center: self._node(center)}, {}
        frontier = [center]
        for level in range(max(1, min(depth, 2))):
            following = []
            for n in frontier:
                if n != center and self.node_type(n) in HUBS:
                    continue
                for edge in self._edges_of(n, center):
                    if len(edges) >= max_edges:
                        break
                    s, o = edge[0], edge[2]
                    other = o if s == n else s
                    if other not in nodes:
                        if len(nodes) >= max_nodes:
                            continue
                        nodes[other] = self._node(other)
                        following.append(other)
                    data = self._edge(edge)
                    edges.setdefault(data["data"]["id"], data)
            frontier = following
        return dict(nodes=list(nodes.values()), edges=list(edges.values()))

    def overview(self, max_species=150) -> dict:
        """Most-planted species with their family and order (used when no center is given)."""
        top = sorted(self.counts, key=lambda t: -self.total_count(t))[:max_species]
        nodes, edges = {}, {}

        def link(child, parent):
            if parent not in nodes and len(nodes) >= 300:
                return
            nodes.setdefault(parent, self._node(parent))
            data = self._edge((child, TG.parentTaxon, parent))
            data["data"]["inferred"] = (child, TG.parentTaxon, parent) not in self.asserted
            edges[data["data"]["id"]] = data

        for tid in top:
            sp = species_iri(tid)
            nodes[sp] = self._node(sp)
            family = next((a for a in self.ds.transitive_objects(sp, TG.parentTaxon)
                           if a != sp and self.node_type(a) == "Family"), None)
            if family is not None:
                link(sp, family)
        for family in [n for n in list(nodes) if self.node_type(n) == "Family"]:
            for order in self.ds.objects(family, TG.parentTaxon):
                if self.node_type(order) == "Order":
                    link(family, order)
        return dict(nodes=list(nodes.values()), edges=list(edges.values()))

    # ---- species page --------------------------------------------------------------------------
    def traits(self, tid) -> list[dict]:
        sp = species_iri(tid)
        seen, rows = set(), []
        for a in self.ds.subjects(RDF.subject, sp):
            p, o, src = (self.ds.value(a, prop) for prop in (RDF.predicate, RDF.object, TG.source))
            if p not in TRAIT_PREDICATES or o is None or (p, o, src) in seen:
                continue
            seen.add((p, o, src))
            rows.append(self._trait(p, o, local(src).removeprefix("source/") if src is not None else None))
        asserted = {(p, o) for p, o, _ in seen}
        for p in TRAIT_PREDICATES:
            for o in self.ds.objects(sp, p):
                if (p, o) not in asserted:
                    asserted.add((p, o))
                    rows.append(self._trait(p, o, "inferred" if self.is_inferred((sp, p, o)) else "kg"))
        order = {p: i for i, p in enumerate(TRAIT_PREDICATES)}
        return sorted(rows, key=lambda r: (order.get(TG[r["predicate"]], 99), r["value"], r["source"] or ""))

    def _trait(self, p, o, source):
        return dict(predicate=local(p), predicate_label=self.label(p), value=local(o), value_label=self.label(o),
                    source=source)
