import csv
import os
import re

from ..http import http
from ..paths import RAW, write_bytes, write_json


def load_campus_plants(raw=RAW) -> list[dict]:
    path = raw / "private/campus_plants_site.csv"
    if not path.exists():
        url = os.environ.get("TREEGRAPH_CAMPUS_CSV_URL")
        if not url:
            raise FileNotFoundError(f"Provide the exported CSV at {path} or set TREEGRAPH_CAMPUS_CSV_URL")
        write_bytes(path, http.get(url))
    fields = dict(title="名稱", scientific_name="學名", aliases="別名", features="特徵",
                  notes="補充說明", planting_sites="種植地點", zone="區域分類",
                  image_url="圖片網址", page_url="page_url")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = [{key: row[col].strip() for key, col in fields.items()} for row in csv.DictReader(stream)]
    for row in rows:
        row["aliases"] = [s.strip() for s in re.split("[，、,]", row["aliases"]) if s.strip()]
        # Sites are separated by full-width commas; 、 joins parts of one site ("大草坪東、西側").
        row["planting_sites"] = [s.strip() for s in re.split("[，,]", row["planting_sites"]) if s.strip()]
    return rows


if __name__ == "__main__":
    write_json(RAW / "private/campus_normalized.json", load_campus_plants())


def load_scene_annotations(raw=None) -> list[dict]:
    """Team annotations of the eight iStaging panoramas (S01–S08); empty when the file is absent."""
    import csv
    from pathlib import Path
    path = Path(raw or RAW) / "istaging_annotations.csv"
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))
