"""Attach external facts to resolved species and publish enrichment coverage."""
import json
import re

from opencc import OpenCC

from .clean import normalize_zh
from .eda import eda_stats
from .fetch.forestry import load_forestry_native
from .http import http
from .paths import RAW, ARTIFACTS, write_json

TW = OpenCC("s2tw")
INAT = "https://api.inaturalist.org/v1"


def flowering_months(counts) -> list[int]:
    if isinstance(counts, dict):
        counts = [counts.get(str(m), counts.get(m, 0)) for m in range(1, 13)]
    if sum(counts) < 5:
        return []
    maximum = max(counts)
    return [m for m, n in enumerate(counts, 1) if 10 * n >= 3 * maximum]


def parse_phase(value: str) -> list[int]:
    if "全年" in (value or ""):
        return list(range(1, 13))
    months = []
    for start, end in re.findall(r"(\d+)(?:\s*月?\s*[~～至\-–]\s*(\d+))?", value or ""):
        first, last = int(start), int(end or start)
        if 1 <= first <= 12 and 1 <= last <= 12:
            months.extend((first - 1 + i) % 12 + 1 for i in range((last - first) % 12 + 1))
    return list(dict.fromkeys(months))


def _wiki(record, get):
    labels = [s for s in [record["zh_label"], *record["alt_labels"]] if s]
    names = list(dict.fromkeys([*map(normalize_zh, labels), record["accepted_name"]]))
    genus = record.get("genus") or record["accepted_name"].split()[0]
    for name in names:
        result = get("https://zh.wikipedia.org/w/api.php",
                     dict(action="query", prop="extracts", explaintext=1, redirects=1,
                          variant="zh-tw", titles=name, format="json"))
        for page in result["query"]["pages"].values():
            text = TW.convert(page.get("extract", ""))
            normalized_text = normalize_zh(text)
            if re.search(r"\b" + re.escape(genus) + r"\b", text, re.I) or any(
                    normalize_zh(label) in normalized_text for label in labels):
                return dict(wiki_title=TW.convert(page["title"]), wiki_text=text)
    return dict(wiki_title=None, wiki_text=None)


def _inat(name, get):
    taxa = get(INAT + "/taxa", dict(q=name, rank="species,variety", per_page=1))["results"]
    result = dict(inat_id=None, inat_obs_count=None, flowering_months=[])
    if taxa and taxa[0]["name"].casefold() == name.casefold():
        taxon = taxa[0]
        hist = get(INAT + "/observations/histogram",
                   dict(taxon_id=taxon["id"], place_id=7887, term_id=12, term_value_id=13,
                        interval="month_of_year", date_field="observed"))
        result.update(inat_id=taxon["id"], inat_obs_count=taxon.get("observations_count"),
                      flowering_months=flowering_months(hist["results"]["month_of_year"]))
    return result


def wikidata(names, get=http.json) -> dict:
    names = list(dict.fromkeys(names))
    records = {}
    for i in range(0, len(names), 50):
        values = " ".join(json.dumps(name, ensure_ascii=False) for name in names[i:i + 50])
        query = f"""SELECT DISTINCT ?item ?name ?useLabel WHERE {{
          VALUES ?name {{ {values} }}
          ?item wdt:P225 ?name .
          OPTIONAL {{ ?item wdt:P366 ?use . ?use rdfs:label ?useLabel .
                     FILTER(LANG(?useLabel) IN ("zh-hant", "zh")) }}
        }} ORDER BY ?name ?item ?useLabel"""
        result = get("https://query.wikidata.org/sparql", dict(query=query, format="json"))
        for row in result["results"]["bindings"]:
            name = row["name"]["value"]
            qid = row["item"]["value"].rsplit("/", 1)[-1]
            record = records.setdefault(name, dict(wikidata_qid=qid, uses_zh=[]))
            if qid == record["wikidata_qid"] and "useLabel" in row:
                use = TW.convert(row["useLabel"]["value"])
                if use not in record["uses_zh"]:
                    record["uses_zh"].append(use)
    return records


def enrich_all(*, artifacts=ARTIFACTS, raw=RAW, get=http.json) -> list[dict]:
    species = json.loads((artifacts / "species.json").read_bytes())
    merges = json.loads((artifacts / "merges.json").read_bytes())
    ids = {(m["raw_name"], m.get("raw_sci")): m["taxon_id"] for m in merges
           if m["source"] == "forestry" and m["taxon_id"]}
    forestry = {}
    for row in load_forestry_native(raw):
        tid = ids.get((row["common_name"], row["scientific_name"] or None))
        if tid:
            forestry[tid] = dict(growth_name=row["growth_name"], announcement=row["announcement"],
                                 flower_months=parse_phase(row["flower_phase"]), fruit_months=parse_phase(row["fruit_phase"]))
    uses = wikidata((r["accepted_name"] for r in species), get)
    for record in species:
        name = record["accepted_name"]
        record.update(uses.get(name, dict(wikidata_qid=None, uses_zh=[])),
                      forestry=forestry.get(record["taxon_id"]))
        record.update(_wiki(record, get))
        record.update(_inat(name, get))
    eda_path = artifacts / "eda.json"
    stats = json.loads(eda_path.read_bytes()) if eda_path.exists() else eda_stats(raw)
    stats["coverage"] = {k: round(100 * sum(bool(r[k]) for r in species) / len(species), 2) if species else 0
                         for k in ("wiki_text", "flowering_months", "wikidata_qid")}
    write_json(artifacts / "species.json", species)
    write_json(eda_path, stats)
    return species


if __name__ == "__main__":
    enrich_all()
    print(json.loads((ARTIFACTS / "eda.json").read_bytes())["coverage"])
