"""`uv run python -m server` — same as `uvicorn server.app:app --host 127.0.0.1 --port 8650`."""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run("server.app:app", host=os.getenv("TREEGRAPH_HOST", "127.0.0.1"),
                port=int(os.getenv("TREEGRAPH_PORT", "8650")))
