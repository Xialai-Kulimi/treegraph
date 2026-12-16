"""Try SPARQL generation for the comparison questions: time it and show what the query returns."""
import sys, time
from treegraph import compare, graphrag, linking

ids = [int(x) for x in (sys.argv[1] if len(sys.argv) > 1 else "2,3,4").split(",")]
ds = linking.get_kg()
for q in compare.QUESTIONS:
    if q["id"] not in ids:
        continue
    question = q["question_zh"]
    ents = linking.link_entities(question)
    t = time.time()
    sparql = graphrag.generate_sparql(question, ents)
    gen = time.time() - t
    res = graphrag.run_sparql(sparql, graph=ds)
    print(f"== Q{q['id']} generated in {gen:.0f} s; status={res['status']} rows={len(res['rows'])} {res.get('error') or ''}")
    print(sparql)
    for row in res["rows"][:8]:
        print("  ", {k: str(v)[:40] for k, v in row.items()})
    print("  gold:", (compare.GOLD[q['id']](ds) if q['id'] in compare.GOLD else None or "")[:300])
