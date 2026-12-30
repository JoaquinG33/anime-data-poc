"""Synthetic answers only: Annict needs a token and its data must not be published."""

import json

import httpx
import pytest

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.providers.annict import AnnictProvider


def work(sid, **extra):
    base = {"annictId": sid, "title": "架空の物語 第2期", "titleKana": "かくうのものがたり", "titleRo": "", "titleEn": None,
            "media": "TV", "seasonYear": 2024, "seasonName": "SPRING", "episodesCount": 12, "noEpisodes": False,
            "malAnimeId": "99", "syobocalTid": 77, "programs": {"nodes": []},
            "seriesList": {"nodes": [{"annictId": 5, "name": "架空"}]}}
    return {**base, **extra}


def client(tmp_path, pages, seen=None):
    def handler(request):
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, json=pages[min(len(seen or [0]) - 1, len(pages) - 1)])

    return HttpClient(tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)


def page(works, cursor=None):
    return {"data": {"searchWorks": {"pageInfo": {"hasNextPage": bool(cursor), "endCursor": cursor}, "nodes": works}}}


def test_without_token_nothing_is_requested(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNICT_TOKEN", raising=False)
    seen = []
    with pytest.raises(FetchError, match="ANNICT_TOKEN"):
        list(AnnictProvider().fetch(client(tmp_path, [page([])], seen), tmp_path))
    assert not seen


def test_pages_are_followed_and_the_token_never_reaches_the_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNICT_TOKEN", "top-secret")
    seen = []
    http = client(tmp_path, [page([work(1)], "c1"), page([work(2)])], seen)
    records = list(AnnictProvider().fetch(http, tmp_path))
    assert [r.source_id for r in records] == ["1", "2"]
    assert json.loads(seen[1].content)["variables"]["after"] == "c1"
    assert all(b"top-secret" not in p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())


def test_graphql_errors_are_raised_and_not_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNICT_TOKEN", "x")
    http = client(tmp_path, [{"errors": [{"message": "bad"}]}], [])
    with pytest.raises(FetchError, match="rejected"):
        list(AnnictProvider().fetch(http, tmp_path))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


def test_a_quarter_is_not_turned_into_a_date():
    record = AnnictProvider().parse_work(work(1), "now")
    start = record.first("start_date")
    assert (start.value, start.qualifier) == ("2024", "year")
    assert record.values("external_id") == ["99", "77"] and record.values("relation") == ["5"]


def test_premiere_uses_the_japanese_day():
    record = AnnictProvider().parse_work(work(1, programs={"nodes": [{"startedAt": "2024-04-06T15:30:00Z"}]}), "now")
    assert record.first("start_date").value == "2024-04-07"
