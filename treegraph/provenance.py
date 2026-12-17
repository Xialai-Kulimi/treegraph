"""Resolve projected SPARQL cells against asserted claims and inventory records."""
import re
from collections import defaultdict
from functools import lru_cache

import pyoxigraph as ox
from rdflib.namespace import OWL, RDF, RDFS, SKOS

from . import oxstore
from .ontology import TG


def _source(term):
    return term.value.rsplit("/", 1)[-1]


@lru_cache(maxsize=2)
def _index(store):
    # The graph names distinguish asserted from inferred, not individual datasets.
    def select(body):
        return store.query(body, prefixes={"tg": str(TG), "rdf": str(RDF), "rdfs": str(RDFS), "skos": str(SKOS)})

    claims = defaultdict(lambda: defaultdict(set))
    labels = defaultdict(set)
    aliases = {}
    for s, p, o, src in select("""
        SELECT ?s ?p ?o ?src WHERE { GRAPH tg:asserted {
          ?a rdf:subject ?s ; rdf:predicate ?p ; rdf:object ?o ; tg:source ?src .
        }}"""):
        claims[s.value][p.value, o.value].add(_source(src))
        if p.value == str(OWL.sameAs):
            aliases[o.value] = s.value

    for s, label in select("""
        SELECT ?s ?label WHERE { GRAPH tg:asserted {
          ?s (rdfs:label|skos:altLabel) ?label .
        }}"""):
        labels[s.value].add(label.value)

    # Q2 and Q3 project a district label or BIND a campus alias. Follow the
    # actual tree -> road/zone -> district/campus join, never all species sources.
    native_sources = defaultdict(set)
    places = defaultdict(lambda: defaultdict(set))
    for sp, place, src in select("""
        SELECT DISTINCT ?sp ?place ?src WHERE { GRAPH tg:asserted {
          ?tree tg:ofSpecies ?sp ; tg:source ?src ; tg:locatedIn/tg:partOf ?place .
        }}"""):
        name = _source(src)
        for value in labels[place.value] | {place.value}:
            places[sp.value][value].add(name)
            places[place.value][value].add(name)
        native_sources[place.value].update(claims.get(sp.value, {}).get((str(TG.hasOriginStatus), str(TG.Native)), ()))
    return claims, labels, aliases, places, native_sources


def _record_sources(store, iri):
    if not iri.startswith(("https:", "http:")):
        return set()
    try:
        subject = ox.NamedNode(iri)
    except ValueError:
        return set()
    return {_source(q.object) for q in store.quads_for_pattern(
        subject, ox.NamedNode(str(TG.source)), None, ox.NamedNode(str(TG.asserted)))}


def enrich(graph, triples, path, query=""):
    """Return copies in citation order. Cached paths retain IRIs even when answers use labels."""
    def projected(t):
        return t.get("source") == "sparql" or t.get("via") == "sparql"

    if not any(map(projected, triples)):
        return triples
    store = oxstore.store_for(graph) if graph is not None else None
    if store is not None:
        claims, labels, aliases, places, native_sources = _index(store)
    query = query or ""
    months = {str(TG[m]) for m in re.findall(r"(?:tg:|#)(Month\d+)\b", query)} if "floweringIn" in query else set()

    def resolve(i):
        if store is None or i >= len(path) or len(path[i]) != 3:
            return set()
        head, column, value = path[i]
        head = aliases.get(head, head)
        sources = set(places.get(head, {}).get(value, ()))
        if "COUNT(" in query.upper() and "tg:locatedIn" in query and column in ("speciesCount", "trees"):
            sources.update(places.get(head, {}).get(head, ()))
            if "tg:hasOriginStatus tg:Native" in query:
                sources.update(native_sources.get(head, ()))
        for (pred, obj), ids in claims.get(head, {}).items():
            if obj == value or value in labels.get(obj, ()):
                sources.update(ids)
            elif pred == value and i + 1 < len(path) and path[i + 1][0] == path[i][0] and path[i + 1][2] == obj:
                sources.update(ids)
            elif pred == str(TG.parentTaxon) and column == "familyName":
                for (relation, ancestor), parents in claims.get(obj, {}).items():
                    if relation == pred and value in labels.get(ancestor, ()):
                        sources.update(parents)
        # Add the matching flowering evidence only to known species/location
        # projections, never use a query filter as proof of an unrelated value.
        if sources and column in ("name", "where", "districtName"):
            for month in months:
                sources.update(claims.get(head, {}).get((str(TG.floweringIn), month), ()))
        if sources:
            return sources
        if not head.startswith(("http:", "https:")):
            # Single-column queries have a synthetic row number for the head.
            return _record_sources(store, value)
        # Non-reified inventory attributes and inferred links.
        try:
            subject = ox.NamedNode(head)
        except ValueError:  # A literal head that resembles an IRI.
            return set()
        for quad in store.quads_for_pattern(subject, None, None, None):
            if quad.object.value != value and value not in labels.get(quad.object.value, ()):
                continue
            if quad.graph_name == ox.NamedNode(str(TG.inferred)):
                sources.add("inferred")
            elif quad.predicate == ox.NamedNode(str(TG.depictedIn)):
                sources.update(_record_sources(store, quad.object.value))
            else:
                sources.update(_record_sources(store, head))
        return sources or _record_sources(store, value)

    result = []
    for i, t in enumerate(triples):
        if projected(t):
            ids = resolve(i)
            t = dict(t, source=", ".join(sorted(ids)) or "query result", via="sparql")
            if "inferred" in t:
                t["inferred"] = ids == {"inferred"}
        result.append(t)
    return result
