import json
import re
import socket
from pathlib import Path
from urllib.parse import quote, urlsplit

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Network access attempted during fixture tests")
    monkeypatch.setattr(socket.socket, "connect", blocked)


@pytest.fixture
def raw():
    return FIXTURES / "raw"


@pytest.fixture
def taicol():
    def get(url, params):
        parts = urlsplit(url)
        assert parts.netloc == "api.taicol.tw"
        endpoint = parts.path.removeprefix("/v2/")
        key, value = next(iter(params.items()))
        if endpoint == "nameMatch":
            filename = "namematch_" + re.sub(r"[^a-zA-Z0-9]", "_", value.replace("×", "__"))
        elif key == "taxon_id":
            filename = {"higherTaxa": "higher_", "taxon": "taxon_"}[endpoint] + value
        else:
            assert endpoint == "taxon"
            filename = key + "_" + quote(value, safe="").replace("%", "_")
        # The common-name recording includes the full detail and lineage for this taxon.
        if key == "taxon_id" and value == "t0040269":
            row = get("https://api.taicol.tw/v2/taxon", {"common_name": "麵包樹"})["data"][0]
            assert row["taxon_id"] == value
            return {"data": [row] if endpoint == "taxon" else row["higher_taxa"]}
        return json.loads((FIXTURES / "taicol" / (filename + ".json")).read_bytes())
    return get
