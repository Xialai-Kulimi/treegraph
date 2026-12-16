"""URL-keyed disk cache. Only cache misses consume a host's request budget."""
import hashlib
import json
import time
from threading import Lock

import httpx

from .paths import CACHE, write_bytes

USER_AGENT = "treegraph-course-project/0.1"


class HostLimiter:
    def __init__(self, clock=time.monotonic, sleep=time.sleep):
        self.clock, self.sleep = clock, sleep
        self.last = {}
        self.lock = Lock()

    def __call__(self, host):
        with self.lock:
            delay = self.last.get(host, float("-inf")) + 1 - self.clock()
            if delay > 0:
                self.sleep(delay)
            self.last[host] = self.clock()


class CachedHTTP:
    def __init__(self, cache=CACHE, limiter=None, request=httpx.get):
        self.cache = cache
        self.limiter = HostLimiter() if limiter is None else limiter
        self.request = request

    def get(self, url, params=None, headers=None) -> bytes:
        url = httpx.URL(url).copy_merge_params(sorted((params or {}).items()))
        path = self.cache / hashlib.sha256(str(url).encode()).hexdigest()
        if path.exists():
            return path.read_bytes()
        for attempt in range(5):
            self.limiter(url.host)
            response = self.request(url, headers={"User-Agent": USER_AGENT, **(headers or {})},
                                    timeout=60, follow_redirects=True)
            if response.status_code not in (429, 502, 503) or attempt == 4:
                break
            wait = response.headers.get("Retry-After", "")
            self.limiter.sleep(min(float(wait) if wait.isdigit() else 5 * 2 ** attempt, 60))
        response.raise_for_status()
        write_bytes(path, response.content)
        return response.content

    def json(self, url, params=None, headers=None):
        return json.loads(self.get(url, params, headers))


http = CachedHTTP()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Fetch a URL into the project HTTP cache")
    parser.add_argument("url", nargs="?", default="https://data.gov.tw/api/v2/rest/dataset/125339")
    http.get(parser.parse_args().url)
