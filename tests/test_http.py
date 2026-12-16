import httpx

from treegraph.http import CachedHTTP, HostLimiter, USER_AGENT


def test_cache_and_host_budget(tmp_path):
    calls = []
    now = [0]
    def advance(delay):
        now[0] += delay
    def request(url, headers, **kwargs):
        calls.append((url.host, now[0]))
        assert headers["User-Agent"] == USER_AGENT
        return httpx.Response(200, json={"ok": True}, request=httpx.Request("GET", url))
    client = CachedHTTP(tmp_path, HostLimiter(lambda: now[0], advance), request)
    for url in ["https://a.test/1", "https://a.test/1", "https://b.test/2", "https://a.test/2"]:
        assert client.json(url) == {"ok": True}
    assert calls == [("a.test", 0), ("b.test", 0), ("a.test", 1)]
    assert CachedHTTP(tmp_path).json("https://a.test/2") == {"ok": True}
