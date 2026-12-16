from rdflib import Dataset, Literal
from rdflib.namespace import RDF, RDFS

from treegraph.ontology import TG, ID
from treegraph.reason import materialize


def test_materialize_chain_conflict_and_shapes():
    ds = Dataset()
    g = ds.graph(TG.asserted)
    for triple in [(ID.ficus, RDF.type, TG.Species), (ID.ficus, TG.parentTaxon, ID.genus),
                   (ID.genus, TG.parentTaxon, ID.family), (ID.tree, RDF.type, TG.StreetTree),
                   (ID.tree, TG.ofSpecies, ID.ficus), (ID.tree, TG.locatedIn, ID.road),
                   (ID.road, TG.partOf, ID.daan), (ID.ntust, TG.partOf, ID.daan),
                   (ID.daan, TG.partOf, ID.taipei), (ID.ficus, RDFS.label, Literal("榕樹", lang="zh-Hant"))]:
        g.add(triple)
    for value, src in [(TG.Native, ID.a), (TG.Cultivated, ID.b)]:
        g.add((ID.ficus, TG.hasOriginStatus, value))
        for p,o in [(RDF.subject, ID.ficus), (RDF.predicate, TG.hasOriginStatus),
                    (RDF.object, value), (TG.source, src)]:
            g.add((src + "-claim", p, o))
    report = materialize(g, dataset=ds)
    inferred = ds.graph(TG.inferred)
    for triple in [(ID.ficus, TG.parentTaxon, ID.family), (ID.ntust, TG.partOf, ID.taipei),
                   (ID.ficus, TG.occursIn, ID.daan), (ID.ficus, TG.occursIn, ID.taipei),
                   (ID.road, TG.hasIndividual, ID.tree)]:
        assert triple in inferred and triple not in g
    assert [i["type"] for i in report["issues"]] == ["SourceConflict"]
    assert report["shacl"]["violation_count"] == 1


def test_cardinality_limit_and_endemic_inference():
    ds = Dataset()
    g = ds.graph(TG.asserted)
    for i in range(22):
        g.add((ID[f"tree/{i}"], RDF.type, TG.StreetTree))
    g.add((ID.endemic, RDF.type, TG.Species))
    g.add((ID.endemic, TG.scientificName, Literal("Test species")))
    g.add((ID.endemic, TG.hasOriginStatus, TG.Endemic))
    report = materialize(g, dataset=ds)
    assert report["shacl"]["violation_count"] == 22
    assert len(report["shacl"]["violations"]) == 20
    assert (ID.endemic, TG.hasOriginStatus, TG.Native) in ds.graph(TG.inferred)
    assert any(e["rule_id"] == "EndemicIsNative" and e["kind"] == "observed" for e in report["examples"])
