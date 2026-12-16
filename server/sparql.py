"""Read-only SPARQL over the server's in-memory dataset."""
import sys
import threading
import time
from concurrent.futures import Future
from functools import partial
from itertools import islice

from fastapi import HTTPException
from rdflib.plugins.sparql import prepareQuery
from rdflib.plugins.sparql.algebra import traverse
from rdflib.plugins.sparql.parserutils import CompValue

from treegraph.graphrag import NAMESPACES


def _local_only(term, graph):
    if not isinstance(term, CompValue):
        return
    if term.name == "DatasetClause" and len(graph.get_context(term.default or term.named)):
        return
    if term.name in {"ServiceGraphPattern", "DatasetClause"}:
        raise ValueError("Only the loaded local dataset is available")


def execute(graph, query, timeout, limit):
    started = time.monotonic()
    expired = threading.Event()
    future = Future()

    def check_deadline(frame, event, arg):
        # RDFLib evaluates joins and aggregates in Python. Unwind that worker after a 408.
        if expired.is_set():
            raise TimeoutError()

    def work():
        sys.setprofile(check_deadline)
        try:
            prepared = prepareQuery(query, initNs=NAMESPACES)
            if prepared.algebra.name not in {"SelectQuery", "AskQuery"}:
                raise ValueError("Only SELECT and ASK are allowed")
            traverse(prepared.algebra, visitPre=partial(_local_only, graph=graph))
            result = graph.query(prepared)
            if result.type == "ASK":
                names, rows = ["ask"], [{"ask": bool(result.askAnswer)}]
            else:
                names = [str(v) for v in result.vars]
                rows = [{k: str(row[k]) if row[k] is not None else None for k in names}
                        for row in islice(result, limit + 1)]
            future.set_result(dict(vars=names, rows=rows[:limit], truncated=len(rows) > limit,
                                   elapsed_ms=round((time.monotonic() - started) * 1000)))
        except Exception as exc:
            future.set_exception(exc)
        finally:
            sys.setprofile(None)

    threading.Thread(target=work, daemon=True, name="sparql").start()
    try:
        return future.result(timeout=timeout)
    except TimeoutError:
        expired.set()
        raise HTTPException(408, f"timeout after {timeout:g} s")
    except Exception as exc:
        raise HTTPException(400, str(exc))
