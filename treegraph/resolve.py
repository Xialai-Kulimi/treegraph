import httpx
"""Resolve each source identification before merging records by TaiCOL ID."""
import re
from typing import TypedDict

from .clean import Candidate, CULTIVAR, INFRA, core_species_candidates, normalize_sci, normalize_zh
from .http import http
from .paths import ARTIFACTS, write_json

BASE = "https://api.taicol.tw/v2"


class Species(TypedDict):
    taxon_id: str
    accepted_name: str
    name_author: str | None
    zh_label: str
    alt_labels: list[str]
    synonyms: list[str]
    genus: str | None
    genus_zh: str | None
    family: str | None
    family_zh: str | None
    order: str | None
    order_zh: str | None
    alien_type: str | None
    is_endemic: bool
    redlist: str | None
    rank: str
    cultivar_of: str | None
    sources: list[str]


def _split(value):
    return [s.strip() for s in re.split("[,，]", value or "") if s.strip()]


def _rows(get, endpoint, **params):
    payload = get(BASE + "/" + endpoint, params)
    if int(payload.get("status", {}).get("code", 200)) != 200:
        raise ValueError(f"TaiCOL {endpoint}: {payload['status']}")
    rows = list(payload["data"])
    total = payload.get("info", {}).get("total", len(rows))
    if endpoint == "taxon" and rows and len(rows) < total and "taxon_id" not in params:
        while len(rows) < total:
            page = get(BASE + "/taxon", {**params, "offset": len(rows)})
            if not page["data"]:
                break
            rows.extend(page["data"])
    return rows


def _match(get, zh, sci, cultivar, raw_zh=None):
    if sci:
        hits = _rows(get, "nameMatch", name=sci)
        for status in ("accepted", "not-accepted"):
            for hit in hits:
                if hit["taicol_name_status"] == status and hit.get("taxon_id"):
                    return hit, "sci"
        if cultivar:
            for hit in _rows(get, "taxon", scientific_name=sci):
                if hit["taxon_status"] == "accepted":
                    return hit, "sci"

    hits = []
    for variant in _zh_variants(zh, raw_zh):
        # Common names are shared across kingdoms (木瓜 is also a boxfish in TaiCOL): keep plants only.
        hits = [h for h in _rows(get, "taxon", common_name=variant)
                if h["taxon_status"] == "accepted" and h.get("kingdom", "Plantae") == "Plantae"]
        if hits:
            break
    if not hits:
        for variant in _zh_variants(zh, raw_zh):
            wiki_sci = _wiki_scientific_name(get, variant)
            if wiki_sci:
                for status in ("accepted", "not-accepted"):
                    for hit in _rows(get, "nameMatch", name=normalize_sci(wiki_sci)):
                        if hit["taicol_name_status"] == status and hit.get("taxon_id"):
                            return {**hit, "via_wiki": variant, "wiki_sci": wiki_sci}, "wiki"
    infra = bool(INFRA.search(sci) or re.search("變種|亞種|變型", zh))

    def priority(hit):
        exact = normalize_zh(hit["common_name_c"]) == zh
        alt = zh in map(normalize_zh, _split(hit["alternative_name_c"]))
        preferred = hit["rank"] in ("Variety", "Subspecies", "Form") if infra else hit["rank"] == "Species"
        label_priority = 2 if exact else int(alt)
        return label_priority, preferred

    return max(hits, key=priority, default=None), "zh"


def _zh_variants(zh, raw=None):
    """Lookup spellings for a Chinese name: as given, 台 form (TaiCOL often uses 台),
    the part before a parenthesis, and each name listed inside it (新北 writes 台灣海棗(刺葵))."""
    out = [zh, zh.replace("臺", "台")]
    m = re.match(r"^([^(（]+)[(（]([^)）]+)[)）]", (raw or zh).replace("台", "臺"))
    if m:
        out += [m.group(1), m.group(1).replace("臺", "台")]
        out += [x for x in re.split("[、,，及]", m.group(2)) if x]
    out += [v[:-1] for v in list(out) if v.endswith("樹") and len(v) > 2]
    return list(dict.fromkeys(v for v in out if v))


WIKI_API = "https://zh.wikipedia.org/w/api.php"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"


def _wiki_scientific_name(get, zh):
    """zh Wikipedia page for a common name -> its Wikidata item -> taxon name (P225)."""
    try:
        page = get(WIKI_API, {"action": "query", "prop": "pageprops", "ppprop": "wikibase_item",
                              "redirects": 1, "format": "json", "titles": zh})
        pages = page.get("query", {}).get("pages", {})
        qid = next((p.get("pageprops", {}).get("wikibase_item") for p in pages.values()
                    if p.get("pageprops", {}).get("wikibase_item")), None)
        if not qid:
            return None
        ent = get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json", {})
        claims = ent["entities"][qid].get("claims", {}).get("P225", [])
        return claims[0]["mainsnak"]["datavalue"]["value"] if claims else None
    except (KeyError, IndexError, StopIteration, ValueError, httpx.HTTPError):
        return None


def _parent_record(get, hit, zh):
    tid = hit["taxon_id"]
    detail = next(row for row in _rows(get, "taxon", taxon_id=tid) if row["taxon_id"] == tid)
    lineage = {r["rank"]: r for r in _rows(get, "higherTaxa", taxon_id=tid)}
    accepted = detail.get("simple_name") or hit["accepted_name"]
    label = normalize_zh(detail.get("common_name_c")) or zh or accepted
    record = dict(taxon_id=tid, accepted_name=accepted, zh_label=label, cultivar_of=None, sources=[],
                  is_endemic=detail.get("is_endemic") is True,
                  alt_labels=list(dict.fromkeys(normalize_zh(s) for s in _split(detail.get("alternative_name_c")))),
                  synonyms=_split(detail.get("synonyms")))
    record.update({k: detail.get(k) for k in ("alien_type", "name_author", "redlist", "rank")})
    for rank in ("Genus", "Family", "Order"):
        ancestor = lineage.get(rank, {})
        record[rank.lower()] = ancestor.get("simple_name")
        record[rank.lower() + "_zh"] = ancestor.get("common_name_c")
    return record


def resolve_all(candidates: list[Candidate] | None = None, *, get=http.json, artifacts=ARTIFACTS) -> list[Species]:
    records, merges, unresolved = {}, [], []
    for c in core_species_candidates() if candidates is None else candidates:
        zh = normalize_zh(c["zh"])
        raw_sci = c.get("sci") or ""
        sci = normalize_sci(raw_sci)
        cultivar = zh == "墨染櫻" or bool(CULTIVAR.search(raw_sci))
        if zh == "墨染櫻" and not sci:
            sci = "Prunus lannesiana var. speciosa"
        hit, method = _match(get, zh, sci, cultivar, c["zh"])
        tid = None
        if hit:
            parent = hit["taxon_id"]
            if parent not in records:
                records[parent] = _parent_record(get, hit, "" if cultivar else zh)
            tid = parent
            if cultivar:
                tid = "cv:" + zh
                if tid not in records:
                    records[tid] = {**records[parent], "taxon_id": tid, "cultivar_of": parent,
                                    "accepted_name": raw_sci or zh, "zh_label": zh, "rank": "Cultivar",
                                    "sources": [], "synonyms": [], "alt_labels": []}
            record = records[tid]
            if cultivar and raw_sci:
                record["accepted_name"] = raw_sci
            shown = c["zh"].replace("台", "臺").strip()  # keep the source's own punctuation for display
            if zh != record["zh_label"] and shown not in record["alt_labels"] and zh not in record["alt_labels"]:
                record["alt_labels"].append(shown)
            record["sources"] = sorted(set(record["sources"]).union(c["sources"]))

        for source in c["sources"]:
            entry = dict(raw_name=c["zh"], raw_sci=raw_sci or None, source=source,
                         normalized=sci if method == "sci" else zh, method=method, taxon_id=tid,
                         result="resolved" if tid else "unresolved",
                         note=((f"zh Wikipedia {hit['via_wiki']} -> Wikidata P225 {hit['wiki_sci']} -> TaiCOL "
                                if method == "wiki" else "") + (hit.get("taicol_name_status") or "")) if hit
                         else "No accepted taxon found")
            merges.append(entry)
            if not tid:
                unresolved.append(entry)

    species = list(records.values())
    for filename, rows in (("merges", merges), ("unresolved", unresolved), ("species", species)):
        write_json(artifacts / f"{filename}.json", rows)
    return species


if __name__ == "__main__":
    import json
    species = resolve_all()
    print(f"{len(species)} records")
    print(json.loads((ARTIFACTS / "unresolved.json").read_bytes()))
