import json
from collections import Counter

from rdflib import Dataset, Graph, Literal
from rdflib.namespace import RDF

from treegraph.build import build, node, source
from treegraph.ontology import TG, ID


def test_build_outputs(tmp_path, raw):
    rows = [
        dict(taxon_id="t0104511", zh_label="太平洋麵包樹", accepted_name="Artocarpus altilis"),
        dict(taxon_id="t2", zh_label="茄冬", accepted_name="Bischofia javanica",
             flowering_months=[3], forestry={"growth_name": "喬木", "fruit_months": [4]},
             uses_zh=["木材"], genus="Bischofia", genus_zh="茄苳屬", family="Phyllanthaceae"),
        dict(taxon_id="t3", zh_label="大王椰子", accepted_name="Roystonea regia"),
    ]
    merges = [
        dict(source="campus", raw_name="麵包樹", taxon_id="t0104511", raw_sci="Artocarpus incisa",
             method="sci", note="not-accepted"),
        dict(source="taipei", raw_name="茄苳", taxon_id="t2"),
        dict(source="newtaipei", raw_name="茄苳", taxon_id="t2"),
        dict(source="campus", raw_name="大王椰子", taxon_id="t3", method="sci", note="accepted",
             raw_sci="Roystonea regia (H. B. et K.) Cook."),
    ]
    for name, data in [("species", rows), ("merges", merges)]:
        (tmp_path / f"{name}.json").write_text(json.dumps(data))
    stats = build(artifacts=tmp_path, raw=raw)
    g = Graph().parse(tmp_path / "kg.ttl")
    ds = Dataset()
    ds.parse(tmp_path / "kg.trig")
    inferred = ds.graph(TG.inferred)
    assert stats["triples"] == len(g) == len(ds.graph(TG.asserted))
    assert stats["street_trees"] > 0 and stats["unmapped_taipei_rows"] > 0
    assert stats["street_tree_groups"] == 1
    assert list(g.objects(None, TG.individualCount)) == [Literal(78)]
    tree = ID["tree/BT0614021098"]
    assert (tree, RDF.type, TG.StreetTree) in g
    assert not list(g.subjects(RDF.subject, tree))
    assert list(g.objects(tree, TG.source)) == [source("taipei")]
    assert float(g.value(tree, TG.dbhCm)) == 6
    assert float(g.value(tree, TG.heightM)) == 8.7
    assert float(g.value(tree, TG.twd97X)) == 302413.58
    assert float(g.value(tree, TG.twd97Y)) == 2777342.69
    assert len(list(g.subjects(RDF.type, TG.CampusTree))) == 2
    assert (node("species", "t3"), TG.occursIn, node("District", "臺北市", "大安區")) in inferred
    assert (node("species", "t2"), TG.hasUse, TG.Timber) in g
    for predicate, term, src in [(TG.floweringIn, TG.Month3, "inaturalist"), (TG.fruitingIn, TG.Month4, "forestry"),
                                 (TG.hasGrowthForm, TG.Tree, "forestry")]:
        assert (node("species", "t2"), predicate, term) in g
        assert any((a, TG.source, source(src)) in g and (a, RDF.predicate, predicate) in g
                   for a in g.subjects(RDF.object, term))
    report = json.loads((tmp_path / "reasoning.json").read_bytes())
    outdated = [i for i in report["issues"] if i["type"] == "OutdatedName"]
    assert len(outdated) == 1 and "Artocarpus incisa" in outdated[0]["detail"]
    assert any("太平洋麵包樹" in i["detail"] and "「麵包樹」" in i["detail"] for i in report["issues"])
    assert len(inferred) == stats["inferred_triples"]
    assert set(Counter(e["rule_id"] for e in report["examples"]).values()) == {3}
    assert report["shacl"]["conforms"]


def test_extraction_provenance(tmp_path, raw):
    from treegraph.build import build_graph
    fact = dict(predicate="hasLeafHabit", value="Evergreen", source_id="wiki", evidence="常綠喬木")
    objects = {"species": [dict(taxon_id="t1", zh_label="榕樹", accepted_name="Ficus microcarpa")],
               "merges": [], "extractions": {"results": {"t1": {"accepted": [fact], "rejected": []}}, "errors": {}}}
    for name, value in objects.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(value))
    g = build_graph(artifacts=tmp_path, raw=raw)
    claim, = g.subjects(RDF.predicate, TG.hasLeafHabit)
    assert (claim, RDF.object, TG.Evergreen) in g
    assert (claim, TG.assertedBy, source("llm:wiki")) in g
    assert (claim, RDF.value, Literal("常綠喬木", lang="zh-Hant")) in g
