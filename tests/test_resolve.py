import json

from treegraph.resolve import resolve_all


def candidate(zh, sci=None, source="campus"):
    return dict(zh=zh, sci=sci, sources=[source], counts={source: 1})


def test_breadfruit_routes_and_lineage(tmp_path, taicol):
    sci, local = resolve_all([candidate("麵包樹", "Artocarpus incisa (Thunb.) L. f"),
                              candidate("麵包樹", source="taipei")], get=taicol, artifacts=tmp_path)
    assert (sci["taxon_id"], sci["accepted_name"]) == ("t0104511", "Artocarpus altilis")
    assert (sci["family"], sci["family_zh"]) == ("Moraceae", "桑科")
    assert (local["taxon_id"], local["accepted_name"]) == ("t0040269", "Artocarpus treculianus")
    merges = json.loads((tmp_path / "merges.json").read_bytes())
    assert [r["method"] for r in merges] == ["sci", "zh"]


def test_indicus_and_zh_spellings(tmp_path, taicol):
    rosewood, koelreuteria = resolve_all([candidate("印度紫檀", "Pterocarpus indicus"),
                                          candidate("台灣欒樹"), candidate("臺灣欒樹", source="taipei")],
                                         get=taicol, artifacts=tmp_path)
    assert (rosewood["taxon_id"], rosewood["accepted_name"]) == ("t0054990", "Pterocarpus indica")
    assert "Pterocarpus indicus" in rosewood["synonyms"]
    assert koelreuteria["taxon_id"] == "t0054151"
    assert koelreuteria["is_endemic"] is True
    assert koelreuteria["sources"] == ["campus", "taipei"]
    assert len(json.loads((tmp_path / "merges.json").read_bytes())) == 3


def test_cultivar_and_parent(tmp_path, taicol):
    parent, cv = resolve_all([candidate("墨染櫻", "Prunus lannesiana var. speciosa cv. Shin-sumizome")],
                             get=taicol, artifacts=tmp_path)
    assert cv["rank"] == "Cultivar"
    assert cv["taxon_id"] == "cv:墨染櫻"
    assert cv["cultivar_of"] == parent["taxon_id"] == "t0133636"


def test_unresolved_fallback(tmp_path):
    calls = []
    def get(url, params):
        calls.append(params)
        return {"data": []}
    assert resolve_all([candidate("未知", "Unknown plant")], get=get, artifacts=tmp_path) == []
    assert calls[:2] == [{"name": "Unknown plant"}, {"common_name": "未知"}]
    assert any(c.get("titles") == "未知" for c in calls)  # Wikipedia fallback was tried
    assert json.loads((tmp_path / "unresolved.json").read_bytes())[0]["source"] == "campus"


def test_scientific_status_priority_and_fallback(taicol, tmp_path):
    def get(url, params):
        if url.endswith("/nameMatch"):
            if params["name"] == "Unknown plant":
                return {"data": [{"taicol_name_status": "deleted", "taxon_id": "deleted"}]}
            return {"data": [
                {"taicol_name_status": "not-accepted", "taxon_id": "wrong"},
                {"taicol_name_status": "accepted", "taxon_id": "t0054151"},
            ]}
        return taicol(url, params)
    species = resolve_all([candidate("臺灣欒樹", "Koelreuteria henryi"),
                           candidate("台灣欒樹", "Unknown plant")], get=get, artifacts=tmp_path)
    assert [r["taxon_id"] for r in species] == ["t0054151"]
    assert [r["method"] for r in json.loads((tmp_path / "merges.json").read_bytes())] == ["sci", "zh"]


def test_common_name_rank_across_pages(taicol, tmp_path):
    offsets = []
    def get(url, params):
        if "name" in params:
            return {"data": []}
        if "common_name" in params:
            offsets.append(params.get("offset", 0))
            species = taicol(url, {"common_name": "臺灣欒樹"})["data"][0]
            variety = {**species, "rank": "Variety", "taxon_id": "t0054990"}
            return {"info": {"total": 2}, "data": [species if params.get("offset") else variety]}
        return taicol(url, params)
    result = resolve_all([candidate("臺灣欒樹"), candidate("臺灣欒樹", "Unknown plant var. minor")],
                         get=get, artifacts=tmp_path)
    assert [r["taxon_id"] for r in result] == ["t0054151", "t0054990"]
    assert offsets == [0, 1, 0, 1]


def test_zh_variants_cover_parentheses_and_tai():
    from treegraph.resolve import _zh_variants
    v = _zh_variants("臺灣海棗刺葵", "台灣海棗(刺葵)")
    assert "臺灣海棗" in v and "台灣海棗" in v and "刺葵" in v
    assert "台灣櫸" in _zh_variants("臺灣櫸")


def test_common_name_ignores_animals(tmp_path):
    from treegraph.resolve import _match
    def get(url, params):
        if url.endswith("/taxon") and params.get("common_name") == "木瓜":
            return {"data": [{"taxon_id": "t0031390", "taxon_status": "accepted", "kingdom": "Animalia", "rank": "Species",
                              "common_name_c": "粒突箱魨", "alternative_name_c": "木瓜", "simple_name": "Ostracion cubicum"}]}
        return {"data": []}
    hit, _ = _match(get, "木瓜", "", False)
    assert hit is None or hit.get("kingdom") != "Animalia"
