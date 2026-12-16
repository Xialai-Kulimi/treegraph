import re
import unicodedata
from collections import Counter
from functools import lru_cache
from typing import TypedDict

from opencc import OpenCC

from .fetch.campus import load_campus_plants
from .fetch.forestry import load_forestry_native
from .fetch.newtaipei import load_newtaipei_trees
from .fetch.taipei import load_taipei_trees
from .paths import ARTIFACTS, RAW, write_json

TRADITIONAL = OpenCC("s2twp")
CULTIVAR = re.compile(r"""\bcv\.\s*|['‘“"](?:[^'’”"]+)['’”"]""", re.I)
INFRA = re.compile(r"\b(var|subsp|ssp|f)\.\s*([a-z][a-z-]+)")


class Candidate(TypedDict):
    zh: str
    sci: str | None
    sources: list[str]
    counts: dict[str, int]


@lru_cache(maxsize=4096)
def normalize_zh(name: str) -> str:
    # No OpenCC here: s2tw rewrites valid Traditional names (石栗 -> 石慄, 朴樹 -> 樸樹).
    value = (name or "").replace("台", "臺")
    return "".join(c for c in value if not c.isspace() and not unicodedata.category(c).startswith("P"))


def normalize_sci(name: str) -> str:
    value = CULTIVAR.split(name or "", maxsplit=1)[0].replace("ᵡ", "×")
    value = " ".join(value.split())
    value = re.sub(r"(?<=\s)[xX](?=\s)", "×", value)
    base = re.match(r"(?:×\s*)?[A-Za-zÀ-ÿ-]+(?:\s+(?:×\s*)?[a-zà-ÿ-]+)?", value)
    if not base:
        return ""
    parts = [base.group()]
    for rank, epithet in INFRA.findall(value[base.end():]):
        parts.append(f"{rank}. {epithet}")
    return " ".join(parts)


def core_species_candidates(raw=RAW) -> list[Candidate]:
    # Keep source spellings and conflicting scientific identifications until resolution.
    counts = {}
    taipei = load_taipei_trees(raw)["TreeType"].dropna().value_counts()
    newtaipei = load_newtaipei_trees(raw).groupby("species_name")["count"].sum()
    for source, series in (("taipei", taipei), ("newtaipei", newtaipei)):
        for zh, n in series.items():
            counts.setdefault((zh, None), Counter())[source] += int(n)
    for source, rows, label in (("forestry", load_forestry_native(raw), "common_name"),
                                ("campus", load_campus_plants(raw), "title")):
        for row in rows:
            counts.setdefault((row[label], row["scientific_name"] or None), Counter())[source] += 1

    totals = {}
    for (zh, _), by_source in counts.items():
        totals.setdefault(normalize_zh(zh), Counter()).update(by_source)
    candidates = []
    for (zh, sci), by_source in counts.items():
        total = totals[normalize_zh(zh)]
        if normalize_zh(zh) and (total["taipei"] >= 10 or total.keys() - {"taipei"}):
            candidates.append(Candidate(zh=zh, sci=sci, sources=list(by_source), counts=dict(by_source)))
    return candidates


if __name__ == "__main__":
    write_json(ARTIFACTS / "candidates.json", core_species_candidates())
