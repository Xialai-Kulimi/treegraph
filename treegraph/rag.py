"""Plain RAG baseline: a shared text corpus of source facts, bge-m3 retrieval and an LLM answer.

The corpus holds source text (Wikipedia, forestry announcements, campus pages) and one sentence per
asserted fact group from ``kg.ttl``. Nothing produced by the reasoner (``tg:inferred``) is used.
"""
import json
from collections import Counter, defaultdict
from typing import Protocol, TypedDict

import numpy as np
from rdflib import Graph
from rdflib.namespace import RDF

from . import llm
from .graphml import SPECIES_CLASSES, TRAIT_PROPERTIES, _district_of, _label, _local, _taxonomy
from .ontology import ID, TG
from .paths import ARTIFACTS, RAW, write_json

CHUNK, OVERLAP = 400, 50
MODEL = "BAAI/bge-m3"
SOURCE_NAMES = {"inaturalist": ("iNaturalist 觀察紀錄", "iNaturalist observations"),
                "forestry": ("林業保育署原生樹種平臺", "forestry native-tree platform"),
                "llm:wiki": ("維基百科（LLM 抽取）", "Wikipedia, LLM-extracted"),
                "llm:forestry": ("林業保育署平臺（LLM 抽取）", "forestry platform, LLM-extracted"),
                "wikidata": ("Wikidata", "Wikidata"), "taicol": ("TaiCOL", "TaiCOL")}


class Chunk(TypedDict):
    id: str
    text: str
    source: str
    taxon_id: str | None


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> np.ndarray:
        """Return one L2-normalized row per text."""


class BgeEmbedder:
    def __init__(self, model=MODEL):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(model, device="cpu")

    def encode(self, texts):
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, batch_size=16), dtype=np.float32)


def split_text(text: str, size=CHUNK, overlap=OVERLAP) -> list[str]:
    text = " ".join((text or "").split())
    if not text:
        return []
    step = size - overlap
    return [text[i:i + size] for i in range(0, max(len(text) - overlap, 1), step)]


def _read(path):
    return json.loads(path.read_bytes()) if path.exists() else []


def _source_of(g, s, p, o):
    """Sources recorded by the reified assertions of an asserted triple."""
    found = set()
    for a in g.subjects(RDF.object, o):
        if (a, RDF.subject, s) in g and (a, RDF.predicate, p) in g:
            found.update(_local(src) for src in g.objects(a, TG.source))
    return found


def _labels(g, terms, lang="zh-Hant"):
    return ("、" if lang.startswith("zh") else ", ").join(sorted(_label(g, t, lang) for t in terms))


def _species_facts(g, sp):
    """(source, text) sentences for one species, built only from asserted triples."""
    zh, sci = _label(g, sp), str(g.value(sp, TG.scientificName) or "")
    name = f"{zh}（{sci}）" if sci else zh
    facts = []
    tax = _taxonomy(g, sp)
    genus, family = tax.get(TG.Genus), tax.get(TG.Family)
    if genus is not None or family is not None:
        parts_zh, parts_en = [], []
        for node, en in ((genus, "genus"), (family, "family")):
            if node is not None:
                latin = str(g.value(node, TG.scientificName) or _local(node))
                zh_name = _label(g, node)
                parts_zh.append(f"{zh_name}（{latin}）" if zh_name != latin else latin)
                parts_en.append(f"{en} {latin}")
        facts.append(("kg:taxonomy", f"依 TaiCOL，{name}屬於{'、'.join(parts_zh)}。"
                                     f"According to TaiCOL, {sci or zh} belongs to {', '.join(parts_en)}."))
    origins = sorted(g.objects(sp, TG.hasOriginStatus))
    if origins:
        facts.append(("kg:origin", f"依 TaiCOL，{name}的原生狀態為{_labels(g, origins)}。"
                                   f"TaiCOL origin status of {sci or zh}: {_labels(g, origins, 'en')}."))
    for prop, zh_word, en_word in ((TG.floweringIn, "花期", "flowers"), (TG.fruitingIn, "果期", "fruits")):
        by_source = defaultdict(set)
        for month in g.objects(sp, prop):
            for src in _source_of(g, sp, prop, month) or {"unknown"}:
                by_source[src].add(int(g.value(month, RDF.value) or _local(month).removeprefix("Month")))
        for src in sorted(by_source):
            months = sorted(by_source[src])
            zh_src, en_src = SOURCE_NAMES.get(src, (src, src))
            facts.append(("kg:phenology", f"依{zh_src}，{name}的{zh_word}為{'、'.join(map(str, months))} 月。"
                                          f"According to {en_src}, {sci or zh} {en_word} in months "
                                          f"{', '.join(map(str, months))}."))
    uses = sorted(g.objects(sp, TG.hasUse))
    if uses:
        facts.append(("kg:uses", f"{name}的用途：{_labels(g, uses)}。Uses of {sci or zh}: {_labels(g, uses, 'en')}."))
    forms = sorted(g.objects(sp, TG.hasGrowthForm))
    if forms:
        facts.append(("kg:growth", f"{name}的生長型為{_labels(g, forms)}。"
                                   f"Growth form of {sci or zh}: {_labels(g, forms, 'en')}."))
    traits = sorted({o for p in TRAIT_PROPERTIES if p != TG.hasGrowthForm for o in g.objects(sp, p)})
    if traits:
        facts.append(("kg:traits", f"{name}的形態特徵：{_labels(g, traits)}。"
                                   f"Traits of {sci or zh}: {_labels(g, traits, 'en')}."))
    return facts


def _inventory_facts(g):
    """Per (species, district) counts straight from the inventories; no reasoner output."""
    district = _district_of(g)
    taipei, newtaipei, campus = Counter(), Counter(), defaultdict(set)
    for tree in g.subjects(RDF.type, TG.StreetTree):
        sp, place = g.value(tree, TG.ofSpecies), g.value(tree, TG.locatedIn)
        d = district(place) if place is not None else None
        if sp is not None and d is not None:
            taipei[sp, d] += 1
    for group in g.subjects(RDF.type, TG.StreetTreeGroup):
        sp, place = g.value(group, TG.ofSpecies), g.value(group, TG.locatedIn)
        d = district(place) if place is not None else None
        if sp is not None and d is not None:
            newtaipei[sp, d] += int(g.value(group, TG.individualCount) or 0)
    for tree in g.subjects(RDF.type, TG.CampusTree):
        sp, zone = g.value(tree, TG.ofSpecies), g.value(tree, TG.locatedIn)
        if sp is not None and zone is not None:
            campus[sp].add(_label(g, zone))
    facts = []
    for counts, city, src_zh, src_en, src in ((taipei, "臺北市", "臺北市行道樹清冊", "Taipei street-tree inventory",
                                              "inventory:taipei"),
                                             (newtaipei, "新北市", "新北市行道樹清冊", "New Taipei street-tree inventory",
                                              "inventory:newtaipei")):
        for (sp, d), n in sorted(counts.items()):
            zh, sci = _label(g, sp), str(g.value(sp, TG.scientificName) or "")
            facts.append((sp, src, f"{city}{_label(g, d)}有{zh} {n} 株行道樹（{src_zh}）。"
                                   f"{src_en}: {n} {sci or zh} trees in {_label(g, d)}, {city}."))
    for sp, zones in sorted(campus.items()):
        zh, sci = _label(g, sp), str(g.value(sp, TG.scientificName) or "")
        facts.append((sp, "inventory:campus", f"國立臺灣科技大學校園的{'、'.join(sorted(zones))}種有{zh}（校園植物導覽）。"
                                              f"NTUST campus plant guide: {sci or zh} grows at {', '.join(sorted(zones))}."))
    return facts


def _campus_texts(artifacts, raw):
    path = raw / "private/campus_plants_site.csv"
    if not path.exists():
        return []
    from .fetch.campus import load_campus_plants
    ids = {m["raw_name"]: m["taxon_id"] for m in _read(artifacts / "merges.json")
           if m.get("source") == "campus" and m.get("taxon_id")}
    out = []
    for row in load_campus_plants(raw):
        text = "；".join(x for x in (row.get("features"), row.get("notes")) if x)
        if text:
            out.append((ids.get(row["title"]), f"{row['title']}（{row['scientific_name']}）：{text}"))
    return out


def build_corpus(*, artifacts=ARTIFACTS, raw=RAW, graph: Graph | None = None) -> list[Chunk]:
    g = graph if graph is not None else Graph().parse(artifacts / "kg.ttl", format="nt")
    items = []
    for row in _read(artifacts / "species.json"):
        tid = row["taxon_id"]
        name = row.get("zh_label") or tid
        for text, src in ((row.get("wiki_text"), "wiki"), ((row.get("forestry") or {}).get("announcement"), "forestry")):
            for piece in split_text(text):
                items.append((tid, src, f"{name}：{piece}" if not piece.startswith(name) else piece))
    for tid, text in _campus_texts(artifacts, raw):
        for piece in split_text(text):
            items.append((tid, "campus", piece))
    species = sorted({s for cls in SPECIES_CLASSES for s in g.subjects(RDF.type, cls)
                      if str(s).startswith(str(ID["species/"]))})
    for sp in species:
        for src, text in _species_facts(g, sp):
            items.append((_local(sp), src, text))
    for sp, src, text in _inventory_facts(g):
        items.append((_local(sp), src, text))
    return [Chunk(id=f"c{i}", text=text, source=src, taxon_id=tid) for i, (tid, src, text) in enumerate(items)]


def build_index(embedder: Embedder | None = None, *, artifacts=ARTIFACTS, raw=RAW, chunks=None) -> int:
    chunks = chunks if chunks is not None else build_corpus(artifacts=artifacts, raw=raw)
    embedder = embedder or BgeEmbedder()
    vectors = np.asarray(embedder.encode([c["text"] for c in chunks]), dtype=np.float32)
    path = artifacts / "rag_index.npz"
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, embeddings=vectors, ids=np.array([c["id"] for c in chunks]))
    write_json(artifacts / "rag_chunks.json", chunks)
    return len(chunks)


_INDEX: dict = {}
_EMBEDDER: dict = {}


def _load(artifacts):
    path = artifacts / "rag_index.npz"
    key = (str(path), path.stat().st_mtime_ns)
    if _INDEX.get("key") != key:
        data = np.load(path)
        _INDEX.update(key=key, embeddings=data["embeddings"],
                      chunks=json.loads((artifacts / "rag_chunks.json").read_bytes()))
    return _INDEX["embeddings"], _INDEX["chunks"]


def retrieve(question: str, k=8, *, embedder: Embedder | None = None, artifacts=ARTIFACTS) -> list[dict]:
    embeddings, chunks = _load(artifacts)
    if embedder is None:
        embedder = _EMBEDDER.get("default") or _EMBEDDER.setdefault("default", BgeEmbedder())
    query = np.asarray(embedder.encode([question]), dtype=np.float32)[0]
    scores = embeddings @ query
    order = np.argsort(-scores, kind="stable")[:k]
    return [dict(id=chunks[i]["id"], text=chunks[i]["text"], score=round(float(scores[i]), 4)) for i in order]


SYSTEM = ("你是臺灣樹木知識助理。只能根據提供的資料片段回答，不得使用片段以外的知識。"
          "每個敘述後面用方括號標註所依據的片段編號，例如 [c12]。"
          "若片段不足以回答，請直接說明資料中沒有答案。請一律使用繁體中文回答。")


def rag_answer(question: str, k: int = 8, *, embedder: Embedder | None = None, artifacts=ARTIFACTS) -> dict:
    chunks = retrieve(question, k, embedder=embedder, artifacts=artifacts)
    context = "\n".join(f"[{c['id']}] {c['text']}" for c in chunks)
    answer = llm.chat([{"role": "system", "content": SYSTEM},
                       {"role": "user", "content": f"資料片段：\n{context}\n\n問題：{question}"}],
                      thinking=False)  # same answer-writing settings as GraphRAG
    return dict(answer=answer, chunks=chunks)


if __name__ == "__main__":
    print(json.dumps({"chunks": build_index()}, ensure_ascii=False))
