import re
import zlib

import numpy as np
import pytest
from rdflib import Dataset

from treegraph import rag
from treegraph.ontology import TG
from tests.fixtures.kg_fixture import make_kg


class FakeEmbedder:
    """Deterministic character-bigram hashing; no model download."""

    def encode(self, texts):
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for row, text in enumerate(texts):
            for a, b in zip(text, text[1:]):
                out[row, zlib.crc32((a + b).encode()) % 64] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    from pathlib import Path
    directory = tmp_path_factory.mktemp("kg")
    make_kg(directory, Path(__file__).parent / "fixtures" / "raw")
    return directory


def test_corpus_has_no_inferred_facts(built, raw):
    ds = Dataset()
    ds.parse(built / "kg.trig")
    taipei = [o for o in ds.graph(TG.inferred).objects(None, TG.occursIn) if "%E8%87%BA%E5%8C%97%E5%B8%82" in o
              and "District" not in o]
    assert taipei, "fixture inference must add a city-level occursIn 臺北市"
    chunks = rag.build_corpus(artifacts=built, raw=raw)
    texts = [c["text"] for c in chunks]
    # 臺北市 only appears inside inventory district sentences, never as a city-level occurrence claim.
    for text in texts:
        assert not re.search(r"臺北市(有|的)|分布於臺北市|occurs? in 臺北市|in 臺北市", text), text
        if "臺北市" in text:
            assert re.match(r"臺北市士林區有", text), text
    inventory = {c["text"].split("（")[0] for c in chunks if c["source"] == "inventory:taipei"}
    assert inventory == {"臺北市士林區有榕樹 4 株行道樹", "臺北市士林區有臺灣欒樹 1 株行道樹",
                         "臺北市士林區有茄苳 4 株行道樹"}
    # Origin statuses are the ones TaiCOL states; the reasoner's Endemic→Native adds nothing new here.
    origin = next(t for t in texts if t.startswith("依 TaiCOL，臺灣欒樹") and "原生狀態" in t)
    assert "特有" in origin


def test_corpus_includes_structured_facts(built, raw):
    chunks = rag.build_corpus(artifacts=built, raw=raw)
    by_source = {}
    for c in chunks:
        by_source.setdefault(c["source"], []).append(c)
    assert {"wiki", "campus", "kg:taxonomy", "kg:origin", "kg:phenology", "kg:uses", "kg:growth",
            "inventory:taipei", "inventory:newtaipei", "inventory:campus"} <= set(by_source)
    assert all(len(c["text"]) <= rag.CHUNK + 10 for c in by_source["wiki"])
    assert len(by_source["wiki"]) > 1
    texts = [c["text"] for c in chunks]
    assert any("榕樹（Ficus microcarpa）屬於榕屬（Ficus）、桑科（Moraceae）" in t for t in texts)
    assert any("新北市八里區有茄苳 78 株行道樹（新北市行道樹清冊）" in t for t in texts)
    assert any("依林業保育署原生樹種平臺，榕樹（Ficus microcarpa）的花期為3、4 月" in t for t in texts)
    assert any("依iNaturalist 觀察紀錄，榕樹（Ficus microcarpa）的花期為4、5 月" in t for t in texts)
    assert [c["id"] for c in chunks] == [f"c{i}" for i in range(len(chunks))]
    assert all(c["taxon_id"] for c in by_source["inventory:taipei"])


def test_answer_returns_chunks(built, raw, monkeypatch):
    calls = []

    def fake_chat(messages, **kwargs):
        calls.append(messages)
        return "榕樹在士林區有 4 株 [c1]。"
    monkeypatch.setattr("treegraph.llm.chat", fake_chat)
    n = rag.build_index(FakeEmbedder(), artifacts=built, raw=raw)
    assert (built / "rag_index.npz").exists() and (built / "rag_chunks.json").exists()
    result = rag.rag_answer("士林區有幾棵榕樹？", k=3, embedder=FakeEmbedder(), artifacts=built)
    assert result["answer"].startswith("榕樹") and len(result["chunks"]) == 3 <= n
    assert {"id", "text", "score"} == set(result["chunks"][0])
    scores = [c["score"] for c in result["chunks"]]
    assert scores == sorted(scores, reverse=True)
    prompt = calls[0][-1]["content"]
    assert all(f"[{c['id']}]" in prompt for c in result["chunks"])
