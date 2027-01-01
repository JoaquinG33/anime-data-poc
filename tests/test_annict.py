"""Synthetic answers only: Annict needs a token and its data must not be published."""

import json

import httpx
import pytest

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.providers.annict import AnnictProvider, Paused


def work(sid, **extra):
    base = {"annictId": sid, "title": "架空の物語 第2期", "titleKana": "かくうのものがたり", "titleRo": "", "titleEn": None,
            "media": "TV", "seasonYear": 2024, "seasonName": "SPRING", "episodesCount": 12, "noEpisodes": False,
            "malAnimeId": "99", "syobocalTid": 77, "programs": {"nodes": []},
            "seriesList": {"nodes": [{"annictId": 5, "name": "架空"}]}}
    return {**base, **extra}


def client(tmp_path, pages, seen=None):
    """The first answer is the list of newest works; the rest, one per range of ids."""
    seen = [] if seen is None else seen

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=pages[min(len(seen), len(pages)) - 1])

    return HttpClient(tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None)


def page(works, more=False):
    return {"data": {"searchWorks": {"pageInfo": {"hasNextPage": more}, "nodes": works}}}


def newest(sid):
    return {"data": {"searchWorks": {"nodes": [{"annictId": sid}]}}}


def test_without_token_nothing_is_requested(tmp_path, monkeypatch):
    monkeypatch.delenv("ANNICT_TOKEN", raising=False)
    seen = []
    with pytest.raises(FetchError, match="ANNICT_TOKEN"):
        list(AnnictProvider().fetch(client(tmp_path, [page([])], seen), tmp_path))
    assert not seen


def test_ranges_of_ids_are_read_and_the_token_never_reaches_the_disk(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNICT_TOKEN", "top-secret")
    seen = []
    http = client(tmp_path, [newest(60), page([work(2), work(1)]), page([work(60)])], seen)
    records = list(AnnictProvider().fetch(http, tmp_path))
    assert [r.source_id for r in records] == ["1", "2", "60"]
    assert [json.loads(r.content)["variables"].get("ids") for r in seen] == [None, list(range(1, 51)), list(range(51, 101))]
    assert all(b"top-secret" not in p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())


def test_graphql_errors_are_raised_and_not_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNICT_TOKEN", "x")
    http = client(tmp_path, [{"errors": [{"message": "bad"}]}], [])
    with pytest.raises(FetchError, match="rejected"):
        list(AnnictProvider().fetch(http, tmp_path))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


@pytest.mark.parametrize("answer", [page([work(1)], more=True), page([work(1), None]), page([work(1), work(1)]),
                                    page([work(51)])])
def test_an_incomplete_range_stops_the_copy(tmp_path, monkeypatch, answer):
    monkeypatch.setenv("ANNICT_TOKEN", "x")
    with pytest.raises(FetchError, match="incomplete"):
        list(AnnictProvider().fetch(client(tmp_path, [newest(1), answer]), tmp_path))


def test_a_quarter_is_not_turned_into_a_date():
    record = AnnictProvider().parse_work(work(1), "now")
    start = record.first("start_date")
    assert (start.value, start.qualifier) == ("2024", "year")
    assert record.values("external_id") == ["99", "77"] and record.values("relation") == ["5"]


def test_premiere_uses_the_japanese_day():
    record = AnnictProvider().parse_work(work(1, programs={"nodes": [{"startedAt": "2024-04-06T15:30:00Z"}]}), "now")
    assert record.first("start_date").value == "2024-04-07"


def test_a_rerun_is_not_taken_as_the_premiere():
    rerun = {"nodes": [{"startedAt": "2024-04-06T15:30:00Z", "rebroadcast": False}]}
    for extra in ({"seasonYear": 2005}, {"seasonYear": None, "seasonName": None}, {"seasonYear": 2024, "seasonName": "AUTUMN"}):
        dates = [a for a in AnnictProvider().parse_work(work(1, programs=rerun, **extra), "now").attributes if a.name == "start_date"]
        assert all(a.qualifier == "year" for a in dates)
    flagged = {"nodes": [{"startedAt": "2024-04-06T15:30:00Z", "rebroadcast": True}]}
    assert AnnictProvider().parse_work(work(1, programs=flagged), "now").first("start_date").qualifier == "year"


def test_a_copy_split_into_sessions_continues_where_it_stopped(tmp_path, monkeypatch):
    monkeypatch.setenv("ANNICT_TOKEN", "x")
    pages, seen = [newest(51), page([work(1)]), page([work(51)])], []
    with pytest.raises(Paused, match="1 works"):
        list(AnnictProvider(pages=2).fetch(client(tmp_path, pages, seen), tmp_path))
    records = list(AnnictProvider(pages=2).fetch(client(tmp_path, pages, seen), tmp_path))
    assert len(seen) == 3 and [r.source_id for r in records] == ["1", "51"]  # nothing asked twice
