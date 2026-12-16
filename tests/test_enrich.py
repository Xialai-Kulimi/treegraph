import json

from treegraph.enrich import enrich_all, flowering_months, parse_phase, wikidata
from treegraph.paths import write_json
from .conftest import FIXTURES


def test_flowering_threshold():
    assert flowering_months([0, 10, 40, 100, 35, 0]) == [3, 4, 5]
    assert flowering_months({"2": 4}) == []
    assert flowering_months({1: 3, 12: 10}) == [1, 12]


def test_phase_parse():
    assert parse_phase("5~8") == [5, 6, 7, 8]
    assert parse_phase("11~2") == [11, 12, 1, 2]
    assert parse_phase("全年") == list(range(1, 13))
    assert parse_phase("") == []
    assert parse_phase("3、4") == [3, 4]


def test_wikidata_batches():
    queries = []
    def get(url, params):
        queries.append(params["query"])
        return {"results": {"bindings": []}}
    wikidata([f"Name {i}" for i in range(51)], get)
    assert [q.count('"Name ') for q in queries] == [50, 1]


def test_enrich_artifacts(raw, tmp_path):
    record = dict(taxon_id="fixture-id", zh_label="無關", alt_labels=["茄苳"],
                  genus="Bischofia", accepted_name="Bischofia javanica")
    write_json(tmp_path / "species.json", [record])
    # Deliberately unrelated label exercises the ID join, independent of spelling.
    write_json(tmp_path / "merges.json", [dict(source="forestry", raw_name="日本女貞",
               raw_sci="Ligustrum liukiuense Koidz.", taxon_id="fixture-id")])
    write_json(tmp_path / "eda.json", {"top_species": []})
    def get(url, params):
        if url.endswith("/sparql"):
            path = "wikidata_sample.json"
        elif url.endswith("/w/api.php"):
            assert params["variant"] == "zh-tw" and params["redirects"] == 1
            if params["titles"] == "無關":
                return {"query": {"pages": {"1": {"extract": "這是一個地名。", "title": "地名"}}}}
            assert params["titles"] == "茄苳"
            path = "wiki/茄苳.json"
        elif url.endswith("/taxa"):
            assert params == dict(q="Bischofia javanica", rank="species,variety", per_page=1)
            path = "inat/taxa_bischofia.json"
        else:
            assert url.endswith("/observations/histogram")
            assert params == dict(taxon_id=156333, place_id=7887, term_id=12, term_value_id=13,
                                  interval="month_of_year", date_field="observed")
            path = "inat/hist_bischofia.json"
        return json.loads((FIXTURES / path).read_bytes())
    result, = enrich_all(raw=raw, artifacts=tmp_path, get=get)
    assert result["wiki_title"] == "秋楓"
    assert "茄苳" in result["wiki_text"]
    assert "纖維" in result["uses_zh"] and "纤维" not in result["uses_zh"]
    assert result["wikidata_qid"] == "Q8248272"
    assert result["flowering_months"] == [2, 3]
    assert result["forestry"]["flower_months"] == [5, 6, 7, 8]
    assert result == json.loads((tmp_path / "species.json").read_bytes())[0]
    assert json.loads((tmp_path / "eda.json").read_bytes()) == {
        "top_species": [], "coverage": dict(flowering_months=100, wiki_text=100, wikidata_qid=100)}
