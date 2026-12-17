"""Fast SPARQL: the same dataset loaded into Oxigraph.

RDFLib evaluates joins and aggregates in Python and could not finish an aggregate over the ~0.9M-triple
KG in 10 minutes; Oxigraph loads kg.trig in ~2 s and answers it in ~1.5 s. RDFLib still parses and
validates queries and remains the in-memory graph for labels and neighbourhood expansion; only query
evaluation runs here. Results come back as RDFLib terms so callers don't change.
"""
import threading
from pathlib import Path

import pyoxigraph as ox
from rdflib import BNode, Literal, URIRef

_LOCK = threading.Lock()
_STORES: dict[object, tuple[object, ox.Store]] = {}


def store_for(graph) -> ox.Store:
    """Share the file snapshot with cached answers while RDFLib is still loading."""
    path = graph if isinstance(graph, Path) else getattr(graph, "_tg_path", None)
    key = (Path(path), Path(path).stat().st_mtime_ns) if path else id(graph)
    with _LOCK:
        hit = _STORES.get(key)
        if hit:
            return hit[1]
        store = ox.Store()
        if path:
            store.bulk_load(path=str(path), format=ox.RdfFormat.TRIG)
        else:
            data = graph.serialize(format="nquads", encoding="utf-8")
            store.bulk_load(data, format=ox.RdfFormat.N_QUADS)
        _STORES[key] = (path or graph, store)
        return store


def to_rdflib(term):
    if term is None:
        return None
    if isinstance(term, ox.NamedNode):
        return URIRef(term.value)
    if isinstance(term, ox.BlankNode):
        return BNode(term.value)
    if term.language:
        return Literal(term.value, lang=term.language)
    return Literal(term.value, datatype=URIRef(term.datatype.value))


def query(graph, sparql: str, prefixes: str = "", limit: int | None = None):
    """Run SELECT/ASK. Returns ``(vars, rows)``; ASK gives ``(["ask"], [{"ask": Literal(bool)}])``."""
    result = store_for(graph).query(prefixes + "\n" + sparql, use_default_graph_as_union=True)
    if isinstance(result, ox.QueryBoolean):
        return ["ask"], [{"ask": Literal(bool(result))}]
    names = [v.value for v in result.variables]
    rows = []
    for solution in result:
        rows.append({n: to_rdflib(solution[n]) for n in names})
        if limit is not None and len(rows) >= limit:
            break
    return names, rows
