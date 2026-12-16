"""Graph machine learning over the species–feature projection of the knowledge graph.

Louvain communities, node2vec embeddings (numpy biased walks + gensim skip-gram) and a
link-prediction check. Every stochastic step is seeded with 42.
"""
import json
import math
import zlib
from collections import Counter, defaultdict
from urllib.parse import unquote

import networkx as nx
import numpy as np
from rdflib import Dataset, Graph, Literal
from rdflib.namespace import RDF, RDFS

from .ontology import ID, TG
from .paths import ARTIFACTS, write_json

SEED = 42
SPECIES_CLASSES = (TG.Species, TG.InfraspecificTaxon, TG.Cultivar)
TRAIT_PROPERTIES = (TG.hasTrait, TG.hasLeafType, TG.hasLeafArrangement, TG.hasFlowerColor, TG.hasFruitType,
                    TG.hasBark, TG.hasLeafHabit, TG.hasGrowthForm)
# Species→attribute edges used for link prediction (district and taxonomy edges are excluded).
PREDICTABLE = ("trait:", "month:", "fruiting:", "origin:", "use:")
TAXONOMY = ("genus:", "family:")


def _local(term) -> str:
    return unquote(str(term).rsplit("/", 1)[-1].rsplit("#", 1)[-1])


def _label(g, term, lang="zh-Hant"):
    fallback = None
    for value in g.objects(term, RDFS.label):
        if isinstance(value, Literal) and value.language == lang:
            return str(value)
        fallback = fallback or str(value)
    return fallback or _local(term)


def _english(g, term):
    return _label(g, term, "en")


def load_graph(path=None) -> Graph:
    """Asserted graph: ``kg.ttl`` (N-Triples) or the ``tg:asserted`` graph of ``kg.trig``."""
    path = path or ARTIFACTS / "kg.ttl"
    if str(path).endswith(".trig"):
        ds = Dataset()
        ds.parse(path, format="trig")
        return ds.graph(TG.asserted)
    return Graph().parse(path, format="nt")


def _species_nodes(g):
    nodes = set()
    for cls in SPECIES_CLASSES:
        nodes.update(s for s in g.subjects(RDF.type, cls) if str(s).startswith(str(ID["species/"])))
    return sorted(nodes)


def _district_of(g):
    """Map every place to the District that contains it, following asserted partOf links."""
    districts = set(g.subjects(RDF.type, TG.District))
    parent = {s: o for s, o in g.subject_objects(TG.partOf)}
    found = {}

    def walk(place):
        seen = []
        while place is not None and place not in found and place not in districts and place not in seen:
            seen.append(place)
            place = parent.get(place)
        result = found.get(place, place if place in districts else None)
        for p in seen:
            found[p] = result
        return result
    return walk


def _taxonomy(g, sp):
    """Genus and family reached through asserted parentTaxon links."""
    out, node, seen = {}, sp, set()
    while node is not None and node not in seen:
        seen.add(node)
        for kind in (TG.Genus, TG.Family):
            if (node, RDF.type, kind) in g:
                out.setdefault(kind, node)
        node = next(iter(sorted(g.objects(node, TG.parentTaxon))), None)
    return out


def species_info(g) -> dict:
    """taxon_id → {zh, sci, family, family_zh, features: set[str]} for every species node."""
    info = {}
    district = _district_of(g)
    counts = defaultdict(Counter)
    for kind in (TG.StreetTree, TG.CampusTree, TG.StreetTreeGroup):
        for organism in g.subjects(RDF.type, kind):
            taxon, place = g.value(organism, TG.ofSpecies), g.value(organism, TG.locatedIn)
            d = district(place) if place is not None else None
            if taxon is not None and d is not None:
                n = g.value(organism, TG.individualCount) if kind == TG.StreetTreeGroup else 1
                counts[taxon]["district:" + _label(g, d)] += int(n or 1)
    for sp in _species_nodes(g):
        features = {}
        for prop in TRAIT_PROPERTIES:
            for o in g.objects(sp, prop):
                features["trait:" + _local(o)] = 1.0
        for prop, prefix in ((TG.floweringIn, "month:"), (TG.fruitingIn, "fruiting:")):
            for o in g.objects(sp, prop):
                features[prefix + _local(o).removeprefix("Month")] = 1.0
        for o in g.objects(sp, TG.hasOriginStatus):
            features["origin:" + _local(o)] = 1.0
        for o in g.objects(sp, TG.hasUse):
            features["use:" + _english(g, o)] = 1.0
        for name, n in counts[sp].items():
            features[name] = math.log1p(n)
        tax = _taxonomy(g, sp)
        family, genus = tax.get(TG.Family), tax.get(TG.Genus)
        info[_local(sp)] = dict(
            zh=_label(g, sp), sci=str(g.value(sp, TG.scientificName) or ""),
            family=str(g.value(family, TG.scientificName)) if family is not None else None,
            family_zh=_label(g, family) if family is not None else None,
            genus=str(g.value(genus, TG.scientificName)) if genus is not None else None,
            features=features)
    return info


def project(g, include_taxonomy: bool, *, info=None) -> nx.Graph:
    """Species (taxon_id) linked to trait/month/use/origin/district nodes; taxonomy only on request."""
    info = info if info is not None else species_info(g)
    G = nx.Graph()
    for tid in sorted(info):
        row = info[tid]
        G.add_node(tid, kind="species")
        for feature in sorted(row["features"]):
            G.add_node(feature, kind="feature")
            G.add_edge(tid, feature, weight=row["features"][feature])
        if include_taxonomy:
            for key, prefix in (("genus", "genus:"), ("family", "family:")):
                if row.get(key):
                    G.add_node(prefix + row[key], kind="taxon")
                    G.add_edge(tid, prefix + row[key], weight=1.0)
    return G


def communities(G) -> list[set[str]]:
    import community as community_louvain
    partition = community_louvain.best_partition(G, weight="weight", random_state=SEED)
    groups = defaultdict(set)
    for node in sorted(partition):
        groups[partition[node]].add(node)
    return sorted(groups.values(), key=lambda c: (-len(c), min(c)))


def _members(comm, species):
    return sorted(n for n in comm if n in species)


def over_represented(members, species, top=5, min_support=3):
    """Features whose share inside ``members`` most exceeds their share across all species."""
    total = Counter(f for row in species.values() for f in row["features"])
    inside = Counter(f for m in members for f in species[m]["features"])
    scored = []
    for feature, n in inside.items():
        if n < min_support or feature.startswith(TAXONOMY):
            continue
        ratio = (n / len(members)) / (total[feature] / len(species))
        scored.append((-ratio, -n, feature))
    return [f for _, _, f in sorted(scored)[:top]]


def cross_family_groups(comms, species) -> list[dict]:
    groups = []
    for index, comm in enumerate(comms):
        members = _members(comm, species)
        families = Counter(species[m]["family"] for m in members if species[m].get("family"))
        if len(families) >= 3:
            groups.append(dict(community=index, families=[f for f, _ in families.most_common()],
                               species=members, shared_features=over_represented(members, species)))
    return sorted(groups, key=lambda g: (-len(g["species"]), g["community"]))


def family_purity(comms, species) -> float:
    shares = []
    for comm in comms:
        families = Counter(species[m]["family"] for m in _members(comm, species) if species[m].get("family"))
        n = sum(families.values())
        if n >= 2:
            shares.append(families.most_common(1)[0][1] / n)
    return round(float(np.mean(shares)), 4) if shares else 0.0


# --- node2vec -------------------------------------------------------------------------------

def _walks(G, *, p=1.0, q=0.5, length=20, per_node=10, seed=SEED):
    rng = np.random.default_rng(seed)
    nodes = sorted(G.nodes)
    neighbours = {n: sorted(G.neighbors(n)) for n in nodes}
    weights = {n: np.array([G[n][x].get("weight", 1.0) for x in neighbours[n]], dtype=float) for n in nodes}
    sets = {n: set(v) for n, v in neighbours.items()}
    walks = []
    for _ in range(per_node):
        for start in rng.permutation(len(nodes)):
            walk = [nodes[start]]
            while len(walk) < length:
                current = walk[-1]
                options = neighbours[current]
                if not options:
                    break
                w = weights[current].copy()
                if len(walk) > 1:
                    prev = walk[-2]
                    for i, x in enumerate(options):
                        if x == prev:
                            w[i] /= p
                        elif x not in sets[prev]:
                            w[i] /= q
                walk.append(options[rng.choice(len(options), p=w / w.sum())])
            walks.append([str(n) for n in walk])
    return walks


def _stable_hash(value):
    return zlib.crc32(str(value).encode())


def embed(G, *, dim=64, seed=SEED) -> dict[str, np.ndarray]:
    from gensim.models import Word2Vec
    model = Word2Vec(_walks(G, seed=seed), vector_size=dim, window=5, sg=1, min_count=1, seed=seed,
                     workers=1, hashfxn=_stable_hash, epochs=5)
    return {node: model.wv[node] for node in model.wv.index_to_key}


_STATE: dict = {}


def fit(G):
    """Train embeddings on ``G`` and keep them for :func:`node2vec_similar`."""
    _STATE.update(graph=G, vectors=embed(G))
    return _STATE["vectors"]


def _cos(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def node2vec_similar(taxon_id, k=5, *, vectors=None, graph=None) -> list[tuple[str, float]]:
    vectors = vectors if vectors is not None else _STATE.get("vectors")
    graph = graph if graph is not None else _STATE.get("graph")
    if vectors is None or graph is None:
        raise RuntimeError("call fit(G) first")
    if taxon_id not in vectors:
        return []
    species = [n for n, d in graph.nodes(data=True) if d.get("kind") == "species" and n != taxon_id and n in vectors]
    scored = sorted(((round(_cos(vectors[taxon_id], vectors[n]), 4), n) for n in species), key=lambda x: (-x[0], x[1]))
    return [(n, s) for s, n in scored[:k]]


def link_prediction_eval(G=None, *, fraction=0.1, seed=SEED) -> dict:
    """Hide ``fraction`` of species→attribute edges, retrain, rank the hidden target among same-kind nodes."""
    G = G if G is not None else _STATE["graph"]
    edges = sorted((s, f) for s, f in ((u, v) if G.nodes[u].get("kind") == "species" else (v, u) for u, v in G.edges)
                   if G.nodes[s].get("kind") == "species" and f.startswith(PREDICTABLE))
    if not edges:
        return dict(hits_at_10=0.0, mrr=0.0, hidden=0, candidates_per_kind={})
    rng = np.random.default_rng(seed)
    count = max(1, round(len(edges) * fraction))
    hidden = [edges[i] for i in sorted(rng.choice(len(edges), size=count, replace=False))]
    train = G.copy()
    train.remove_edges_from(hidden)
    vectors = embed(train, seed=seed)
    by_kind = defaultdict(list)
    for node, data in G.nodes(data=True):
        if data.get("kind") == "feature" and node.startswith(PREDICTABLE):
            by_kind[node.split(":", 1)[0]].append(node)
    hits, reciprocal = 0, 0.0
    for s, f in hidden:
        candidates = [c for c in by_kind[f.split(":", 1)[0]] if c == f or not train.has_edge(s, c)]
        if s not in vectors:
            continue
        ranked = sorted(candidates, key=lambda c: (-_cos(vectors[s], vectors[c]) if c in vectors else 1.0, c))
        rank = ranked.index(f) + 1
        hits += rank <= 10
        reciprocal += 1 / rank
    return dict(hits_at_10=round(hits / len(hidden), 4), mrr=round(reciprocal / len(hidden), 4),
                hidden=len(hidden), edges=len(edges),
                candidates_per_kind={k: len(v) for k, v in sorted(by_kind.items())})


def _community_rows(comms, species):
    rows = []
    for index, comm in enumerate(comms):
        members = _members(comm, species)
        if not members:
            continue
        families = Counter(species[m]["family"] for m in members if species[m].get("family"))
        rows.append(dict(id=index, size=len(members),
                         species=[dict(taxon_id=m, zh=species[m]["zh"], sci=species[m]["sci"]) for m in members],
                         families=[dict(family=f, count=n) for f, n in families.most_common()],
                         top_features=over_represented(members, species)))
    return rows


LIMITATIONS = [
    "The projection only sees attributes present in the asserted graph; species without Wikipedia or forestry "
    "text have few trait edges, so they cluster mainly by district and month.",
    "District edges are weighted by log1p(tree count), so the Taipei inventory (individual trees) dominates "
    "New Taipei (road-segment groups) and campus records.",
    "Flowering months mix iNaturalist observation histograms and forestry phenology; both become the same month node.",
    "Louvain and node2vec are seeded (42) but results depend on the KG snapshot; small graph changes can move "
    "species between communities.",
    "Link prediction hides 10% of species-attribute edges once; with a few hundred species the metrics have "
    "high variance and are a sanity check, not a benchmark.",
]


def run(path=None, out=None) -> dict:
    g = load_graph(path)
    species = species_info(g)
    plain = project(g, include_taxonomy=False, info=species)
    with_tax = project(g, include_taxonomy=True, info=species)
    comms, comms_tax = communities(plain), communities(with_tax)
    fit(plain)
    similar = {tid: [dict(taxon_id=n, zh=species[n]["zh"], sci=species[n]["sci"], score=s)
                     for n, s in node2vec_similar(tid)] for tid in sorted(species)}
    groups = cross_family_groups(comms, species)
    for group in groups:
        group["species_labels"] = [dict(taxon_id=m, zh=species[m]["zh"], sci=species[m]["sci"])
                                   for m in group["species"]]
    result = dict(
        graph=dict(species=len(species), nodes=plain.number_of_nodes(), edges=plain.number_of_edges(),
                   feature_nodes=sum(1 for _, d in plain.nodes(data=True) if d["kind"] == "feature")),
        communities=_community_rows(comms, species),
        communities_with_taxonomy=_community_rows(comms_tax, species),
        family_purity=dict(without_taxonomy=family_purity(comms, species),
                           with_taxonomy=family_purity(comms_tax, species)),
        cross_family_groups=groups,
        similar=similar,
        link_prediction=link_prediction_eval(plain),
        insights=[],
        limitations=LIMITATIONS,
    )
    write_json(out or ARTIFACTS / "graphml.json", result)
    return result


if __name__ == "__main__":
    summary = run()
    print(json.dumps(dict(graph=summary["graph"], communities=len(summary["communities"]),
                          family_purity=summary["family_purity"],
                          cross_family_groups=len(summary["cross_family_groups"]),
                          link_prediction=summary["link_prediction"]), ensure_ascii=False))
