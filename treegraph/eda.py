import json
from datetime import datetime, timezone

import pandas as pd

from .clean import normalize_sci, normalize_zh
from .fetch.campus import load_campus_plants
from .fetch.forestry import load_forestry_native
from .fetch.newtaipei import load_newtaipei_trees
from .fetch.taipei import load_taipei_trees
from .paths import ARTIFACTS, RAW, write_json


def eda_stats(raw=RAW) -> dict:
    taipei = load_taipei_trees(raw)
    newtaipei = load_newtaipei_trees(raw)
    forestry = pd.DataFrame(load_forestry_native(raw))
    campus = pd.DataFrame(load_campus_plants(raw))
    # Source metadata describes the snapshots before field selection and unpivoting.
    snapshots = (
        ("taipei", "TaipeiTree.csv", "OGDL 1.0"),
        ("newtaipei", "NewTaipeiTree.csv", "OGDL 1.0"),
        ("forestry", "private/nativetree_133.json", "All rights reserved"),
        ("campus", "private/campus_plants_site.csv", "No open license specified"),
    )
    stats = {"sources": [], "missing_rates": {}}
    for name, filename, license_name in snapshots:
        path = raw / filename
        if path.suffix == ".json":
            df = pd.DataFrame(json.loads(path.read_bytes()))
        else:
            df = pd.read_csv(path, encoding="utf-8-sig", na_values=[" "])
        fetched_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
        stats["sources"].append(dict(name=name, rows=len(df), fields=list(df.columns),
                                     license=license_name, fetched_at=fetched_at.isoformat()))
        stats["missing_rates"][name] = df.replace("", None).isna().mean().to_dict()
    labels = taipei["TreeType"].fillna("").map(normalize_zh)
    valid = taipei.assign(species=labels).loc[labels != ""]
    stats["top_species"] = [{"species_name": k, "count": int(n)}
                            for k, n in valid["species"].value_counts().head(20).items()]
    stats["species_per_district"] = valid.groupby("Dist")["species"].nunique().to_dict()
    steps = []
    for step, values, normalize in (
        ("normalize_zh", pd.concat([taipei.TreeType, newtaipei.species_name, forestry.common_name, campus.title]), normalize_zh),
        ("normalize_sci", pd.concat([forestry.scientific_name, campus.scientific_name]), normalize_sci),
    ):
        values = values.dropna()
        cleaned = values.map(normalize)
        changed = values[values != cleaned]
        before = changed.iloc[0] if len(changed) else None
        steps.append(dict(step=step, before_example=before, after_example=normalize(before) if before else None,
                          affected_rows=len(changed)))
    stats["cleaning_steps"] = steps
    return stats


if __name__ == "__main__":
    path = ARTIFACTS / "eda.json"
    previous = json.loads(path.read_bytes()) if path.exists() else {}
    write_json(path, {**previous, **eda_stats()})
