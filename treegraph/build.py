import re
"""Build the asserted inventory and species graph from local artifacts."""
import json
import shutil
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from functools import cache, lru_cache
from urllib.parse import quote

import pandas as pd
from rdflib import BNode, Dataset, Graph, Literal, URIRef
from rdflib.namespace import OWL, PROV, RDF, RDFS, SKOS, XSD

from .clean import normalize_sci, normalize_zh
from .extract import vocabulary
from .fetch.campus import load_campus_plants, load_scene_annotations
from .fetch.newtaipei import load_newtaipei_trees
from .fetch.taipei import load_taipei_trees
from .ontology import ID, TG, load_ontology
from .paths import ARTIFACTS, RAW, write_json


def node(*parts):
    return ID["/".join(quote(str(part), safe=":") for part in parts)]


def _sci_key(name):
    """Genus + epithet, lower-case, hybrid sign dropped: 'Bauhinia × blakeana' == 'Bauhinia ×blakeana'."""
    words = re.sub(r"[^a-z ]", " ", (name or "").lower()).split()
    return " ".join(words[:2])


def _site_key(site):
    """'大草坪東、西兩側' and '大草坪東、西側' are one place; so are '…之風雨走廊邊' and '…的風雨走廊邊'."""
    return re.sub(r"[之的、，,。\s兩]", "", site or "")


def source(name):
    return node("source", name)


def _read(path):
    return json.loads(path.read_bytes())


SOURCE_KEYS = {"清冊": "inventory", "校園": "campus", "全景圖標註": "panorama", "TaiCOL": "taicol",
               "Wikidata": "wikidata", "iNaturalist": "inaturalist", "平臺": "forestry", "維基": "wiki",
               "LLM 抽取": "llm", "推論": "inferred", "網站學名": "campus-name", "iStaging": "istaging"}


def _sources(g):
    for row in _read(ARTIFACTS / "ontology.json")["sources"]:
        abbr = row["abbr"]
        s = source(SOURCE_KEYS[abbr])
        g.add((s, RDF.type, TG.InformationSource))
        g.add((s, RDFS.label, Literal(abbr, lang="zh-Hant")))
        g.add((s, RDFS.comment, Literal(row["what"], lang="en")))
    for name, parent in [("taipei", "inventory"), ("newtaipei", "inventory"),
                         ("llm:wiki", "wiki"), ("llm:forestry", "forestry")]:
        s = source(name)
        g.add((s, RDF.type, TG.InformationSource))
        g.add((s, RDFS.label, Literal(name)))
        g.add((s, PROV.wasDerivedFrom, source(parent)))
        if name.startswith("llm:"):
            g.add((s, PROV.wasDerivedFrom, source("llm")))


def _species(g, rows, results, merges):
    claims = {}
    described = defaultdict(set)

    def claim(s, p, o, src="taicol", evidence=None):
        described[s].add(src)
        key = s, p, o, src
        if key not in claims:
            a = claims[key] = BNode()
            g.add((s, p, o))
            for prop, value in [(RDF.type, TG.Assertion), (RDF.subject, s), (RDF.predicate, p),
                                (RDF.object, o), (TG.source, source(src)), (TG.assertedBy, source(src))]:
                g.add((a, prop, value))
        if evidence:
            g.add((claims[key], RDF.value, Literal(evidence, lang="zh-Hant")))

    uses = {str(label): term for term in g.subjects(RDF.type, TG.Use) for label in g.objects(term, RDFS.label)}
    forms = {"喬木": TG.Tree, "灌木": TG.Shrub, "小喬木": TG.SmallTree, "藤本": TG.Vine, "棕櫚型": TG.Palm}
    origins = {"native": TG.Native, "naturalized": TG.Naturalized, "invasive": TG.Naturalized,
               "cultured": TG.Cultivated}
    matches = defaultdict(list)
    source_labels = defaultdict(lambda: defaultdict(set))
    for merge in merges:
        matches[merge["taxon_id"]].append(merge)
        source_labels[merge["taxon_id"]][normalize_zh(merge["raw_name"])].add(merge["source"])
    for row in rows:
        tid = row["taxon_id"]
        s = node("species", tid)
        cultivar = row.get("cultivar_of")
        primary = "campus" if cultivar else "taicol"
        kind = TG.Cultivar if cultivar else TG.Species
        if row.get("rank") in ("Variety", "Subspecies", "Form"):
            kind = TG.InfraspecificTaxon
        claim(s, RDF.type, kind, primary)
        claim(s, TG.scientificName, Literal(row["accepted_name"]), primary)
        claim(s, RDFS.label, Literal(row["accepted_name"]), primary)
        claim(s, RDFS.label, Literal(row["zh_label"], lang="zh-Hant"), primary)
        if cultivar:
            parent = node("species", cultivar)
            claim(s, TG.cultivarOf, parent, primary)
            claim(s, TG.parentTaxon, parent, primary)
        else:
            claim(s, TG.taicolId, Literal(tid))
            child = s
            for rank in ("Genus", "Family", "Order"):
                key = rank.lower()
                if not row.get(key):
                    continue
                ancestor = node(key, row[key])
                claim(child, TG.parentTaxon, ancestor)
                claim(ancestor, RDF.type, TG[rank])
                claim(ancestor, TG.scientificName, Literal(row[key]))
                claim(ancestor, RDFS.label, Literal(row[key]))
                if row.get(key + "_zh"):
                    claim(ancestor, RDFS.label, Literal(row[key + "_zh"], lang="zh-Hant"))
                child = ancestor
        for label in row.get("alt_labels", []):
            for src in source_labels[tid].get(normalize_zh(label), {"taicol"}):
                claim(s, SKOS.altLabel, Literal(label, lang="zh-Hant"), src)
        for merge in matches[tid]:
            raw_name, src = merge["raw_name"], merge["source"]
            prop = RDFS.label if raw_name == row["zh_label"] else SKOS.altLabel
            claim(s, prop, Literal(raw_name, lang="zh-Hant"), src)
            sci = merge.get("raw_sci")
            if (src == "campus" and sci and merge.get("method") == "sci"
                    and (merge.get("note") in ("not-accepted", "synonym")
                         or normalize_sci(sci) in {normalize_sci(n) for n in row.get("synonyms", [])})):
                claim(s, TG.synonym, Literal(sci), src)
        for name in row.get("synonyms", []):
            claim(s, TG.synonym, Literal(name))
        if row.get("alien_type") in origins:
            claim(s, TG.hasOriginStatus, origins[row["alien_type"]])
        if row.get("is_endemic"):
            claim(s, TG.hasOriginStatus, TG.Endemic)
        if row.get("redlist"):
            status = node("redlist", row["redlist"])
            g.add((status, RDF.type, TG.ConservationStatus))
            g.add((status, RDFS.label, Literal(row["redlist"])))
            claim(s, TG.hasConservationStatus, status)
        for key, prop, src in [("wikidata_qid", TG.wikidataQID, "wikidata"), ("inat_id", TG.inatId, "inaturalist"),
                               ("gbif_id", TG.gbifId, "wikidata")]:
            if row.get(key) is not None:
                claim(s, prop, Literal(str(row[key])), src)
        if row.get("wikidata_qid"):
            claim(s, OWL.sameAs, URIRef("http://www.wikidata.org/entity/" + row["wikidata_qid"]), "wikidata")
        if row.get("inat_obs_count") is not None:
            claim(s, TG.inatObservationCount, Literal(row["inat_obs_count"]), "inaturalist")
        f = row.get("forestry") or {}
        for text, src in [(row.get("wiki_text"), "wiki"), (f.get("announcement"), "forestry")]:
            if text:
                claim(s, TG.description, Literal(text), src)
        for months, prop, src in [(row.get("flowering_months", []), "floweringIn", "inaturalist"),
                                  (f.get("flower_months", []), "floweringIn", "forestry"),
                                  (f.get("fruit_months", []), "fruitingIn", "forestry")]:
            for month in months:
                claim(s, TG[prop], vocabulary()[prop][month], src)
        if f.get("growth_name") in forms:
            claim(s, TG.hasGrowthForm, forms[f["growth_name"]], "forestry")
        for label in row.get("uses_zh", []):
            term = uses.get(label, node("use", label))
            g.add((term, RDF.type, TG.Use))
            g.add((term, RDFS.label, Literal(label, lang="zh-Hant")))
            claim(s, TG.hasUse, term, "wikidata")
        for fact in results.get(tid, {}).get("accepted", []):
            prop = fact["predicate"]
            claim(s, TG[prop], vocabulary()[prop][fact["value"]], "llm:" + fact["source_id"], fact["evidence"])
        for src in described[s].union(row.get("sources", [])):
            claim(s, TG.describedBy, source(src), src)


@lru_cache(maxsize=4096)
def _decimal(value):
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    if number.is_finite():
        return Literal(format(number, "f"), datatype=XSD.decimal)


def _inventory(g, merges, raw, stats, rows_for_scenes=()):
    lookup = {}
    fallback = defaultdict(set)
    campus_ids = {}
    for m in merges:
        label = normalize_zh(m["raw_name"])
        if m["taxon_id"]:
            species = node("species", m["taxon_id"])
            lookup[m["source"], label] = species
            fallback[label].add(species)
            if m["source"] == "campus":
                campus_ids[label, m.get("raw_sci") or ""] = species
        else:
            lookup.setdefault((m["source"], label), None)

    @cache
    def resolve(src, label):
        name = normalize_zh(label)
        if (src, name) in lookup:
            return lookup[src, name]
        if len(fallback[name]) == 1:
            return next(iter(fallback[name]))

    @cache
    def place(kind, path, label, parent=None):
        uri = node(kind, *path)
        g.add((uri, RDF.type, TG[kind]))
        g.add((uri, RDFS.label, Literal(label, lang="zh-Hant")))
        if parent:
            g.add((uri, TG.partOf, parent))
        return uri

    country = place("Country", ("臺灣",), "臺灣")

    @cache
    def district(city, dist):
        return place("District", (city, dist), dist, place("City", (city,), city, country))

    @cache
    def road(city, dist, name):
        return place("Road", (city, dist, name), name, district(city, dist))

    def organism(tree, kind, taxon, where, src, attributes=()):
        pairs = [(RDF.type, kind), (TG.ofSpecies, taxon), (TG.locatedIn, where), (TG.source, src)]
        g.addN((tree, p, o, g) for p, o in (*pairs, *attributes) if o is not None)

    src = source("taipei")
    properties = (TG.dbhCm, TG.heightM, TG.twd97X, TG.twd97Y)
    stats["unmapped_taipei_rows"] = 0
    for tree_id, dist, region, label, *values in load_taipei_trees(raw).itertuples(index=False, name=None):
        taxon = resolve("taipei", label) if pd.notna(label) else None
        if taxon is None:
            stats["unmapped_taipei_rows"] += 1
            continue
        organism(node("tree", tree_id), TG.StreetTree, taxon, road("臺北市", dist, region), src,
                 zip(properties, map(_decimal, values)))

    groups = Counter()
    for row in load_newtaipei_trees(raw).fillna("").itertuples(index=False):
        taxon = resolve("newtaipei", row.species_name)
        if taxon:
            groups[row.town_na, row.road_na, row.site, taxon] += row.count
    for (town, name, site, taxon), count in groups.items():
        group = node("group", town, name, site, taxon.rsplit("/", 1)[1])
        organism(group, TG.StreetTreeGroup, taxon, road("新北市", town, name), source("newtaipei"),
                 [(TG.individualCount, Literal(count))])

    campus = place("Campus", ("ntust",), "國立臺灣科技大學", district("臺北市", "大安區"))
    for alias in ("臺科大", "台科大", "臺灣科技大學", "台灣科技大學", "NTUST"):
        g.add((campus, SKOS.altLabel, Literal(alias, lang="zh-Hant")))
    sites = {}
    for row in load_campus_plants(raw):
        taxon = campus_ids.get((normalize_zh(row["title"]), row["scientific_name"]))
        if taxon:
            for site in row["planting_sites"]:
                sites.setdefault(_site_key(site), site)
                zone = place("CampusZone", (site,), site, campus)
                tree = node("campus-tree", taxon.rsplit("/", 1)[1], site)
                organism(tree, TG.CampusTree, taxon, zone, source("campus"))

    # 全景圖標註: trees a team member identified in each iStaging panorama (data/raw/istaging_annotations.csv).
    by_sci, by_zh = {}, {}
    for r in rows_for_scenes:
        for name in [r["accepted_name"], *(r.get("synonyms") or [])]:
            by_sci.setdefault(_sci_key(name), r["taxon_id"])
        for name in [r["zh_label"], *(r.get("alt_labels") or [])]:
            by_zh.setdefault(normalize_zh(name), r["taxon_id"])
    for ann in load_scene_annotations(raw):
        tid = by_sci.get(_sci_key(ann["scientific_name"])) or by_zh.get(normalize_zh(ann["zh"]))
        if not tid:
            stats.setdefault("unmapped_scene_annotations", []).append(ann["zh"])
            continue
        scene = node("scene", ann["scene_id"])
        g.add((scene, RDF.type, TG.Scene))
        g.add((scene, RDFS.label, Literal(f"{ann['scene_id']} {ann['scene_name']}", lang="zh-Hant")))
        g.add((scene, TG.source, source("panorama")))
        site = ann["location"] or ann["scene_name"]
        site = sites.get(_site_key(site), site)  # the team's wording → the official site name
        zone = place("CampusZone", (site,), site, campus)
        tree = node("campus-tree", tid, site)
        organism(tree, TG.CampusTree, node("species", tid), zone, source("campus"))
        g.addN([(tree, TG.depictedIn, scene, g)])


def _populate(g, rows, merges, artifacts, raw, stats):
    g += load_ontology()
    g.bind("tg", TG)
    g.bind("id", ID)
    _sources(g)
    path = artifacts / "extractions.json"
    _species(g, rows, _read(path)["results"] if path.exists() else {}, merges)
    tids = {row["taxon_id"] for row in rows}
    _inventory(g, [m for m in merges if not m["taxon_id"] or m["taxon_id"] in tids], raw, stats, rows)
    return g


def build_graph(*, artifacts=ARTIFACTS, raw=RAW) -> Graph:
    return _populate(Graph(), _read(artifacts / "species.json"), _read(artifacts / "merges.json"),
                     artifacts, raw, {})


def build(*, artifacts=ARTIFACTS, raw=RAW):
    from .reason import materialize
    ds = Dataset()
    stats = {}
    rows, merges = _read(artifacts / "species.json"), _read(artifacts / "merges.json")
    g = _populate(ds.graph(TG.asserted), rows, merges, artifacts, raw, stats)
    report = materialize(g, dataset=ds)
    inferred = ds.graph(TG.inferred)
    # N-Triples is valid Turtle. Stream the same asserted bytes into TriG
    # to avoid a second full-graph pretty-print and its sorting overhead.
    ttl = artifacts / "kg.ttl"
    g.serialize(ttl, format="nt", encoding="utf-8")
    with (artifacts / "kg.trig").open("wb") as out, ttl.open("rb") as asserted:
        out.write(f"{TG.asserted.n3()} {{\n".encode())
        shutil.copyfileobj(asserted, out)
        out.write(f"}}\n{TG.inferred.n3()} {{\n".encode())
        inferred.serialize(out, format="nt", encoding="utf-8")
        out.write(b"}\n")
    trees = sum(1 for _ in g.subjects(RDF.type, TG.StreetTree))
    campus = sum(1 for _ in g.subjects(RDF.type, TG.CampusTree))
    stats.update(classes_used=len({c for c in g.objects(None, RDF.type) if (c, RDF.type, OWL.Class) in g}),
                 entities=len({s for s in g.subjects() if isinstance(s, URIRef) and s.startswith(ID)}),
                 triples=len(g), inferred_triples=len(inferred), species=len(rows), individuals=trees + campus,
                 street_trees=trees, street_tree_groups=sum(1 for _ in g.subjects(RDF.type, TG.StreetTreeGroup)))
    write_json(artifacts / "reasoning.json", report)
    write_json(artifacts / "kg_stats.json", stats)
    return stats


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False))
