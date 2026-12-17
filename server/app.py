"""FastAPI server for Taiwan Tree Graph.

Artifacts are read from ``data/artifacts`` (override with ``TREEGRAPH_ARTIFACTS``). The KG is loaded once
in a background thread; KG endpoints answer 503 ``{"detail": "graph loading"}`` until it is ready.
Run with ``uv run uvicorn server.app:app --host 127.0.0.1 --port 8650`` or ``uv run python -m server``.
"""
import concurrent.futures as cf
import csv
import json
import logging
import os
import re
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from rdflib import URIRef

from treegraph import compare, graphrag, llm, provenance, rag
from treegraph.build import node
from treegraph.clean import normalize_zh
from treegraph.ontology import ID, TG
from treegraph.paths import ARTIFACTS, DATA, RAW

from .kg import INDIVIDUAL_KINDS, KG, id_parts, species_iri
from .store import Artifacts
from .sparql import execute

ROOT = Path(__file__).resolve().parents[1]
ASK_TIMEOUT, SPARQL_TIMEOUT, SPARQL_ROWS = float(os.getenv("TREEGRAPH_ASK_TIMEOUT", "15")), 5.0, 500
# With a slow fallback model, preset questions should show the verified cached answer at once.
PRESET_CACHE_FIRST = os.getenv("TREEGRAPH_PRESET_CACHE_FIRST", "0") == "1"
MODEL_DOWN = (llm.LLMUnavailable, cf.TimeoutError, httpx.HTTPError)



SOURCE_ZH = {"taipei": "臺北市行道樹清冊", "newtaipei": "新北市行道樹清冊", "forestry": "林業署原生樹種",
             "campus": "台科大校園植物"}

class AskBody(BaseModel):
    question: str = ""
    mode: str = "graphrag"
    preset_id: int | None = None


class SparqlBody(BaseModel):
    query: str


def _first_csv_row(path: Path):
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            row = next(csv.DictReader(stream), None)
    except OSError:
        return None
    return row


def _first_json_record(path: Path):
    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return None
    record = data[0] if isinstance(data, list) and data else None
    return record if isinstance(record, dict) else None


def _norm(text: str) -> str:
    text = re.sub(r"(?<=\s)[xX](?=\s)", "×", text or "").replace("ᵡ", "×")
    return normalize_zh(text).lower()


class Server:
    def __init__(self, artifacts=None, *, raw=None, web_dist=None, logs=None, ask_timeout=ASK_TIMEOUT,
                 sparql_timeout=SPARQL_TIMEOUT, kg_loader=None, warm_rag=True):
        self.root = Path(artifacts or os.getenv("TREEGRAPH_ARTIFACTS") or ARTIFACTS)
        self.raw = Path(raw or RAW)
        self.web = Path(web_dist or os.getenv("TREEGRAPH_WEB") or ROOT / "web" / "dist")
        self.logs = Path(logs or os.getenv("TREEGRAPH_LOGS") or DATA / "logs")
        self.ask_timeout, self.sparql_timeout = ask_timeout, sparql_timeout
        self.files = Artifacts(self.root)
        self.kg = KG(self.root / "kg.trig", loader=kg_loader)
        self.warm_rag = warm_rag
        self._log_lock = threading.Lock()

    # ---- lifecycle -------------------------------------------------------------------------------
    def start(self):
        self.files.load()
        self.pool = cf.ThreadPoolExecutor(max_workers=8, thread_name_prefix="ask")
        self.kg.start()
        if self.warm_rag:
            threading.Thread(target=self._warm_embedder, name="rag-warmup", daemon=True).start()

    def _warm_embedder(self):
        """Load bge-m3 ahead of the first question so /api/ask stays under the timeout."""
        if not (self.root / "rag_index.npz").exists():
            return
        try:
            embedder = rag._EMBEDDER.get("default") or rag._EMBEDDER.setdefault("default", rag.BgeEmbedder())
            embedder.encode(["warm up"])
        except Exception:  # sentence-transformers missing or no model: /api/ask falls back as usual
            pass

    def require_kg(self) -> KG:
        self.kg.start()
        if not self.kg.ready:
            raise HTTPException(503, "graph loading")
        return self.kg

    # ---- species helpers -------------------------------------------------------------------------
    def species_by_id(self) -> dict:
        return self.files.derived("species_by_id",
                                  lambda: {r["taxon_id"]: r for r in self.files.get("species.json")})

    def species_or_404(self, taxon_id):
        record = self.species_by_id().get(taxon_id)
        if record is None:
            raise HTTPException(404, "unknown species")
        return record

    def search_index(self):
        def build():
            entries = []
            for r in self.files.get("species.json"):
                names = [r.get("zh_label"), *(r.get("alt_labels") or []), r.get("accepted_name"),
                         *(r.get("synonyms") or [])]
                for i, name in enumerate(n for n in names if n):
                    entries.append((_norm(name), name, i, r))
            return entries
        return self.files.derived("search", build)

    def search(self, q: str, limit=20) -> list[dict]:
        key = _norm(q)
        if not key:
            return []
        best = {}
        for norm, name, i, r in self.search_index():
            if key == norm:
                rank = 0
            elif norm.startswith(key):
                rank = 1
            elif key in norm:
                rank = 2
            else:
                continue
            score = (rank, i, len(norm))
            tid = r["taxon_id"]
            if tid not in best or score < best[tid][0]:
                best[tid] = (score, name, r)
        rows = sorted(best.values(), key=lambda x: (x[0], x[2]["taxon_id"]))[:limit]
        return [dict(taxon_id=r["taxon_id"], zh_label=r.get("zh_label"), accepted_name=r.get("accepted_name"),
                     match=name) for _, name, r in rows]

    def entity_info(self, iri: str):
        parts = id_parts(iri)
        if parts and parts[0] == "species":
            tid = "/".join(parts[1:])
            record = self.species_by_id().get(tid)
            return (record or {}).get("zh_label") or tid, tid
        return (parts[-1] if parts else unquote(iri.rsplit("#", 1)[-1])), None

    def issues(self, kind=None) -> list[dict]:
        rows = []
        for issue in self.files.get("reasoning.json").get("issues", []):
            if kind and issue.get("type") != kind:
                continue
            label, tid = self.entity_info(issue.get("entity", ""))
            rows.append(dict(issue, entity_label=label, taxon_id=tid))
        return rows

    def value_label(self, predicate, value):
        if predicate in ("floweringIn", "fruitingIn"):
            return f"{value}月"
        labels = self.files.derived("vocab_labels", _vocabulary_labels)
        return labels.get((predicate, str(value)), str(value))

    def extractions_for(self, taxon_id):
        result = self.files.get("extractions.json").get("results", {}).get(taxon_id) or {}
        accepted = [dict(predicate=f.get("predicate"), value=f.get("value"),
                         value_label=self.value_label(f.get("predicate"), f.get("value")),
                         source_id=f.get("source_id"), evidence=f.get("evidence"))
                    for f in result.get("accepted", [])]
        return accepted, list(result.get("rejected", []))

    # ---- comparison / presets --------------------------------------------------------------------
    def presets(self) -> list[dict]:
        questions = self.files.get("comparison.json").get("questions") or compare.QUESTIONS
        return [dict(id=q["id"], question_en=q["question_en"], question_zh=q["question_zh"]) for q in questions]

    def find_preset(self, body: AskBody):
        questions = self.files.get("comparison.json").get("questions") or compare.QUESTIONS
        if body.preset_id is not None:
            match = next((q for q in questions if q["id"] == body.preset_id), None)
            if match is not None:
                return match
        return next((q for q in questions if body.question in (q["question_en"], q["question_zh"])), None)

    def chunk_sources(self) -> dict:
        return self.files.derived("chunk_sources",
                                  lambda: {c["id"]: c.get("source") for c in self.files.get("rag_chunks.json")})

    def cached_triples(self, stored):
        graph = self.kg.ds
        if graph is None and self.kg.path.is_file():
            graph = self.kg.path
        return provenance.enrich(graph, compare.evidence_triples(stored), stored.get("path", []), stored.get("sparql"))

    def cached_answer(self, preset, mode):
        if not preset or not isinstance(preset.get(mode), dict) or not preset[mode].get("answer"):
            return None
        stored = preset[mode]
        if mode == "rag":
            return dict(status="ok", cached=True, answer=stored["answer"], chunks=stored.get("chunks", []))
        return dict(status=stored.get("status", "ok"), cached=True, answer=stored["answer"],
                    entities=stored.get("entities", []), sparql=stored.get("sparql"), path=stored.get("path", []),
                    triples=self.cached_triples(stored))

    def live_answer(self, question, mode):
        if mode == "rag":
            out = rag.rag_answer(question, artifacts=self.root)
            sources = self.chunk_sources()
            chunks = [dict(c, source=c.get("source") or sources.get(c["id"])) for c in out["chunks"]]
            return dict(status="ok", cached=False, answer=out["answer"], chunks=chunks)
        out = graphrag.graphrag_answer(question)
        return dict(status=out.get("status", "ok"), cached=False, answer=out["answer"],
                    entities=out.get("entities", []), sparql=out.get("sparql"), path=out.get("path", []),
                    triples=compare.evidence_triples(out))

    def ask(self, body: AskBody):
        started = time.monotonic()
        if body.mode not in ("rag", "graphrag"):
            self.log(body.question, body, None, dict(status="invalid", cached=False), started, None)
            raise HTTPException(400, "mode must be rag or graphrag")
        preset = self.find_preset(body)
        question = body.question.strip() or (preset or {}).get("question_zh", "")
        if not question:
            self.log(question, body, preset, dict(status="invalid", cached=False), started, None)
            raise HTTPException(400, "question is empty")
        error = None
        cached_first = self.cached_answer(preset, body.mode) if PRESET_CACHE_FIRST else None
        if cached_first is not None:
            result = cached_first
        elif body.mode == "graphrag" and not self.kg.ready:
            self.kg.start()
            result = self.cached_answer(preset, body.mode)
            if result is None:
                self.log(question, body, preset, dict(status="graph_loading", cached=False), started, None)
                raise HTTPException(503, "graph loading")
        else:
            future = self.pool.submit(self.live_answer, question, body.mode)
            try:
                result = future.result(timeout=self.ask_timeout)
            except Exception as exc:
                future.cancel()
                error = f"{type(exc).__name__}: {exc}"
                result = self.cached_answer(preset, body.mode)
                if result is None:
                    if body.mode == "graphrag" and not isinstance(exc, MODEL_DOWN) and "PROMUS_API_KEY" not in str(exc):
                        result = dict(status="error", cached=False, answer="", entities=[], sparql=None,
                                      path=[], triples=[])
                    else:
                        result = dict(status="model_unavailable", cached=False)
        self.log(question, body, preset, result, started, error)
        return result

    def log(self, question, body, preset, result, started, error):
        entry = dict(time=datetime.now(timezone.utc).isoformat(timespec="seconds"), question=question,
                     mode=body.mode, preset_id=(preset or {}).get("id"), status=result.get("status"),
                     cached=result.get("cached"), elapsed_ms=round((time.monotonic() - started) * 1000),
                     error=error)
        try:
            with self._log_lock:
                self.logs.mkdir(parents=True, exist_ok=True)
                with (self.logs / "ask.jsonl").open("a", encoding="utf-8") as out:
                    out.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except OSError:
            logging.getLogger(__name__).exception("Could not append the ask log")

    # ---- stats -----------------------------------------------------------------------------------
    def contributions(self) -> dict:
        kg_stats = self.files.get("kg_stats.json")
        onto = self.files.get("ontology.json")
        counts = onto.get("counts", {})
        reasoning, graphml = self.files.get("reasoning.json"), self.files.get("graphml.json")
        comparison = self.files.get("comparison.json")
        summary = comparison.get("summary") or {}
        data_sources = [s for s in onto.get("sources", []) if s.get("abbr") not in ("推論", "LLM 抽取")]
        return dict(
            species=int(kg_stats.get("species") or len(self.files.get("species.json"))),
            street_trees=int(kg_stats.get("street_trees") or 0),
            street_tree_groups=int(kg_stats.get("street_tree_groups") or 0),
            sources=len(data_sources),
            classes=int(counts.get("classes") or len(onto.get("classes", []))),
            object_properties=int(counts.get("object_properties") or len(onto.get("object_properties", []))),
            data_properties=int(counts.get("data_properties") or len(onto.get("data_properties", []))),
            rules=int(counts.get("rules") or len(onto.get("rules", []))),
            triples=int(kg_stats.get("triples") or 0),
            inferred_triples=int(kg_stats.get("inferred_triples") or 0),
            issues=len(reasoning.get("issues", [])),
            link_prediction={k: graphml.get("link_prediction", {}).get(k) for k in ("hits_at_10", "mrr")},
            family_purity=graphml.get("family_purity"),
            communities=len(graphml.get("communities", [])),
            cross_family_groups=len(graphml.get("cross_family_groups", [])),
            rag_correct=summary.get("rag_correct"),
            graphrag_correct=summary.get("graphrag_correct"),
            questions=len(comparison.get("questions", [])),
            graded=sum(1 for q in comparison.get("questions", []) if (q.get("graphrag") or {}).get("correct") is not None),
        )

    def featured_merges(self) -> list[dict]:
        def build():
            species = self.species_by_id()
            by_name = {}
            for m in self.files.get("merges.json"):
                if m.get("taxon_id"):
                    by_name.setdefault(normalize_zh(m["raw_name"]), []).append(m)
            featured = []
            for name, rows in by_name.items():
                zh_only = next((m for m in rows if m.get("method") == "zh"), None)
                with_sci = next((m for m in rows if m.get("method") == "sci" and zh_only
                                 and m["taxon_id"] != zh_only["taxon_id"]), None)
                if not (zh_only and with_sci):
                    continue

                def side(m):
                    r = species.get(m["taxon_id"], {})
                    return dict(taxon_id=m["taxon_id"], name=f"{r.get('zh_label', m['raw_name'])} "
                                                             f"{r.get('accepted_name', '')}".strip())
                a, b = side(zh_only), side(with_sci)
                featured.append(dict(
                    title=f"{with_sci['raw_name']}: same Chinese name, two taxa",
                    zh_only=a, with_sci=b,
                    explanation=(f"Matching the Chinese name {zh_only['raw_name']} alone ({zh_only['source']}) gives "
                                 f"{a['name']} ({a['taxon_id']}). The {with_sci['source']} record also gives the "
                                 f"scientific name {with_sci.get('raw_sci') or '?'}, which TaiCOL resolves to "
                                 f"{b['name']} ({b['taxon_id']}). Resolving by scientific name first keeps the two "
                                 f"taxa apart."),
                    title_zh=f"{with_sci['raw_name']}：同一個中文名，兩個分類群",
                    explanation_zh=(f"只用中文名「{zh_only['raw_name']}」比對（{SOURCE_ZH.get(zh_only['source'], zh_only['source'])}），"
                                    f"會得到 {a['name']}（{a['taxon_id']}）。{SOURCE_ZH.get(with_sci['source'], with_sci['source'])}"
                                    f"的紀錄另外附了學名 {with_sci.get('raw_sci') or '?'}，TaiCOL 把它對到 {b['name']}（{b['taxon_id']}）。"
                                    f"先比對學名，才能把這兩個分類群分開。")))
            featured.sort(key=lambda f: (not f["title"].startswith("麵包樹"), f["title"]))
            return featured[:6]
        return self.files.derived("featured", build)

    def samples(self) -> dict:
        def build():
            found = {"taipei": _first_csv_row(self.raw / "TaipeiTree.csv"),
                     "newtaipei": _first_csv_row(self.raw / "NewTaipeiTree.csv"),
                     "forestry": _first_json_record(self.raw / "private" / "nativetree_133.json"),
                     "campus": _first_csv_row(self.raw / "private" / "campus_plants_site.csv")}
            return {k: v for k, v in found.items() if v}
        return self.files.derived("samples", build)


def _vocabulary_labels() -> dict:
    try:
        from treegraph.extract import vocabulary
        from treegraph.linking import label_of
        from treegraph.ontology import load_ontology
        g = load_ontology()
        return {(pred, str(value)): label_of(g, iri) for pred, values in vocabulary().items()
                for value, iri in values.items()}
    except Exception:
        return {}


def create_app(artifacts=None, **options) -> FastAPI:
    srv = Server(artifacts, **options)

    @asynccontextmanager
    async def lifespan(app):
        srv.start()
        try:
            yield
        finally:
            srv.pool.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="Taiwan Tree Graph", lifespan=lifespan)
    app.state.server = srv
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])
    get = srv.files.get

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        if request.url.path == "/api/ask":
            srv.log("", AskBody(), None, dict(status="invalid", cached=False), time.monotonic(), "invalid body")
        return await request_validation_exception_handler(request, exc)

    @app.get("/api/health")
    def health():
        return dict(kg=srv.kg.status, kg_error=srv.kg.error, artifacts=str(srv.root))

    @app.get("/api/stats")
    def stats():
        return dict(kg=get("kg_stats.json"), contributions=srv.contributions())

    @app.get("/api/sources")
    def sources():
        return dict(sources=get("eda.json").get("sources", []), abbreviations=get("ontology.json").get("sources", []),
                    samples=srv.samples())

    @app.get("/api/eda")
    def eda():
        return get("eda.json")

    @app.get("/api/merges")
    def merges():
        return dict(merges=get("merges.json"), unresolved=get("unresolved.json"), featured=srv.featured_merges())

    @app.get("/api/ontology")
    def ontology():
        return get("ontology.json")

    @app.get("/api/ontology.ttl")
    def ontology_ttl():
        path = ROOT / "ontology" / "treegraph.ttl"
        if not path.exists():
            raise HTTPException(404, "ontology file missing")
        return FileResponse(path, media_type="text/turtle; charset=utf-8", filename="treegraph.ttl")

    @app.get("/api/extractions")
    def extractions(taxon_id: str | None = None):
        species = srv.species_by_id()
        if taxon_id is None:
            results = get("extractions.json").get("results", {})
            rows = [dict(taxon_id=tid, zh_label=(species.get(tid) or {}).get("zh_label"),
                         accepted=len(r.get("accepted", [])), rejected=len(r.get("rejected", [])))
                    for tid, r in results.items()]
            return dict(species=sorted(rows, key=lambda r: (-r["accepted"], r["taxon_id"])))
        record = srv.species_or_404(taxon_id)
        accepted, rejected = srv.extractions_for(taxon_id)
        texts = [("wiki", record.get("wiki_text")), ("forestry", (record.get("forestry") or {}).get("announcement"))]
        return dict(taxon_id=taxon_id, sources=[dict(source_id=s, text=t) for s, t in texts if t],
                    accepted=accepted, rejected=rejected)

    @app.get("/api/reasoning")
    def reasoning():
        return get("reasoning.json")

    @app.get("/api/issues")
    def issues(type: str | None = None):
        return dict(issues=srv.issues(type))

    @app.get("/api/graphml")
    def graphml():
        return get("graphml.json")

    @app.get("/api/comparison")
    def comparison():
        data = get("comparison.json")
        questions = []
        for q in data["questions"]:
            g = q.get("graphrag")
            questions.append(dict(q, graphrag=dict(g, triples=srv.cached_triples(g))) if g else q)
        return dict(data, questions=questions)

    @app.get("/api/presets")
    def presets():
        return dict(presets=srv.presets())

    @app.get("/api/search")
    def search(q: str = ""):
        return dict(results=srv.search(q))

    @app.get("/api/species")
    def species_list():
        kg = srv.require_kg()
        return dict(species=[dict(taxon_id=r["taxon_id"], zh_label=r.get("zh_label"),
                                  accepted_name=r.get("accepted_name"), family=r.get("family"),
                                  family_zh=r.get("family_zh"), alien_type=r.get("alien_type"),
                                  is_endemic=bool(r.get("is_endemic")), campus=r["taxon_id"] in kg.campus,
                                  taipei_count=kg.taipei_count(r["taxon_id"]))
                             for r in get("species.json")])

    @app.get("/api/species/{taxon_id:path}")
    def species_detail(taxon_id: str):
        record = srv.species_or_404(taxon_id)
        kg = srv.require_kg()
        accepted, rejected = srv.extractions_for(taxon_id)
        llm_months = {p: sorted({int(f["value"]) for f in accepted if f["predicate"] == p
                                 and str(f["value"]).isdigit()}) for p in ("floweringIn", "fruitingIn")}
        forestry = record.get("forestry") or {}
        graphml = get("graphml.json")
        species = srv.species_by_id()
        similar = []
        for item in graphml.get("similar", {}).get(taxon_id, []):
            tid, score = (item["taxon_id"], item.get("score")) if isinstance(item, dict) else (item[0], item[1])
            similar.append(dict(taxon_id=tid, zh_label=(species.get(tid) or {}).get("zh_label")
                                or (item.get("zh") if isinstance(item, dict) else None), score=score))
        community = next(({"id": c["id"], "size": c["size"]} for c in graphml.get("communities", [])
                          if any((m.get("taxon_id") if isinstance(m, dict) else m) == taxon_id
                                 for m in c.get("species", []))), None)
        iri = str(species_iri(taxon_id))
        return dict(
            species=record,
            extractions=dict(accepted=accepted, rejected=rejected),
            traits=kg.traits(taxon_id),
            flowering=dict(inaturalist=sorted(record.get("flowering_months") or []),
                           forestry=sorted(forestry.get("flower_months") or []), llm=llm_months["floweringIn"]),
            fruiting=dict(forestry=sorted(forestry.get("fruit_months") or []), llm=llm_months["fruitingIn"]),
            districts=kg.districts(taxon_id),
            campus=[dict(zone=z, scene_ids=sorted(ids)) for z, ids in sorted(kg.campus.get(taxon_id, {}).items())],
            issues=[i for i in srv.issues() if i.get("entity") == iri],
            similar=similar,
            community=community,
            graph=kg.neighborhood(species_iri(taxon_id), depth=1, max_nodes=80),
        )

    @app.get("/api/graph")
    def graph(center: str | None = None, depth: int = 1):
        kg = srv.require_kg()
        if not center:
            return kg.overview()
        if center.startswith(str(ID)):
            iri = str(node(*id_parts(center)))  # accept both percent-encoded and plain-text IRIs
        elif center.startswith(("http://", "https://")):
            iri = center
        else:
            iri = str(species_iri(center))
        if not kg.has(URIRef(iri)):
            raise HTTPException(404, "unknown node")
        parts = id_parts(iri)
        if parts and parts[0] in INDIVIDUAL_KINDS:
            iri = kg.ds.value(URIRef(iri), TG.ofSpecies)
            if iri is None:
                raise HTTPException(404, "unknown species")
        return kg.neighborhood(iri, depth=1 if depth < 2 else 2, max_nodes=300)

    @app.post("/api/sparql")
    def sparql(body: SparqlBody):
        kg = srv.require_kg()
        return execute(kg.ds, body.query, srv.sparql_timeout, SPARQL_ROWS)

    @app.post("/api/ask")
    def ask(body: AskBody):
        return srv.ask(body)

    @app.get("/api")
    def api_root():
        raise HTTPException(404, "Not Found")

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    def api_not_found(rest: str):
        return JSONResponse({"detail": "Not Found"}, status_code=404)

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        index = srv.web / "index.html"
        if not index.exists():
            return JSONResponse({"detail": "frontend not built (run make web)"}, status_code=404)
        target = (srv.web / full_path).resolve()
        if full_path and target.is_file() and target.is_relative_to(srv.web.resolve()):
            return FileResponse(target)
        return FileResponse(index)

    return app


app = create_app()
