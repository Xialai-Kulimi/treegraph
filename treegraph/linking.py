"""Entity linking from free questions to KG IRIs, plus the shared lazily loaded KG dataset."""
import re
import threading
import unicodedata

from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import RDF, RDFS, SKOS

from .clean import normalize_sci, normalize_zh
from .ontology import TG
from .paths import ARTIFACTS

# Most specific first: the first class an IRI carries decides its reported type.
ENTITY_TYPES = [TG.InfraspecificTaxon, TG.Cultivar, TG.Species, TG.Genus, TG.Family, TG.Order,
                TG.CampusZone, TG.Campus, TG.Park, TG.District, TG.City, TG.Country,
                TG.FlowerColor, TG.LeafType, TG.LeafArrangement, TG.FruitType, TG.LeafHabit, TG.GrowthForm,
                TG.OriginStatus, TG.Use, TG.Month, TG.ConservationStatus]
# Controlled values that the ontology models as subclasses (tg:Native, tg:Tree, tg:Evergreen …).
VALUE_KINDS = {TG.OriginStatus, TG.GrowthForm, TG.LeafHabit}
LABEL_PROPERTIES = (RDFS.label, SKOS.altLabel, TG.synonym, TG.scientificName)
CJK = re.compile(r"[㐀-鿿]")

_LOCK = threading.Lock()
_STATE: dict = {}


def load_kg(path=None) -> Dataset:
    ds = Dataset(default_union=True)
    path = path or ARTIFACTS / "kg.trig"
    ds.parse(path, format="trig")
    ds._tg_path = path  # lets oxstore bulk-load the same file instead of re-serializing
    return ds


def use_kg(ds: Dataset | None) -> None:
    """Install (or with ``None`` drop) the dataset used by linking and GraphRAG."""
    with _LOCK:
        _STATE.clear()
        if ds is not None:
            _STATE["kg"] = ds


def get_kg() -> Dataset:
    with _LOCK:
        if "kg" not in _STATE:
            _STATE["kg"] = load_kg()
        return _STATE["kg"]


def label_of(g, term) -> str:
    if isinstance(term, Literal):
        return str(term)
    fallback = None
    for value in g.objects(term, RDFS.label):
        if isinstance(value, Literal) and value.language == "zh-Hant":
            return str(value)
        fallback = fallback or str(value)
    if fallback:
        return fallback
    text = str(term)
    from urllib.parse import unquote
    return unquote(text.rsplit("/", 1)[-1].rsplit("#", 1)[-1])


def _latin_keys(label):
    plain = " ".join(label.replace("ᵡ", "×").split()).lower()
    keys = {plain}
    sci = normalize_sci(label).lower()
    if " " in sci:
        keys.add(sci)
    return {k for k in keys if len(k) >= 3}


def build_index(g) -> dict:
    types = {}
    for cls in ENTITY_TYPES:
        members = set(g.subjects(RDF.type, cls))
        if cls in VALUE_KINDS:
            members |= {s for s in g.subjects(RDFS.subClassOf, cls) if isinstance(s, URIRef)}
        for s in members:
            if isinstance(s, URIRef):
                types.setdefault(s, cls.removeprefix(str(TG)))
    zh, latin = {}, {}
    for s, kind in types.items():
        entry = dict(iri=str(s), label=label_of(g, s), type=kind)
        for prop in LABEL_PROPERTIES:
            for value in g.objects(s, prop):
                text = str(value)
                if CJK.search(text):
                    key = normalize_zh(text)
                    if len(key) >= 2:
                        zh.setdefault(key, {})[entry["iri"]] = entry
                else:
                    for key in _latin_keys(text):
                        latin.setdefault(key, {})[entry["iri"]] = entry
    patterns = {key: re.compile(r"(?<![a-z])" + re.escape(key).replace(r"\ ", r"\s+") + r"(?![a-z])")
                for key in latin}
    return dict(zh=zh, latin=latin, patterns=patterns, max_zh=max(map(len, zh), default=0))


def get_index() -> dict:
    ds = get_kg()
    with _LOCK:
        if "index" not in _STATE:
            _STATE["index"] = build_index(ds)
        return _STATE["index"]


def _normalized_with_map(question):
    chars, positions = [], []
    for i, ch in enumerate(question):
        if ch.isspace() or unicodedata.category(ch).startswith("P"):
            continue
        chars.append("臺" if ch == "台" else ch)
        positions.append(i)
    return "".join(chars), positions


def link_entities(question: str, *, index: dict | None = None) -> list[dict]:
    index = index or get_index()
    candidates = []
    norm, positions = _normalized_with_map(question)
    for i in range(len(norm)):
        for j in range(i + 2, min(len(norm), i + index["max_zh"]) + 1):
            entries = index["zh"].get(norm[i:j])
            if entries:
                candidates.append((positions[i], positions[j - 1] + 1, entries))
    lowered = re.sub(r"(?<=\s)[xX](?=\s)", "×", question.replace("ᵡ", "×")).lower()
    words = set(re.findall(r"[a-z×]+", lowered))
    for key, entries in index["latin"].items():
        if key.split()[0] not in words:
            continue
        for match in index["patterns"][key].finditer(lowered):
            candidates.append((match.start(), match.end(), entries))
    taken, result, seen = [], [], set()
    for start, end, entries in sorted(candidates, key=lambda c: (-(c[1] - c[0]), c[0])):
        if any(start < e and s < end for s, e in taken):
            continue
        taken.append((start, end))
        result.append((start, [dict(e, matched_text=question[start:end]) for e in entries.values()]))
    out = []
    for _, entries in sorted(result, key=lambda r: r[0]):
        for entry in sorted(entries, key=lambda e: (ENTITY_ORDER.get(e["type"], 99), e["iri"])):
            if entry["iri"] not in seen:
                seen.add(entry["iri"])
                out.append(entry)
    return out


ENTITY_ORDER = {cls.removeprefix(str(TG)): i for i, cls in enumerate(ENTITY_TYPES)}
