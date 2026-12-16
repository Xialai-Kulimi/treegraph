import csv
import json
import shutil
import threading
import time
from pathlib import Path
from urllib.parse import quote
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from treegraph import compare, linking, llm
from treegraph.ontology import ontology_summary, TG
from treegraph.eda import eda_stats
from treegraph.build import node
from tests.fixtures.kg_fixture import MERGES, SPECIES

RAW = Path(__file__).parent / "fixtures" / "raw"
CULTIVAR = dict(taxon_id="cv:墨染櫻", zh_label="墨染櫻", accepted_name="Prunus lannesiana 'Shin-sumizome'",
                cultivar_of="t0010373", rank="Cultivar", sources=["campus"])
PRESET = dict(
    id=2, kind="multi-hop", question_en=compare.QUESTIONS[1]["question_en"],
    question_zh=compare.QUESTIONS[1]["question_zh"], gold="none",
    rag=dict(answer="cached rag answer [c1]", chunks=[dict(id="c1", text="榕樹", score=0.9, source="wiki")],
             correct=False),
    graphrag=dict(answer="cached graphrag answer [t1]", entities=[], sparql=None, path=[],
                  triples=[dict(s="榕樹", p="tg:parentTaxon", o="桑科", source="asserted", inferred=False)], status="ok",
                  correct=True),
    faithfulness=dict(rag=0.5, graphrag=1.0), winner=None, reason=None, ontology_role=None)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    from treegraph.build import build
    directory = tmp_path_factory.mktemp("artifacts")
    breadfruit = dict(taxon_id="t0104511", zh_label="太平洋麵包樹", alt_labels=["麵包樹"],
                     accepted_name="Artocarpus altilis", genus="Artocarpus", family="Moraceae",
                     alien_type="cultured", synonyms=["Artocarpus incisa"])
    breadfruit_zh = dict(taxon_id="t0040269", zh_label="麵包樹", accepted_name="Artocarpus treculianus")
    bread_merges = [dict(raw_name="麵包樹", source="taipei", taxon_id="t0040269", method="zh"),
                   dict(raw_name="麵包樹", source="campus", taxon_id="t0104511", method="sci",
                        raw_sci="Artocarpus incisa", note="not-accepted")]
    (directory / "species.json").write_text(json.dumps([*SPECIES, CULTIVAR, breadfruit, breadfruit_zh]))
    (directory / "merges.json").write_text(json.dumps([*MERGES, *bread_merges]))
    (directory / "ontology.json").write_text(json.dumps(ontology_summary()))
    raw = directory / "raw"
    shutil.copytree(RAW, raw)
    with (raw / "private/campus_plants_site.csv").open("a", newline="") as stream:
        csv.writer(stream).writerow(["校門", "麵包樹", "", "Artocarpus incisa", "", "", "", "校門", "", ""])
    with patch("treegraph.build.ARTIFACTS", directory):
        build(artifacts=directory, raw=raw)
    (directory / "eda.json").write_text(json.dumps(dict(eda_stats(raw), coverage={})))
    tree = node("campus-tree", "t0020001", "大門口兩側")
    with (directory / "kg.trig").open("a") as stream:
        stream.write(f"{TG.asserted.n3()} {{ {tree.n3()} {TG.depictedIn.n3()} {node('scene', 'S01').n3()} . }}")
    (directory / "comparison.json").write_text(json.dumps(
        dict(questions=[PRESET], summary=compare.summarize([PRESET])), ensure_ascii=False))
    (directory / "graphml.json").write_text(json.dumps(dict(
        communities=[dict(id=0, size=2, species=[dict(taxon_id="t0046305"), dict(taxon_id="t0010373")])],
        similar={"t0046305": [dict(taxon_id="t0010373", zh="茄苳", sci="Bischofia javanica", score=0.8)]}),
        ensure_ascii=False))
    (directory / "extractions.json").write_text(json.dumps(dict(results={"t0010373": dict(
        taxon_id="t0010373",
        accepted=[dict(predicate="floweringIn", value=4, source_id="wiki", evidence="四月開花"),
                  dict(predicate="hasLeafType", value="Compound", source_id="wiki", evidence="三出複葉")],
        rejected=[dict(fact=dict(predicate="hasFlowerColor", value="Teal", source_id="wiki", evidence="x"),
                       reason="value not in vocabulary")])}, errors={}), ensure_ascii=False))
    return directory


@pytest.fixture(scope="module")
def server(built, tmp_path_factory):
    logs = tmp_path_factory.mktemp("logs")
    app = create_app(built, raw=built / "raw", logs=logs, web_dist=built / "no-web", warm_rag=False)
    with TestClient(app) as client:
        srv = app.state.server
        assert srv.kg.wait_ready(60), srv.kg.error
        yield client, srv
    linking.use_kg(None)


def test_sparql_rejects_update(server):
    client, _ = server
    for query in ["INSERT DATA { <urn:a> <urn:b> <urn:c> }", "DELETE WHERE { ?s ?p ?o }",
                  "CONSTRUCT { ?s ?p ?o } WHERE { ?s ?p ?o }", "SELECT ?s WHERE {"]:
        response = client.post("/api/sparql", json={"query": query})
        assert response.status_code == 400, query
        assert response.json()["detail"]


def test_sparql_row_limit(server):
    client, _ = server
    body = client.post("/api/sparql", json={"query": "SELECT ?s ?p ?o WHERE { ?s ?p ?o }"}).json()
    assert body["vars"] == ["s", "p", "o"] and len(body["rows"]) == 500 and body["truncated"] is True
    assert all(isinstance(v, str) for v in body["rows"][0].values()) and body["elapsed_ms"] >= 0
    ask = client.post("/api/sparql", json={"query": "ASK { ?s a tg:StreetTree }"}).json()
    assert ask["rows"] == [{"ask": True}] and ask["truncated"] is False


def test_sparql_timeout(server):
    client, srv = server
    srv.sparql_timeout = 0.001
    try:
        response = client.post("/api/sparql", json={
            "query": "SELECT (COUNT(*) AS ?n) WHERE { ?a ?b ?c . ?d ?e ?f . ?g ?h ?i }"})
    finally:
        srv.sparql_timeout = 5.0
    assert response.status_code == 408


def test_ask_preset_falls_back_to_cache(server, monkeypatch):
    client, srv = server

    def slow(*args, **kwargs):
        time.sleep(1.5)
        return "too late"
    monkeypatch.setattr("treegraph.llm.chat", slow)
    monkeypatch.setattr("treegraph.rag.rag_answer", slow)
    monkeypatch.setattr(srv, "ask_timeout", 0.3)
    started = time.monotonic()
    graph = client.post("/api/ask", json={"question": PRESET["question_zh"], "mode": "graphrag"}).json()
    plain = client.post("/api/ask", json={"question": "", "mode": "rag", "preset_id": 2}).json()
    assert time.monotonic() - started < 1.4
    assert graph["cached"] is True and graph["status"] == "ok" and graph["answer"].startswith("cached graphrag")
    assert graph["triples"] and set(graph) >= {"entities", "sparql", "path", "triples"}
    assert plain["cached"] is True and plain["chunks"][0]["source"] == "wiki"
    # English preset text is detected too
    english = client.post("/api/ask", json={"question": PRESET["question_en"], "mode": "rag"}).json()
    assert english["cached"] is True


def test_ask_free_question_model_down(server, monkeypatch):
    client, srv = server

    def down(*args, **kwargs):
        raise llm.LLMUnavailable("HTTP 524")
    monkeypatch.setattr("treegraph.llm.chat", down)
    monkeypatch.setattr("treegraph.rag.rag_answer", down)
    for mode in ("graphrag", "rag"):
        body = client.post("/api/ask", json={"question": "榕樹種在哪些區？", "mode": mode}).json()
        assert body == {"status": "model_unavailable", "cached": False}
    lines = (srv.logs / "ask.jsonl").read_text().splitlines()
    assert json.loads(lines[-1])["status"] == "model_unavailable"


def test_ask_live_graphrag_and_no_entity(server, monkeypatch):
    client, _ = server
    replies = iter(["```sparql\nNOT SPARQL\n```", "榕樹分布在士林區 [t1]。"])
    monkeypatch.setattr("treegraph.llm.chat", lambda *a, **k: next(replies))
    body = client.post("/api/ask", json={"question": "榕樹種在哪些區？", "mode": "graphrag"}).json()
    assert body["status"] == "ok" and body["cached"] is False and body["triples"] and body["entities"]
    none = client.post("/api/ask", json={"question": "Where can I eat durian?", "mode": "graphrag"}).json()
    assert none["status"] == "no_entity" and none["cached"] is False
    assert client.post("/api/ask", json={"question": "x", "mode": "sql"}).status_code == 400


def test_species_unknown_404(server):
    client, _ = server
    response = client.get("/api/species/t9999999")
    assert response.status_code == 404 and response.json() == {"detail": "unknown species"}
    assert client.get("/api/extractions", params={"taxon_id": "t9999999"}).status_code == 404


def test_species_page_payload_has_neighbors(server):
    client, _ = server
    body = client.get("/api/species/t0046305").json()
    assert set(body) == {"species", "extractions", "traits", "flowering", "fruiting", "districts", "campus",
                         "issues", "similar", "community", "graph"}
    assert body["species"]["zh_label"] == "榕樹"
    assert {"city": "臺北市", "district": "士林區", "count": 4} in body["districts"]
    assert body["flowering"] == {"inaturalist": [4, 5], "forestry": [3, 4], "llm": []}
    assert body["similar"] == [{"taxon_id": "t0010373", "zh_label": "茄苳", "score": 0.8}]
    assert body["community"] == {"id": 0, "size": 2}
    nodes = {n["data"]["id"]: n["data"] for n in body["graph"]["nodes"]}
    types = {d["type"] for d in nodes.values()}
    assert {"Species", "Genus", "District", "Month", "OriginStatus"} <= types, types
    assert not any("/tree/" in i or "/group/" in i for i in nodes)
    edges = [e["data"] for e in body["graph"]["edges"]]
    assert all(e["source"] in nodes and e["target"] in nodes for e in edges)
    assert any(e["inferred"] for e in edges) and any(e["label"] == "4 street trees" for e in edges)
    assert any(t["predicate"] == "hasOriginStatus" and t["source"] == "taicol" for t in body["traits"])


def test_species_extractions_and_cultivar(server):
    client, _ = server
    body = client.get("/api/species/t0010373").json()
    assert body["flowering"]["llm"] == [4]
    assert body["extractions"]["accepted"][1]["value_label"] not in ("", "Compound")
    assert body["extractions"]["rejected"][0]["reason"] == "value not in vocabulary"
    cultivar = client.get("/api/species/" + quote("cv:墨染櫻", safe=""))
    assert cultivar.status_code == 200, cultivar.text
    edges = [e["data"] for e in cultivar.json()["graph"]["edges"]]
    assert any(e["label"] == "cultivarOf" for e in edges)
    listing = client.get("/api/extractions").json()["species"]
    assert listing == [{"taxon_id": "t0010373", "zh_label": "茄苳", "accepted": 2, "rejected": 1}]
    detail = client.get("/api/extractions", params={"taxon_id": "t0046305"}).json()
    assert detail["sources"][0]["source_id"] == "wiki" and detail["accepted"] == []


def test_species_list_and_search(server):
    client, _ = server
    rows = {r["taxon_id"]: r for r in client.get("/api/species").json()["species"]}
    assert rows["t0046305"]["taipei_count"] == 4 and rows["t0020001"]["campus"] is True
    assert rows["t0046305"]["campus"] is False
    results = client.get("/api/search", params={"q": "台灣欒樹"}).json()["results"]
    assert results[0]["taxon_id"] == "t0032733" and results[0]["match"] == "臺灣欒樹"
    assert client.get("/api/search", params={"q": "ficus"}).json()["results"][0]["taxon_id"] == "t0046305"
    assert client.get("/api/search", params={"q": "榕"}).json()["results"][0]["match"] == "榕樹"
    assert client.get("/api/search", params={"q": ""}).json() == {"results": []}


def test_graph_endpoint(server):
    client, _ = server
    body = client.get("/api/graph", params={"center": "t0046305", "depth": 2}).json()
    nodes = {n["data"]["id"] for n in body["nodes"]}
    assert 1 < len(nodes) <= 300
    assert all(e["data"]["source"] in nodes and e["data"]["target"] in nodes for e in body["edges"])
    district = next(n["data"]["id"] for n in body["nodes"] if n["data"]["type"] == "District")
    around = client.get("/api/graph", params={"center": district}).json()
    assert any(n["data"]["type"] == "Species" for n in around["nodes"])
    overview = client.get("/api/graph").json()
    assert overview["nodes"] and any(n["data"]["type"] == "Family" for n in overview["nodes"])
    assert client.get("/api/graph", params={"center": "t0000000"}).status_code == 404


def test_artifact_endpoints(server):
    client, srv = server
    stats = client.get("/api/stats").json()
    assert stats["kg"]["triples"] > 0
    c = stats["contributions"]
    assert c["species"] == 9 and c["questions"] == 1 and c["graphrag_correct"] == 1 and c["rag_correct"] == 0
    assert c["classes"] > 0 and c["sources"] > 0 and c["communities"] == 1
    sources = client.get("/api/sources").json()
    assert sources["abbreviations"] and "taipei" in sources["samples"]
    merges = client.get("/api/merges").json()
    assert set(merges) == {"merges", "unresolved", "featured"}
    assert client.get("/api/presets").json()["presets"][0]["id"] == 2
    assert client.get("/api/comparison").json()["questions"][0]["id"] == 2
    assert client.get("/api/reasoning").json()["shacl"]["conforms"] in (True, False)
    assert isinstance(client.get("/api/issues").json()["issues"], list)
    assert client.get("/api/ontology").json()["classes"]
    ttl = client.get("/api/ontology.ttl")
    assert ttl.status_code == 200 and ttl.headers["content-type"].startswith("text/turtle")
    assert client.get("/api/nope").status_code == 404 and client.get("/api/nope").json() == {"detail": "Not Found"}
    assert client.get("/api/health").json()["kg"] == "ready"


def test_missing_artifacts_and_loading(tmp_path):
    gate = threading.Event()

    def blocked(path):
        gate.wait(10)
        raise RuntimeError("never ready")
    (tmp_path / "kg.trig").write_text("")
    web = tmp_path / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<title>Taiwan Tree Graph</title>")
    (web / "assets" / "app.js").write_text("console.log(1)")
    app = create_app(tmp_path, raw=tmp_path, logs=tmp_path / "logs", web_dist=web, warm_rag=False,
                     kg_loader=blocked)
    try:
        with TestClient(app) as client:
            for path in ["/api/graphml", "/api/comparison", "/api/reasoning", "/api/eda", "/api/merges",
                         "/api/stats", "/api/sources", "/api/presets", "/api/issues", "/api/extractions"]:
                assert client.get(path).status_code == 200, path
            assert client.get("/api/comparison").json()["summary"]["rag_correct"] is None
            assert len(client.get("/api/presets").json()["presets"]) == 5
            for path in ["/api/species", "/api/graph"]:
                response = client.get(path)
                assert response.status_code == 503 and response.json() == {"detail": "graph loading"}
            assert client.post("/api/sparql", json={"query": "ASK {}"}).status_code == 503
            # no cached answer exists yet, so a preset graphrag question also reports loading
            assert client.post("/api/ask", json={"preset_id": 1, "mode": "graphrag"}).status_code == 503
            assert "Taiwan Tree Graph" in client.get("/species/t0046305").text
            assert client.get("/assets/app.js").text == "console.log(1)"
            assert client.get("/api/unknown").status_code == 404
    finally:
        gate.set()


def test_compare_run_offline(built, monkeypatch, tmp_path):
    ds = linking.load_kg(built / "kg.trig")
    monkeypatch.setattr("treegraph.rag.rag_answer", lambda q, **kw: dict(
        answer="士林區最多。榕樹是桑科。", chunks=[dict(id="c1", text="臺北市士林區有榕樹 4 株行道樹", score=0.9)]))

    def fake_chat(messages, **kwargs):
        text = messages[-1]["content"]
        if "supported" in text:
            return json.dumps({"supported": [True, False]})
        if "標準答案" in text:
            return json.dumps({"correct": True, "why": "same"})
        if "Linked entities" in text:
            return "```sparql\nNOT SPARQL\n```"
        return "榕樹在士林區 [t1]。"
    monkeypatch.setattr("treegraph.llm.chat", fake_chat)
    out = tmp_path / "comparison.json"
    out.write_text(json.dumps(dict(questions=[dict(id=1, winner="GraphRAG", reason="r", ontology_role="o")])))
    try:
        result = compare.run(artifacts=built, ds=ds, out=out)
    finally:
        linking.use_kg(None)
    q = {row["id"]: row for row in result["questions"]}
    assert len(q) == 5 and q[1]["winner"] == "GraphRAG" and q[2]["winner"] is None
    assert q[1]["gold"].startswith("士林區 has the most native street-tree species (3)")
    assert q[5]["gold"] is None and q[5]["rag"]["correct"] is None
    assert q[1]["rag"]["correct"] is True and q[1]["faithfulness"]["rag"] == 0.5
    assert q[1]["graphrag"]["status"] == "ok" and q[1]["graphrag"]["triples"]
    assert all(q[i]["gold"] for i in range(1, 5))
    assert all(name in q[4]["gold"] for name in ("Artocarpus altilis", "Moraceae"))
    assert result["summary"]["rag_correct"] == 4
    assert all(isinstance(t["inferred"], bool) for t in q[1]["graphrag"]["triples"])
    assert json.loads(out.read_text())["summary"] == result["summary"]


def test_verbatim_artifacts_and_source_records(server, built):
    client, _ = server
    for path in ("eda", "ontology", "reasoning", "graphml", "comparison"):
        assert client.get("/api/" + path).json() == json.loads((built / (path + ".json")).read_bytes())
    data = client.get("/api/sources").json()
    assert {s["name"] for s in data["sources"]} == set(data["samples"])
    assert data["samples"]["forestry"] == json.loads((RAW / "private/nativetree_133.json").read_bytes())[0]
    assert client.get("/api/stats").json()["kg"] == json.loads((built / "kg_stats.json").read_bytes())
    trap = client.get("/api/merges").json()["featured"][0]
    assert trap["title"].startswith("麵包樹")
    assert (trap["zh_only"]["taxon_id"], trap["with_sci"]["taxon_id"]) == ("t0040269", "t0104511")


def test_scene_cors_and_issue_filter(server):
    client, _ = server
    campus = client.get("/api/species/t0020001").json()["campus"]
    assert any(r["scene_ids"] == ["S01"] for r in campus)
    origin = "http://localhost:5173"
    assert client.get("/api/stats", headers={"Origin": origin}).headers["access-control-allow-origin"] == origin
    issues = client.get("/api/issues").json()["issues"]
    assert issues
    for row in issues:
        assert {"entity_label", "taxon_id"} <= row.keys()
    kind = issues[0]["type"]
    assert client.get("/api/issues", params={"type": kind}).json()["issues"] == [i for i in issues if i["type"] == kind]
    assert client.get("/api/issues?type=absent").json() == {"issues": []}


def test_ask_logging_and_evidence(server, monkeypatch):
    client, srv = server
    monkeypatch.setattr("treegraph.graphrag.graphrag_answer", lambda q: dict(
        answer=q, triples=[dict(s="a", p="p", o="b", source="inferred")]))
    graph = client.post("/api/ask", json={"question": "test", "mode": "graphrag"}).json()
    assert graph["triples"][0]["inferred"] is True
    monkeypatch.setattr("treegraph.rag.rag_answer", lambda q, **kw: dict(
        answer="answer", chunks=[dict(id="c1", text=q, score=1.0, source="wiki")]))
    live = client.post("/api/ask", json={"question": "test", "mode": "rag"}).json()
    assert live == dict(cached=False, status="ok", answer="answer",
                        chunks=[dict(id="c1", text="test", score=1.0, source="wiki")])
    before = len((srv.logs / "ask.jsonl").read_text().splitlines())
    assert client.post("/api/ask", json={"question": ""}).status_code == 400
    assert client.post("/api/ask", json={"mode": "other"}).status_code == 400
    assert client.post("/api/ask", json=[]).status_code == 422
    assert len((srv.logs / "ask.jsonl").read_text().splitlines()) == before + 3


def test_sparql_local_select_and_unbound(server):
    client, _ = server
    query = 'SELECT ?ask ?x WHERE { VALUES ?ask { "text" } OPTIONAL { <urn:absent> <urn:p> ?x } }'
    assert client.post("/api/sparql", json={"query": query}).json()["rows"] == [{"ask": "text", "x": None}]
    assert client.post("/api/sparql", json={"query": "ASK FROM tg:asserted { ?s ?p ?o }"}).json()["rows"] == [{"ask": True}]
    for query in ["ASK FROM <urn:unused> {}", "ASK { SERVICE <urn:unused> {} }"]:
        assert client.post("/api/sparql", json={"query": query}).status_code == 400


def test_overview_budget():
    from server.kg import KG
    from rdflib import Dataset
    kg = KG(Path("unused"))
    kg.ds = Dataset(default_union=True)
    kg.asserted = kg.ds.graph(TG.asserted)
    kg.inferred = kg.ds.graph(TG.inferred)
    for i in range(150):
        tid = str(i)
        kg.counts[tid] = {("臺北市", "大安區"): 1}
        family = node("family", tid)
        kg.asserted.add((node("species", tid), TG.parentTaxon, family))
        kg.asserted.add((family, TG.parentTaxon, node("order", tid)))
    graph = kg.overview()
    ids = {n["data"]["id"] for n in graph["nodes"]}
    assert len(ids) == 300
    assert all({e["data"]["source"], e["data"]["target"]} <= ids for e in graph["edges"])


def test_artifacts_loaded_once(tmp_path, monkeypatch):
    monkeypatch.setenv("TREEGRAPH_ARTIFACTS", str(tmp_path))
    path = tmp_path / "species.json"
    path.write_text(json.dumps([dict(taxon_id="t1", zh_label="榕樹")]))
    with TestClient(create_app(warm_rag=False)) as client:
        path.write_text("[]")
        assert client.get("/api/search?q=榕樹").json()["results"][0]["taxon_id"] == "t1"


def test_main_entry_uses_env(monkeypatch):
    import runpy
    monkeypatch.setenv("TREEGRAPH_HOST", "localhost")
    monkeypatch.setenv("TREEGRAPH_PORT", "8651")
    with patch("uvicorn.run") as start:
        runpy.run_module("server.__main__", run_name="__main__")
    start.assert_called_once_with("server.app:app", host="localhost", port=8651)
