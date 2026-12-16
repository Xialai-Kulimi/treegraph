import json

from treegraph.fetch.campus import load_campus_plants
from treegraph.fetch.forestry import load_forestry_native
from treegraph.fetch.newtaipei import load_newtaipei_trees
from treegraph.fetch.taipei import load_taipei_trees
from treegraph.http import http


def test_taipei_columns_and_size(raw):
    df = load_taipei_trees(raw)
    assert len(df) == 20
    assert list(df) == ["TreeID", "Dist", "Region", "TreeType", "Diameter", "TreeHeight", "TWD97X", "TWD97Y"]


def test_newtaipei_counts(raw):
    df = load_newtaipei_trees(raw)
    assert list(df) == ["town_na", "site", "road_na", "species_name", "count"]
    assert (df["count"] > 0).all()
    assert "木棉" not in set(df.species_name)
    road = df[df.road_na == "商港一路"]
    assert dict(zip(road.species_name, road["count"])) == {"水黃皮": 14, "茄苳": 78, "苦楝": 4}


def test_forestry_fields(raw):
    row, = load_forestry_native(raw)
    assert set(row) == {"common_name", "scientific_name", "growth_name", "flower_phase", "fruit_phase",
                        "announcement", "url", "photo"}
    assert row["flower_phase"] == "5~8"
    assert all(row[k].startswith("https://nativetree.forest.gov.tw/") for k in ("url", "photo"))


def test_campus_parse(raw):
    row, = load_campus_plants(raw)
    assert row["title"] == "大王椰子"
    assert row["scientific_name"] == "Roystonea regia (H. B. et K.) Cook."
    assert row["planting_sites"] == ["大門口兩側", "學生第二宿舍周邊"]
    assert row["aliases"] == ["王棕", "山大王", "皇冠棕櫚"]


def test_forestry_missing_snapshot_paginates_once(raw, tmp_path, monkeypatch):
    rows = json.loads((raw / "private/nativetree_133.json").read_bytes())
    pages = []
    def get(url, params, headers):
        pages.append(params["page_index"])
        return {"data": rows, "page_count": 2}
    monkeypatch.setattr(http, "json", get)
    assert load_forestry_native(tmp_path) == load_forestry_native(tmp_path)
    assert pages == [1, 2]


def test_missing_csv_snapshots_download_once(raw, tmp_path, monkeypatch):
    from treegraph.fetch.newtaipei import META
    from treegraph.fetch.taipei import URL

    csv_url = "https://fixture.test/campus.csv"
    monkeypatch.setenv("TREEGRAPH_CAMPUS_CSV_URL", csv_url)
    meta = json.loads((raw / "newtaipei_meta.json").read_bytes())
    urls = {META: "newtaipei_meta.json", URL: "TaipeiTree.csv", csv_url: "private/campus_plants_site.csv",
            meta["result"]["distribution"][1]["resourceDownloadUrl"]: "NewTaipeiTree.csv"}
    calls = []
    def get(url):
        calls.append(url)
        return (raw / urls[url]).read_bytes()
    monkeypatch.setattr(http, "get", get)
    for _ in range(2):
        load_newtaipei_trees(tmp_path)
        load_taipei_trees(tmp_path)
        load_campus_plants(tmp_path)
    assert sorted(calls) == sorted(urls)
