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

from treegraph import oxstore
from treegraph.graphrag import NAMESPACES, PREFIXES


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
            names, found = oxstore.query(graph, query, PREFIXES, limit + 1)
            if names == ["ask"]:
                rows = [{"ask": found[0]["ask"].toPython()}]
            else:
                rows = [{k: str(row[k]) if row[k] is not None else None for k in names} for row in found]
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
