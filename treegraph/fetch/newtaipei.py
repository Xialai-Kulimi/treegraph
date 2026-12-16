import json

import pandas as pd

from ..paths import RAW, ARTIFACTS, write_bytes, write_json
from ..http import http

META = "https://data.gov.tw/api/v2/rest/dataset/125339"


def load_newtaipei_trees(raw=RAW) -> pd.DataFrame:
    meta = raw / "newtaipei_meta.json"
    if not meta.exists():
        write_bytes(meta, http.get(META))
    distributions = json.loads(meta.read_bytes())["result"]["distribution"]
    resource = next(d for d in distributions
                    if any(f["name"] == "tree_1" for f in d.get("resourceField", [])))
    names = {f["name"]: f["description"] for f in resource["resourceField"]}
    path = raw / "NewTaipeiTree.csv"
    if not path.exists():
        write_bytes(path, http.get(resource["resourceDownloadUrl"]))
    wide = pd.read_csv(path, encoding="utf-8-sig", na_values=[" "])
    counts = wide.melt(id_vars=["town_na", "site", "road_na"],
                       value_vars=wide.filter(regex=r"^tree_\d+$").columns,
                       var_name="species_name", value_name="count")
    counts["count"] = pd.to_numeric(counts["count"])
    counts = counts.loc[counts["count"] > 0].copy()
    counts["count"] = counts["count"].astype(int)
    counts["species_name"] = counts["species_name"].map(names.__getitem__)
    return counts.reset_index(drop=True)


if __name__ == "__main__":
    write_json(ARTIFACTS / "newtaipei.json", json.loads(load_newtaipei_trees().to_json(orient="records")))
