"""Project-local storage for snapshots, HTTP responses and generated artifacts."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

DATA = Path(__file__).resolve().parents[1] / "data"
RAW, CACHE, ARTIFACTS = (DATA / name for name in ("raw", "cache", "artifacts"))


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            tmp.write(data)
            tmp.flush()
            temp_path.replace(path)
        finally:
            temp_path.unlink(missing_ok=True)


def write_json(path: Path, data) -> None:
    write_bytes(path, (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


if __name__ == "__main__":
    for directory in (RAW, CACHE, ARTIFACTS):
        directory.mkdir(parents=True, exist_ok=True)
