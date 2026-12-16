import json

import httpx
import pytest

from treegraph import extract, llm


def test_extracts_only_grounded_typed_facts(monkeypatch):
    species = dict(taxon_id="t1", wiki_text="花為白色，三月盛開。", forestry={"announcement": "果實為核果。"})
    facts = [
        ("hasFlowerColor", "White", "wiki", "花為白色"),
        ("fruitingIn", 3, "wiki", "三月"),
        ("fruitingIn", True, "wiki", "三月"),
        ("hasFlowerColor", "Unknown", "wiki", "花為白色"),
        ("hasFruitType", "Drupe", "wiki", "果實為核果"),
        ("hasFruitType", "Drupe", "forestry", ""),
    ]

    def chat(messages, *, json_schema, **kwargs):
        prompt = str(messages)
        for values in extract.allowed_values().values():
            assert all(str(v) in prompt for v in values)
        return json.dumps({"facts": [dict(predicate=p, value=v, source_id=s, evidence=e)
                                     for p, v, s, e in facts]})
    monkeypatch.setattr(extract, "chat", chat)
    result = extract.extract_traits(species)
    assert len(result["accepted"]) == 2
    assert len(result["rejected"]) == 4


def test_batch_retries_failure_and_skips_empty(tmp_path, monkeypatch):
    rows = [dict(taxon_id=k, wiki_text=k) for k in ("ok", "bad", "")]
    (tmp_path / "species.json").write_text(json.dumps(rows))
    calls = []
    def run(row):
        calls.append(row["taxon_id"])
        if calls == ["ok", "bad"]:
            raise llm.LLMUnavailable("offline")
        return dict(taxon_id=row["taxon_id"], accepted=[], rejected=[])
    monkeypatch.setattr(extract, "extract_traits", run)
    for expected in (["bad"], []):
        result = extract.extract_all(workers=1, artifacts=tmp_path)
        assert list(result["errors"]) == expected
        assert json.loads((tmp_path / "extractions.json").read_bytes()) == result
    assert calls == ["ok", "bad", "bad"]


def test_chat_contract(monkeypatch):
    monkeypatch.setenv("TREEGRAPH_LLM_BASE", "https://fixture.invalid/v1/")
    monkeypatch.setenv("TREEGRAPH_LLM_MODEL", "fixture")
    monkeypatch.setenv("PROMUS_API_KEY", "fixture-key")
    def post(url, *, json, headers, timeout):
        assert url.endswith("/v1/chat/completions")
        assert json["response_format"]["json_schema"] == {"name": "out", "schema": {}}
        assert json["stream"] is False and timeout == 120 and json["model"] == "fixture"
        assert headers["Authorization"] == "Bearer fixture-key"
        return httpx.Response(524, request=httpx.Request("POST", url))
    monkeypatch.setattr(httpx, "post", post)
    with pytest.raises(llm.LLMUnavailable):
        llm.chat([], json_schema={})
