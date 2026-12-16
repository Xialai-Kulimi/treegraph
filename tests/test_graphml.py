from rdflib import Graph, Literal
from rdflib.namespace import RDF, RDFS

from treegraph import graphml
from treegraph.ontology import ID, TG

GROUPS = {
    # warm group: red, March–April flowering, ornamental; spread across three families
    "warm": (["Fa", "Fa", "Fb", "Fb", "Fc", "Fc"], TG.Red, [TG.Month3, TG.Month4], TG.Ornamental),
    # cool group: white, autumn flowering, timber; two families
    "cool": (["Fd", "Fd", "Fd", "Fe", "Fe", "Fe"], TG.White, [TG.Month9, TG.Month10], TG.Timber),
}


def fixture_graph():
    g = Graph()
    for label, use in [("Ornamental", TG.Ornamental), ("Timber", TG.Timber)]:
        g.add((use, RDFS.label, Literal(label, lang="en")))
    for name, (families, color, months, use) in GROUPS.items():
        for i, family in enumerate(families):
            sp, genus, fam = ID[f"species/{name}{i}"], ID[f"genus/G{family}{i}"], ID[f"family/{family}"]
            g.add((sp, RDF.type, TG.Species))
            g.add((sp, TG.scientificName, Literal(f"{name.title()} sp{i}")))
            g.add((sp, RDFS.label, Literal(f"{name}{i}", lang="zh-Hant")))
            g.add((sp, TG.parentTaxon, genus))
            g.add((genus, RDF.type, TG.Genus))
            g.add((genus, TG.scientificName, Literal(f"G{family}{i}")))
            g.add((genus, TG.parentTaxon, fam))
            g.add((fam, RDF.type, TG.Family))
            g.add((fam, TG.scientificName, Literal(family)))
            g.add((sp, TG.hasFlowerColor, color))
            g.add((sp, TG.hasUse, use))
            g.add((sp, TG.hasOriginStatus, TG.Native))
            for month in months:
                g.add((sp, TG.floweringIn, month))
    return g


def test_projection_excludes_taxonomy():
    g = fixture_graph()
    plain = graphml.project(g, include_taxonomy=False)
    taxed = graphml.project(g, include_taxonomy=True)
    assert "warm0" in plain and "trait:Red" in plain and "month:3" in plain and "use:Ornamental" in plain
    assert not any(n.startswith(("genus:", "family:")) for n in plain)
    assert "family:Fa" in taxed and taxed.has_edge("warm0", "family:Fa")


def test_louvain_deterministic():
    G = graphml.project(fixture_graph(), include_taxonomy=False)
    assert graphml.communities(G) == graphml.communities(G)


def test_cross_family_detects():
    g = fixture_graph()
    info = graphml.species_info(g)
    comms = graphml.communities(graphml.project(g, include_taxonomy=False, info=info))
    groups = graphml.cross_family_groups(comms, info)
    assert len(groups) == 1
    group = groups[0]
    assert set(group["families"]) == {"Fa", "Fb", "Fc"}
    assert set(group["species"]) == {f"warm{i}" for i in range(6)}
    assert "trait:Red" in group["shared_features"] and "month:3" in group["shared_features"]
    with_tax = graphml.communities(graphml.project(g, include_taxonomy=True, info=info))
    assert 0 < graphml.family_purity(comms, info) <= 1
    assert 0 < graphml.family_purity(with_tax, info) <= 1


def test_link_prediction_metrics_in_range():
    G = graphml.project(fixture_graph(), include_taxonomy=False)
    result = graphml.link_prediction_eval(G)
    assert result["hidden"] >= 1
    assert 0 <= result["hits_at_10"] <= 1 and 0 < result["mrr"] <= 1
    graphml.fit(G)
    similar = graphml.node2vec_similar("warm0", k=3)
    assert len(similar) == 3 and all(-1 <= s <= 1 for _, s in similar)


def test_run_on_built_kg(tmp_path, raw):
    from tests.fixtures.kg_fixture import make_kg
    make_kg(tmp_path, raw)
    out = graphml.run(tmp_path / "kg.ttl", tmp_path / "graphml.json")
    assert out["graph"]["species"] == 6 and out["limitations"]
    assert all(x["text_zh"] and x["text"] for x in out["insights"])
    assert set(out["similar"]) == {"t0046305", "t0032733", "t0010373", "t0020001", "t0020002", "t0020003"}
    assert set(out["family_purity"]) == {"without_taxonomy", "with_taxonomy"}
    assert (tmp_path / "graphml.json").exists()
