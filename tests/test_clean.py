import pandas as pd
import pytest

from treegraph import clean
from treegraph.eda import eda_stats


@pytest.mark.parametrize("raw,expected", [
    ("Bauhinia ᵡ blakeana", "Bauhinia × blakeana"),
    ("Bauhinia x blakeana", "Bauhinia × blakeana"),
    ("Roystonea regia (H. B. et K.) Cook.", "Roystonea regia"),
    ("Prunus lannesiana var. speciosa cv. Shin-sumizome", "Prunus lannesiana var. speciosa"),
    ("Prunus speciosa ‘Shin-sumizome’", "Prunus speciosa"),
    ("Acer buerferianum Miq. var. formosanum (Hayata) Sasaki", "Acer buerferianum var. formosanum"),
])
def test_normalize_sci_cases(raw, expected):
    assert clean.normalize_sci(raw) == expected


def test_normalize_zh():
    assert clean.normalize_zh(" 台灣欒樹， ") == "臺灣欒樹"


def test_core_candidates_threshold(raw, monkeypatch):
    df = pd.DataFrame({"TreeType": ["甲"] * 9 + ["台灣欒樹"] * 5 + ["臺灣欒樹"] * 5 + ["大王椰子"]})
    monkeypatch.setattr(clean, "load_taipei_trees", lambda raw: df)
    candidates = clean.core_species_candidates(raw)
    assert "甲" not in {c["zh"] for c in candidates}
    assert sum(c["counts"].get("taipei", 0) for c in candidates) == 11
    assert sum(c["counts"].get("newtaipei", 0) for c in candidates if c["zh"] == "茄苳") >= 78


def test_eda_keys(raw):
    stats = eda_stats(raw)
    assert set(stats) == {"sources", "top_species", "species_per_district", "missing_rates", "cleaning_steps"}
    assert stats["sources"][0]["rows"] == 20
    assert stats["sources"][1]["rows"] == 3
    assert "tree_1" in stats["sources"][1]["fields"]
    assert stats["missing_rates"]["newtaipei"]["tree_13"] == 1
    assert sum(r["count"] for r in stats["top_species"]) == 20
    assert all("affected_rows" in s for s in stats["cleaning_steps"])


def test_normalize_zh_keeps_traditional_characters():
    from treegraph.clean import normalize_zh
    assert normalize_zh("石栗") == "石栗"
    assert normalize_zh("朴樹") == "朴樹"
