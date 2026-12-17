import time
from pathlib import Path

import pytest

from treegraph import graphrag, linking
from tests.fixtures.kg_fixture import make_kg


@pytest.fixture(scope="module")
def kg(tmp_path_factory):
    directory = tmp_path_factory.mktemp("kg")
    make_kg(directory, Path(__file__).parent / "fixtures" / "raw")
    ds = linking.load_kg(directory / "kg.trig")
    linking.use_kg(ds)
    yield ds
    linking.use_kg(None)


def _iris(entities):
    return {e["iri"].rsplit("/", 1)[-1] for e in entities}


def test_link_variants(kg):
    assert "t0032733" in _iris(linking.link_entities("台灣欒樹什麼時候開花？"))
    genus = linking.link_entities("Koelreuteria 有哪些種？")
    assert [e["type"] for e in genus] == ["Genus"] and genus[0]["matched_text"] == "Koelreuteria"
    assert [e["type"] for e in linking.link_entities("koelreuteria elegans?")] == ["Genus"]
    sci = linking.link_entities("Pterocarpus indicus Willd. 是原生種嗎？")
    assert sci[0]["iri"].endswith("t0020002") and sci[0]["matched_text"] == "Pterocarpus indicus"
    assert "t0020002" in _iris(linking.link_entities("印度紫檀的舊學名 Pterocarpus indica"))
    district = linking.link_entities("大安區有哪些樹？")
    assert district[0]["type"] == "District" and district[0]["label"] == "大安區"
    # longest match first: 臺灣欒樹 wins over the country 臺灣
    assert [e["type"] for e in linking.link_entities("臺灣欒樹")] == ["InfraspecificTaxon"]


def test_link_hybrid_with_author():
    from rdflib import Graph, Literal
    from rdflib.namespace import RDF, RDFS
    from treegraph.ontology import ID, TG
    g = Graph()
    sp = ID["species/t1"]
    g.add((sp, RDF.type, TG.Species))
    g.add((sp, TG.scientificName, Literal("Bauhinia × blakeana")))
    g.add((sp, RDFS.label, Literal("艷紫荊", lang="zh-Hant")))
    index = linking.build_index(g)
    for question in ["Bauhinia x blakeana Dunn 開什麼顏色的花", "bauhinia ᵡ blakeana", "艷紫荊在哪裡"]:
        assert [e["iri"] for e in linking.link_entities(question, index=index)] == [str(sp)], question


def test_no_entity(kg, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("LLM must not be called without a linked entity")
    monkeypatch.setattr("treegraph.llm.chat", fail)
    result = graphrag.graphrag_answer("Where can I eat durian?")
    assert result["status"] == "no_entity" and result["entities"] == [] and result["triples"] == []
    assert set(result) == {"answer", "entities", "sparql", "path", "triples", "status"}


def test_fallback_expansion_when_sparql_fails(kg, monkeypatch):
    replies = iter(["```sparql\nTHIS IS NOT SPARQL\n```", "榕樹屬於桑科 [t1]。"])
    monkeypatch.setattr("treegraph.llm.chat", lambda messages, **kw: next(replies))
    result = graphrag.graphrag_answer("榕樹在哪裡？")
    assert result["status"] == "ok" and result["sparql"] is None
    assert result["path"] and len(result["triples"]) <= graphrag.MAX_TRIPLES
    sources = {t["source"] for t in result["triples"]}
    assert "inferred" in sources and "asserted" in sources
    assert any(t["p"] == "tg:occursIn" and t["o"] == "士林區" for t in result["triples"])
    assert any(t["p"] == "tg:treeCount" and t["o"] == "4" for t in result["triples"])
    assert not any("tree/" in p[0] or "tree/" in p[2] for p in result["path"])


def test_mutating_and_slow_queries_rejected(kg):
    assert graphrag.run_sparql("DELETE WHERE { ?s ?p ?o }", graph=kg)["status"] == "error"
    assert graphrag.run_sparql("CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", graph=kg)["status"] == "error"
    ok = graphrag.run_sparql("SELECT ?s WHERE { ?s a tg:StreetTree }", graph=kg, limit=3)
    assert ok["status"] == "ok" and len(ok["rows"]) == 3

    def slow_query(*args, **kwargs):
        time.sleep(1)
        return [], []
    import pytest
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(graphrag.oxstore, "query", slow_query)
        slow = graphrag.run_sparql("SELECT * WHERE { ?a ?b ?c }", graph=kg, timeout=0.1)
    assert slow["status"] == "error" and "timeout" in slow["error"]


def test_answer_cites_triples(kg, monkeypatch):
    calls = []
    sparql = ("SELECT ?district (COUNT(?tree) AS ?trees) WHERE { ?tree a tg:StreetTree ; tg:ofSpecies "
              "<https://treegraph.kulimi.tw/id/species/t0046305> ; tg:locatedIn ?road . ?road tg:partOf ?district . "
              "?district a tg:District } GROUP BY ?district")

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return f"```sparql\n{sparql}\n```" if len(calls) == 1 else "士林區有 4 棵榕樹 [t1]。"
    monkeypatch.setattr("treegraph.llm.chat", fake_chat)
    result = graphrag.graphrag_answer("榕樹在各區有幾棵？")
    assert result["status"] == "ok" and result["sparql"] == sparql
    assert result["triples"] == [dict(s="士林區", p="trees", o="4", source="taipei", via="sparql")]
    assert "[t1]" in result["answer"] and "[t1] 士林區 | trees | 4" in calls[1][-1]["content"]
    assert "via sparql" in calls[1][-1]["content"]
    prompt = calls[0][-1]["content"]
    assert "PREFIX tg:" in prompt and "tg:parentTaxon+" in prompt and "t0046305" in prompt


def test_live_and_cached_claim_provenance(kg):
    from treegraph import provenance
    from treegraph.build import node
    from treegraph.ontology import TG

    row = dict(species=node("species", "t0046305"), month=TG.Month4, unknown=TG.Month12)
    triples, path = graphrag._rows_to_triples(kg, dict(vars=list(row), rows=[row]))
    assert triples[0]["source"] == "forestry, inaturalist"
    assert triples[1]["source"] == "query result"
    cached = [dict(s=t["s"], p=t["p"], o=t["o"], source="sparql") for t in triples]
    assert provenance.enrich(kg, cached, path) == triples
    assert cached[0]["source"] == "sparql"

    trees = graphrag.run_sparql("SELECT ?tree WHERE { ?tree a tg:StreetTree } LIMIT 1", graph=kg)
    assert graphrag._rows_to_triples(kg, trees)[0][0]["source"] == "taipei"
