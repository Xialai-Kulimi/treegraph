import os
"""Extract and independently validate source-grounded trait claims."""
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import cache
from typing import TypedDict

from rdflib.namespace import RDF, RDFS

from .llm import chat
from .ontology import TG, load_ontology
from .paths import ARTIFACTS, write_json


class Fact(TypedDict):
    predicate: str
    value: str | int
    source_id: str
    evidence: str


class ExtractionResult(TypedDict):
    taxon_id: str
    accepted: list[Fact]
    rejected: list[dict]


@cache
def vocabulary():
    graph = load_ontology()
    result = {}
    for kind in (TG.LeafType, TG.LeafArrangement, TG.FlowerColor, TG.FruitType,
                 TG.LeafHabit, TG.Use, TG.Month):
        terms = set(graph.subjects(RDF.type, kind)) | set(graph.subjects(RDFS.subClassOf, kind))
        values = {int(graph.value(t, RDF.value)) if kind == TG.Month else t.removeprefix(TG): t
                  for t in sorted(terms)}
        for predicate in graph.subjects(RDFS.range, kind):
            result[predicate.removeprefix(TG)] = values
    return result


def allowed_values():
    return {key: list(values) for key, values in vocabulary().items()}


def _texts(species):
    sources = {"wiki": species.get("wiki_text"), "forestry": (species.get("forestry") or {}).get("announcement")}
    # The morphology description sits near the top of a Wikipedia article; cap length so one call stays fast.
    return {k: v.strip()[:MAX_SOURCE_CHARS] for k, v in sources.items() if v and v.strip()}


MAX_SOURCE_CHARS = 3000


def extract_traits(species: dict) -> ExtractionResult:
    result = ExtractionResult(taxon_id=species["taxon_id"], accepted=[], rejected=[])
    sources = _texts(species)
    if not sources:
        return result
    allowed = allowed_values()
    fields = {"predicate": {"enum": list(allowed)}, "value": {"type": ["string", "integer"]},
              "source_id": {"enum": list(sources)}, "evidence": {"type": "string"}}
    item = {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}
    schema = {"type": "object", "required": ["facts"], "additionalProperties": False,
              "properties": {"facts": {"type": "array", "items": item}}}
    prompt = ("只抽取原文明確陳述的事實。每筆須註明來源代號，逐字引用該來源的原文作為證據。"
              "月份使用整數。沒有證據時回傳空陣列。可用的關係與值如下。\n"
              + json.dumps(allowed, ensure_ascii=False))
    messages = [{"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(sources, ensure_ascii=False)}]
    facts = json.loads(chat(messages, json_schema=schema, timeout=float(os.getenv("TREEGRAPH_EXTRACT_TIMEOUT", "600")),
                            thinking=False, max_tokens=4000))["facts"]
    if not isinstance(facts, list):
        raise ValueError("Expected a facts array")
    for fact in facts:
        if not isinstance(fact, dict) or set(fact) != set(fields):
            reason = "Invalid fact fields"
        elif (not isinstance(fact["predicate"], str) or type(fact["value"]) not in (str, int)
              or fact["value"] not in allowed.get(fact["predicate"], ())):
            reason = "Unknown predicate or value"
        elif (not isinstance(fact["source_id"], str) or not isinstance(fact["evidence"], str)
              or not fact["evidence"].strip() or fact["evidence"] not in sources.get(fact["source_id"], "")):
            reason = "Missing verbatim evidence in the cited source"
        else:
            result["accepted"].append(fact)
            continue
        result["rejected"].append(dict(fact=fact, reason=reason))
    return result


def extract_all(limit=None, workers=4, *, artifacts=ARTIFACTS):
    path = artifacts / "extractions.json"
    state = json.loads(path.read_bytes()) if path.exists() else {"results": {}, "errors": {}}
    rows = json.loads((artifacts / "species.json").read_bytes())
    todo = [r for r in rows if r["taxon_id"] not in state["results"] and _texts(r)][:limit]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {pool.submit(extract_traits, r): r["taxon_id"] for r in todo}
        for future in as_completed(pending):
            tid = pending[future]
            try:
                state["results"][tid] = future.result()
            except Exception as exc:
                state["errors"][tid] = f"{type(exc).__name__}: {exc}"
            else:
                state["errors"].pop(tid, None)
            write_json(path, state)
    if not path.exists():
        write_json(path, state)
    return state


if __name__ == "__main__":
    extract_all()
