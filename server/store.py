"""Read a snapshot of JSON artifacts at application startup."""
import json
import threading
from pathlib import Path

# Empty-but-valid shapes for artifacts that do not exist (yet).
DEFAULTS = {
    "kg_stats.json": lambda: {},
    "eda.json": lambda: dict(sources=[], missing_rates={}, top_species=[], species_per_district={},
                             cleaning_steps=[], coverage={}),
    "merges.json": lambda: [],
    "unresolved.json": lambda: [],
    "species.json": lambda: [],
    "ontology.json": lambda: dict(classes=[], object_properties=[], data_properties=[], rules=[], alignments=[],
                                  field_mapping=[], sources=[], counts={}),
    "extractions.json": lambda: dict(results={}, errors={}),
    "reasoning.json": lambda: dict(new_triples=0, examples=[],
                                   shacl=dict(conforms=None, violation_count=0, violations=[]), issues=[]),
    "graphml.json": lambda: dict(communities=[], communities_with_taxonomy=[],
                                 family_purity=dict(without_taxonomy=None, with_taxonomy=None),
                                 cross_family_groups=[], similar={},
                                 link_prediction=dict(hits_at_10=None, mrr=None), insights=[], limitations=[]),
    "comparison.json": lambda: dict(questions=[], summary=dict(rag_correct=None, graphrag_correct=None,
                                                               rag_faithfulness=None, graphrag_faithfulness=None)),
    "rag_chunks.json": lambda: [],
}


class Artifacts:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._files: dict = {}
        self._derived: dict = {}
        self._lock = threading.RLock()

    def load(self):
        with self._lock:
            self._derived.clear()
            for name, default in DEFAULTS.items():
                try:
                    self._files[name] = json.loads((self.root / name).read_bytes())
                except FileNotFoundError:
                    self._files[name] = default()

    def get(self, name):
        return self._files[name]

    def derived(self, key, fn):
        with self._lock:
            if key not in self._derived:
                self._derived[key] = fn()
            return self._derived[key]
