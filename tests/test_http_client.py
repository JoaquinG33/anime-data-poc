import httpx
import pytest

from anime_poc.config import USER_AGENT
from anime_poc.http_client import FetchError, HttpClient, NotFound, mediawiki_ok


def make(tmp_path, handler, **kw):
    sleeps = []
    client = HttpClient(tmp_path, transport=httpx.MockTransport(handler), sleep=sleeps.append,
                        clock=lambda: 0.0, **kw)
    return client, sleeps


def test_second_fetch_comes_from_cache(tmp_path):
    client, _ = make(tmp_path, lambda r: httpx.Response(200, json={"ok": 1}))
    assert client.fetch_json("https://x.test/a") == client.fetch_json("https://x.test/a") == {"ok": 1}
    assert client.network_requests == 1


def test_expired_cache_is_refetched(tmp_path):
    client, _ = make(tmp_path, lambda r: httpx.Response(200, content=b"1"))
    client.fetch("https://x.test/a", ttl=0)
    client.fetch("https://x.test/a", ttl=0)
    assert client.network_requests == 2


def test_zero_ttl_expires_even_when_file_clock_runs_ahead(tmp_path, monkeypatch):
    client, _ = make(tmp_path, lambda r: httpx.Response(200, json={"ok": True}))
    with client:
        client.fetch("https://x.test/a")
        client.post_json("https://x.test/b", "{}", headers={})
        monkeypatch.setattr("anime_poc.http_client.time.time", lambda: 1.0)
        client.fetch("https://x.test/a", ttl=0)
        client.post_json("https://x.test/b", "{}", headers={}, ttl=0)
        assert client.network_requests == 4


def test_429_honours_retry_after(tmp_path):
    answers = iter([httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, content=b"ok")])
    client, sleeps = make(tmp_path, lambda r: next(answers), min_interval=0)
    assert client.fetch("https://x.test/a") == b"ok"
    assert sleeps == [7.0]


def test_gives_up_and_never_caches_errors(tmp_path):
    client, _ = make(tmp_path, lambda r: httpx.Response(503), max_retries=2)
    with pytest.raises(FetchError):
        client.fetch("https://x.test/a")
    assert client.network_requests == 3
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_404_and_400_are_not_retried(tmp_path):
    client, _ = make(tmp_path, lambda r: httpx.Response(404 if r.url.path == "/no" else 400))
    with pytest.raises(NotFound):
        client.fetch("https://x.test/no")
    with pytest.raises(FetchError):
        client.fetch("https://x.test/bad")
    assert client.network_requests == 2


def test_requests_are_paced(tmp_path):
    client, sleeps = make(tmp_path, lambda r: httpx.Response(200, content=b"x"), min_interval=0.5)
    client.fetch("https://x.test/a")
    client.fetch("https://x.test/b")
    assert sleeps == [0.5]


def test_user_agent_has_contact_url_and_no_email(tmp_path):
    seen = []
    client, _ = make(tmp_path, lambda r: seen.append(r.headers["User-Agent"]) or httpx.Response(200))
    client.fetch("https://x.test/a")
    assert seen == [USER_AGENT]
    assert "https://" in USER_AGENT and "@" not in USER_AGENT


def test_an_error_sent_with_status_200_is_retried_and_never_cached(tmp_path):
    answers = [httpx.Response(200, json={"error": {"code": "maxlag"}}, headers={"Retry-After": "5"}),
               httpx.Response(200, json={"ok": 1})]
    waits = []
    http = HttpClient(tmp_path, min_interval=0, transport=httpx.MockTransport(lambda r: answers.pop(0)),
                      sleep=waits.append)
    assert http.fetch_json("https://x.test/", valid=mediawiki_ok) == {"ok": 1}
    assert waits == [5.0]
    assert http.fetch_json("https://x.test/", valid=mediawiki_ok) == {"ok": 1}  # from the cache
