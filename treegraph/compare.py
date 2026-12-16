"""Five-question comparison of plain RAG and GraphRAG (ontology spec §1).

Gold answers for questions 1–4 come from SPARQL over the KG. An LLM judge marks each system's answer
correct against the gold answer and scores faithfulness (share of answer sentences supported by the
evidence that system retrieved). ``winner``, ``reason`` and ``ontology_role`` stay for a human to fill;
re-running keeps whatever a human already wrote.
"""
import argparse
import json
import re
import sys

from . import graphrag, linking, llm, rag
from .build import node
from .linking import label_of
from .ontology import TG
from .paths import ARTIFACTS, write_json

QUESTIONS = [
    dict(id=1, kind="aggregation",
         question_en="Which Taipei district has the most native street-tree species?",
         question_zh="臺北市哪一區的原生行道樹種類最多？"),
    dict(id=2, kind="multi-hop",
         question_en="Which street trees are in the same family as 榕樹 (Ficus microcarpa) and also flower in spring, "
                     "and in which districts are they planted?",
         question_zh="和榕樹同科、而且也在春天開花的行道樹有哪些？種在哪些區？"),
    dict(id=3, kind="multi-hop",
         question_en="I want to see trees in flower in March. Which ones can I see at NTUST and in Daan District (大安區)?",
         question_zh="想在 3 月看到開花的樹，台科大和大安區有哪些可以看？"),
    dict(id=4, kind="class-hierarchy",
         question_en="Is the 麵包樹 (breadfruit tree) at NTUST native, endemic or introduced, where does it sit in the "
                     "taxonomy, and what is its correct scientific name?",
         question_zh="台科大的麵包樹是原生、特有還是外來種？它在分類階層中屬於哪一屬、哪一科？正確學名是什麼？"),
    dict(id=5, kind="single-hop",
         question_en="What do the bark and leaves of 茄苳 (Bischofia javanica) look like?",
         question_zh="茄苳的樹皮和葉子長什麼樣子？"),
]
HUMAN_FIELDS = ("winner", "reason", "ontology_role")
TAIPEI = node("City", "臺北市")
DAAN = node("District", "臺北市", "大安區")
FICUS = node("species", "t0046305")
ZH = 'FILTER(langMatches(lang(?name), "zh-Hant"))'


def _rows(ds, query):
    result = graphrag.run_sparql(query, timeout=600, limit=100_000, graph=ds)
    if result["status"] != "ok":
        raise RuntimeError(result["error"])
    return result["rows"]


def gold_q1(ds):
    rows = _rows(ds, f"""SELECT ?name (COUNT(DISTINCT ?sp) AS ?n) WHERE {{
  VALUES ?status {{ tg:Native tg:Endemic }}
  ?sp tg:hasOriginStatus ?status .
  ?tree tg:ofSpecies ?sp ; a tg:StreetTree ; tg:locatedIn ?road .
  ?road tg:partOf ?d . ?d a tg:District ; tg:partOf <{TAIPEI}> ; rdfs:label ?name .
}} GROUP BY ?name ORDER BY DESC(?n)""")
    if not rows:
        return None
    ranked = [(str(r["name"]), int(r["n"])) for r in rows]
    top = [name for name, n in ranked if n == ranked[0][1]]
    rest = ", ".join(f"{name} ({n})" for name, n in ranked[len(top):len(top) + 3])
    text = f"{'、'.join(top)} has the most native street-tree species ({ranked[0][1]})"
    text += f", followed by {rest}." if rest else "."
    return text + (" Native includes endemic species; counts use Taipei street-tree inventory records resolved "
                   "to TaiCOL taxa.")


def gold_q2(ds):
    family = _rows(ds, f"""SELECT ?fam ?name WHERE {{
  <{FICUS}> tg:parentTaxon+ ?fam . ?fam a tg:Family ; rdfs:label ?name . {ZH} }}""")
    if not family:
        return None
    fam = family[0]["fam"]
    rows = _rows(ds, f"""SELECT ?name (GROUP_CONCAT(DISTINCT ?dname; separator="、") AS ?districts) WHERE {{
  ?sp tg:parentTaxon+ <{fam}> ; tg:floweringIn ?m .
  VALUES ?m {{ tg:Month3 tg:Month4 tg:Month5 }}
  FILTER(?sp != <{FICUS}>)
  ?ind tg:ofSpecies ?sp ; tg:locatedIn ?road . ?road a tg:Road ; tg:partOf ?d .
  ?d a tg:District ; rdfs:label ?dname .
  ?sp rdfs:label ?name . {ZH}
}} GROUP BY ?name ORDER BY ?name""")
    head = f"榕樹 is in {family[0]['name']} ({str(fam).rsplit('/', 1)[-1]})."
    if not rows:
        return head + " No other street-tree species of that family flowers in March–May in the KG."
    items = [f"{r['name']} ({r['districts']})" for r in rows]
    return head + " Street-tree species of the same family flowering in spring (March–May): " + "; ".join(items) + "."


def gold_q3(ds):
    campus = _rows(ds, f"""SELECT DISTINCT ?name WHERE {{
  ?sp tg:floweringIn tg:Month3 . ?t tg:ofSpecies ?sp ; a tg:CampusTree .
  ?sp rdfs:label ?name . {ZH} }} ORDER BY ?name""")
    daan = _rows(ds, f"""SELECT ?name (COUNT(?t) AS ?n) WHERE {{
  ?sp tg:floweringIn tg:Month3 . ?t tg:ofSpecies ?sp ; a tg:StreetTree ; tg:locatedIn ?road .
  ?road tg:partOf <{DAAN}> . ?sp rdfs:label ?name . {ZH}
}} GROUP BY ?name ORDER BY DESC(?n)""")
    ntust = "、".join(str(r["name"]) for r in campus) or "none recorded"
    street = "、".join(f"{r['name']} ({int(r['n'])})" for r in daan) or "none recorded"
    return f"Flowering in March — NTUST campus: {ntust}. Daan District street trees (tree count): {street}."


def gold_q4(ds):
    rows = _rows(ds, """SELECT DISTINCT ?sp ?sci WHERE {
  { ?sp skos:altLabel "麵包樹"@zh-Hant } UNION { ?sp rdfs:label "麵包樹"@zh-Hant }
  ?t tg:ofSpecies ?sp ; a tg:CampusTree . ?sp tg:scientificName ?sci . }""")
    if not rows:
        return None
    sp, sci = rows[0]["sp"], str(rows[0]["sci"])
    statuses = sorted({label_of(ds, r["s"]) for r in _rows(ds, f"SELECT ?s WHERE {{ <{sp}> tg:hasOriginStatus ?s }}")})
    lineage = _rows(ds, f"""SELECT ?a ?kind WHERE {{ <{sp}> tg:parentTaxon+ ?a . ?a a ?kind .
  VALUES ?kind {{ tg:Genus tg:Family tg:Order }} }}""")
    order = {str(TG.Genus): 0, str(TG.Family): 1, str(TG.Order): 2}
    chain = " → ".join(f"{str(r['a']).rsplit('/', 1)[-1]} ({label_of(ds, r['a'])})"
                       for r in sorted(lineage, key=lambda r: order[str(r["kind"])]))
    synonyms = sorted(str(r["s"]) for r in _rows(ds, f"SELECT ?s WHERE {{ <{sp}> tg:synonym ?s }}"))
    others = _rows(ds, f"""SELECT DISTINCT ?o ?sci WHERE {{ ?o rdfs:label "麵包樹"@zh-Hant ; tg:scientificName ?sci .
  FILTER(?o != <{sp}>) }}""")
    text = (f"The NTUST 麵包樹 is {label_of(ds, sp)} {sci} (TaiCOL {str(sp).rsplit('/', 1)[-1]}); "
            f"origin status: {'、'.join(statuses) or 'unknown'}; taxonomy: {chain}.")
    if synonyms:
        text += f" Synonyms include {', '.join(synonyms[:5])}."
    if others:
        text += (f" Note: the Chinese name 麵包樹 alone resolves to a different taxon, {others[0]['sci']} "
                 f"(TaiCOL {str(others[0]['o']).rsplit('/', 1)[-1]}).")
    return text


GOLD = {1: gold_q1, 2: gold_q2, 3: gold_q3, 4: gold_q4}


def _json(text):
    match = re.search(r"\{.*\}", text, re.S)
    return json.loads(match.group(0) if match else text)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?])|(?<=\.)\s+|\n+", text or "")
    return [p.strip(" -*•\t") for p in parts if re.sub(r"\[[a-z]?\d+\]|\W", "", p.strip())]


FAITH_SCHEMA = {"type": "object", "properties": {"supported": {"type": "array", "items": {"type": "boolean"}}},
                "required": ["supported"]}
CORRECT_SCHEMA = {"type": "object", "properties": {"correct": {"type": "boolean"}, "why": {"type": "string"}},
                  "required": ["correct"]}


def faithfulness(answer: str, evidence: list[str]) -> float | None:
    """Share of answer sentences that the LLM judge marks as supported by ``evidence``."""
    sentences = split_sentences(answer)
    if not sentences:
        return 0.0
    numbered = "\n".join(f"{i + 1}. {s}" for i, s in enumerate(sentences))
    context = "\n".join(f"- {e}" for e in evidence) or "（沒有證據）"
    prompt = (f"證據：\n{context}\n\n回答的句子：\n{numbered}\n\n"
              f"對每一個句子判斷它的內容是否能由上面的證據支持（說明資料不足的句子算支持）。"
              f"回傳 JSON：{{\"supported\": [true/false, ...]}}，共 {len(sentences)} 個布林值，順序與句子相同。")
    try:
        flags = _json(llm.chat([{"role": "user", "content": prompt}], json_schema=FAITH_SCHEMA, thinking=False))["supported"]
    except (llm.LLMUnavailable, ValueError, KeyError, TypeError):
        return None
    if not isinstance(flags, list) or len(flags) != len(sentences) or any(type(f) is not bool for f in flags):
        return None
    return round(sum(flags) / len(sentences), 3)


def judge_correct(question: str, gold: str | None, answer: str) -> bool | None:
    if gold is None or not answer:
        return None if gold is None else False
    prompt = (f"問題：{question}\n\n標準答案（由知識圖譜 SPARQL 計算）：{gold}\n\n系統回答：{answer}\n\n"
              "系統回答的主要結論是否與標準答案一致？列舉題只要列出的項目大致正確、沒有明顯錯誤即可算對；"
              "答錯主要結論、說資料中沒有答案、或列出大量錯誤項目則算錯。回傳 JSON：{\"correct\": true/false, \"why\": \"...\"}")
    try:
        flag = _json(llm.chat([{"role": "user", "content": prompt}], json_schema=CORRECT_SCHEMA, thinking=False))["correct"]
        return flag if isinstance(flag, bool) else None
    except (llm.LLMUnavailable, ValueError, KeyError, TypeError):
        return None


def evidence_triples(result):
    return [dict(t, inferred=t.get("inferred", t.get("source") == "inferred")) for t in result.get("triples", [])]


def _chunk_sources(artifacts):
    path = artifacts / "rag_chunks.json"
    if not path.exists():
        return {}
    return {c["id"]: c.get("source") for c in json.loads(path.read_bytes())}


def _mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 3) if values else None


def summarize(questions: list[dict]) -> dict:
    def correct(mode):
        verdicts = [q[mode]["correct"] for q in questions if q[mode].get("correct") is not None]
        return sum(verdicts) if verdicts else None

    return dict(
        rag_correct=correct("rag"),
        graphrag_correct=correct("graphrag"),
        rag_faithfulness=_mean(q["faithfulness"]["rag"] for q in questions),
        graphrag_faithfulness=_mean(q["faithfulness"]["graphrag"] for q in questions),
    )


def _saved_questions(artifacts=ARTIFACTS):
    path = artifacts / "comparison.json"
    return json.loads(path.read_text(encoding="utf-8"))["questions"] if path.exists() else []


def run(questions=QUESTIONS, *, artifacts=ARTIFACTS, ds=None, embedder=None, out=None, keep=()) -> dict:
    ds = ds if ds is not None else linking.load_kg(artifacts / "kg.trig")
    linking.use_kg(ds)
    sources = _chunk_sources(artifacts)
    out = out or artifacts / "comparison.json"
    previous = {}
    if out.exists():
        previous = {q["id"]: q for q in json.loads(out.read_bytes()).get("questions", [])}
    rows = []
    for spec in questions:
        question = spec["question_zh"]
        _log(f"Q{spec['id']}: {question}")
        try:
            gold = GOLD[spec["id"]](ds) if spec["id"] in GOLD else None
        except Exception as exc:  # a failed gold query must not sink the other questions
            print(f"  gold failed: {exc}", file=sys.stderr)
            gold = None
        try:
            r = rag.rag_answer(question, embedder=embedder, artifacts=artifacts)
            r["chunks"] = [dict(c, source=c.get("source") or sources.get(c["id"])) for c in r["chunks"]]
        except Exception as exc:
            r = dict(answer="", chunks=[], error=f"{type(exc).__name__}: {exc}")
        _log(f"  RAG done: {(r.get('error') or r['answer'][:80])!r}")
        try:
            g = graphrag.graphrag_answer(question)
            g["triples"] = evidence_triples(g)
        except Exception as exc:
            g = dict(answer="", entities=[], sparql=None, path=[], triples=[], status="error",
                     error=f"{type(exc).__name__}: {exc}")
        _log(f"  GraphRAG done: status={g.get('status')} error={g.get('error')} sparql={(g.get('sparql') or '')[:160]!r}")
        r["correct"] = judge_correct(question, gold, r["answer"])
        g["correct"] = judge_correct(question, gold, g["answer"])
        faith = dict(rag=faithfulness(r["answer"], [c["text"] for c in r["chunks"]]),
                     graphrag=faithfulness(g["answer"], [f"{t['s']} | {t['p']} | {t['o']}" for t in g["triples"]]))
        row = dict(id=spec["id"], kind=spec["kind"], question_en=spec["question_en"],
                   question_zh=spec["question_zh"], gold=gold, rag=r, graphrag=g, faithfulness=faith,
                   **{k: previous.get(spec["id"], {}).get(k) for k in HUMAN_FIELDS})
        rows.append(row)
        _log(f"  judged: rag={r['correct']} graphrag={g['correct']}")
    if keep:  # --ids: merge the re-run questions into the earlier results
        rerun = {row["id"] for row in rows}
        rows = sorted([q for q in keep if q["id"] not in rerun] + rows, key=lambda q: q["id"])
    result = dict(questions=rows, summary=summarize(rows))
    write_json(out, result)
    return result


def _log(message):
    import time
    print(time.strftime("%H:%M:%S"), message, file=sys.stderr, flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the RAG vs GraphRAG comparison set.")
    parser.add_argument("--gold-only", action="store_true", help="print the SPARQL gold answers and exit")
    parser.add_argument("--ids", help="comma-separated question ids to re-run; the others keep their saved results")
    args = parser.parse_args(argv)
    if args.gold_only:
        ds = linking.get_kg()
        for qid, fn in GOLD.items():
            print(f"Q{qid}: {fn(ds)}")
        return
    if args.ids:
        ids = {int(x) for x in args.ids.split(",")}
        result = run([q for q in QUESTIONS if q["id"] in ids], keep=_saved_questions())
    else:
        result = run()
    print(json.dumps(result["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main()
