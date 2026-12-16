import json
from urllib.parse import urljoin

from ..http import http
from ..paths import RAW, write_json

BASE = "https://nativetree.forest.gov.tw"
FIELDS = ("common_name", "scientific_name", "growth_name", "flower_phase", "fruit_phase",
          "announcement", "url", "photo")


def load_forestry_native(raw=RAW) -> list[dict]:
    path = raw / "private/nativetree_133.json"
    if not path.exists():
        rows = []
        page = 1
        while True:
            payload = http.json(BASE + "/Ajax/TreeSearch", {"page_index": page},
                                {"X-Requested-With": "XMLHttpRequest"})
            rows.extend(payload["data"])
            if page >= int(payload["page_count"]):
                break
            page += 1
        write_json(path, rows)
    records = []
    for row in json.loads(path.read_bytes()):
        record = {field: row[field] for field in FIELDS}
        for field in ("url", "photo"):
            if record[field]:
                record[field] = urljoin(BASE, record[field])
        records.append(record)
    return records


if __name__ == "__main__":
    write_json(RAW / "private/forestry_normalized.json", load_forestry_native())
