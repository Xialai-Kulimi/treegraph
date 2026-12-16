import json

import pandas as pd

from ..http import http
from ..paths import RAW, ARTIFACTS, write_bytes, write_json

FIELDS = ["TreeID", "Dist", "Region", "TreeType", "Diameter", "TreeHeight", "TWD97X", "TWD97Y"]
URL = "https://tppkl.blob.core.windows.net/blobfs/TaipeiTree.csv"


def load_taipei_trees(raw=RAW) -> pd.DataFrame:
    path = raw / "TaipeiTree.csv"
    if not path.exists():
        write_bytes(path, http.get(URL))
    return pd.read_csv(path, encoding="utf-8-sig", usecols=FIELDS)[FIELDS]


if __name__ == "__main__":
    write_json(ARTIFACTS / "taipei.json", json.loads(load_taipei_trees().to_json(orient="records")))
