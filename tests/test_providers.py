"""Adapters against small synthetic payloads that mirror the real formats."""

from anime_poc.models import BROADCAST, SEASON, WORK
from anime_poc.providers import PROVIDERS
from anime_poc.providers.madb import MadbProvider
from anime_poc.providers.tvmaze import TvmazeProvider, is_anime
from anime_poc.providers.wikidata import WikidataProvider

W = "http://www.wikidata.org/entity/"


def test_madb_production():
    row = {
        "@id": "https://mediaarts-db.artmuseums.go.jp/id/C1", "schema:identifier": "C1",
        "schema:name": ["架空アニメ", {"@value": "カクウアニメ", "@language": "ja-hrkt"}],
        "schema:startDate": "2001-04-08", "schema:endDate": "2001-09",
        "schema:productionCompany": "[アニメーション制作]スタジオA ／ [製作]委員会",
        "schema:isPartOf": {"@id": "https://mediaarts-db.artmuseums.go.jp/id/C9"},
    }
    r = MadbProvider().parse_production(row, "tv", "1.2.23", "now")
    assert r.values("title_ja") == ["架空アニメ"]
    assert r.values("title_kana") == ["カクウアニメ"]
    assert r.values("studio") == ["スタジオA"]  # the production committee is not a studio
    assert r.first("end_date").qualifier == "month"
    assert r.first("relation").value == "C9"
    assert not r.values("synopsis") and not r.values("episode_count")
    assert {a.license_id for a in r.attributes} == {"madb-terms-2024"}


def test_madb_broadcasts_are_grouped_and_marked_as_derived():
    def row(day, title):
        return {"@id": "u", "schema:name": title, "schema:datePublished": day, "schema:publisher": "MX"}

    rows = [row("2021-01-01", "架空【新】＃１"), row("2021-01-08", "架空 ＃２"), row("2021-01-15", "架空"),
            row("2021-01-15", "一度きりの題名"), row("2019-01-01", "架空")]
    records = list(MadbProvider().parse_broadcasts(rows, "v", "now"))
    assert len(records) == 1
    assert records[0].level == BROADCAST
    start = records[0].first("start_date")
    assert (start.value, start.qualifier, start.derived) == ("2021-01-01", "first_observed", True)


def test_tvmaze_show():
    show = {
        "id": 7, "url": "https://www.tvmaze.com/shows/7/x", "name": "Fictional", "language": "Japanese",
        "type": "Animation", "genres": ["Action", "Anime"], "status": "Ended", "premiered": "2013-04-07",
        "ended": None, "network": {"name": "NHK"}, "externals": {"thetvdb": 5, "imdb": None},
        "summary": "<p>A &amp; B</p>",
        "_embedded": {
            "akas": [{"name": "架空", "country": {"code": "JP"}}, {"name": "Kakuu", "country": None},
                     {"name": "Fictif", "country": {"code": "FR"}}],
            "seasons": [{"episodeOrder": 12}, {"episodeOrder": None}],
        },
    }
    r = TvmazeProvider().parse_show(show, "now")
    assert r.values("title_ja") == ["架空"]
    assert r.values("title_romaji") == ["Kakuu"]
    assert r.values("title_alt") == ["Fictif"]
    assert r.values("synopsis") == ["A & B"]
    assert r.values("genre") == ["Action"]
    assert not r.values("end_date")
    assert r.values("season_count") == ["2"]
    assert not r.values("episode_count")  # one season has no count: do not guess
    assert [(a.qualifier, a.value) for a in r.attributes if a.name == "external_id"] == [("tvdb_series", "5")]


def test_tvmaze_anime_filter():
    assert is_anime({"genres": ["Anime"], "type": "Animation", "language": "Chinese"})
    assert is_anime({"genres": [], "type": "Animation", "language": "Japanese"})
    assert not is_anime({"genres": ["Drama"], "type": "Scripted", "language": "Japanese"})


def test_wikidata_item():
    data = {
        "class": [(W + "Q63952888", None, None)],
        "all_classes": [(W + "Q63952888", None, None), (W + "Q8274", None, None)],
        "label:ja": [("架空", "ja", None)], "label:en": [("Fictional", "en", None)],
        "date:P580": [("2013-01-01T00:00:00Z", None, "9")],
        "date:P577": [("2010-05-05T00:00:00Z", None, "11")],
        "entity:P272": [("マッドハウス", "ja", W + "Q1"), ("Madhouse", "en", W + "Q1")],
        "id:P8600": [("7", None, None)],
        "relation:P156": [(W + "Q99", None, None)],
        "count:P1113": [("24", None, None)],
    }
    r = WikidataProvider().parse_item("Q5", data, "now")
    assert (r.level, r.format) == (WORK, "tv")
    start = r.first("start_date")
    assert (start.value, start.qualifier, start.source_field) == ("2013", "year", "P580")
    assert r.values("note_flag") == ["hybrid_item"]
    assert r.first("external_id").qualifier == "tvmaze"
    assert r.first("relation").qualifier == "followed_by"
    assert r.values("episode_count") == ["24"]


def test_wikidata_season_class_wins_over_series():
    data = {"class": [(W + "Q63952888", None, None), (W + "Q100269041", None, None)]}
    assert WikidataProvider().parse_item("Q5", data, "now").level == SEASON


def test_every_provider_declares_a_registered_licence():
    from anime_poc.licensing import LICENSES
    assert all(p.license_id in LICENSES and p.min_interval > 0 for p in PROVIDERS.values())


def test_wikidata_halves_a_stalled_batch(tmp_path):
    import httpx

    from anime_poc.http_client import HttpClient
    from anime_poc.providers.wikidata import labels_query

    def handler(request):
        n = request.content.count(b"wd%3AQ")
        if n > 60:
            raise httpx.ReadTimeout("stalled")
        return httpx.Response(200, json={"results": {"bindings": [{"n": n}]}})

    http = HttpClient(tmp_path, transport=httpx.MockTransport(handler), min_interval=0, sleep=lambda s: None)
    rows = WikidataProvider()._query_items(http, labels_query, [f"Q{i}" for i in range(200)])
    assert [r["n"] for r in rows] == [50, 50, 50, 50]
