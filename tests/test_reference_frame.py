import pytest

from anime_poc.http_client import FetchError
from anime_poc.matching import AUTO, REVIEW, SAME, Link
from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.reference_frame import fetch_frame, frame_coverage, gap_reason


def rec(provider, sid, title):
    attrs = [Attribute("title_ja", title), Attribute("start_date", "2020-01-05", qualifier="day")]
    return SourceRecord(provider, sid, WORK, "tv", "u", "v", "n", attrs)


def test_coverage_travels_only_through_automatic_links():
    frame = [{"year": 2020, "format": "tv", "title": t, "qid": q} for t, q in (("One", "Q1"), ("Two", "Q2"))]
    records = {"wikidata": {q: rec("wikidata", q, q) for q in ("Q1", "Q2")},
               "madb": {c: rec("madb", c, c) for c in ("C1", "C2")}}
    links = [Link(("madb", "C1"), ("wikidata", "Q1"), SAME, AUTO, 0.9, "title", []),
             Link(("madb", "C2"), ("wikidata", "Q2"), SAME, REVIEW, 0.5, "title", [])]
    one, two = frame_coverage(frame, records, links)
    assert (one["wikidata"], one["madb"]) == ("direct", "linked")
    assert (two["wikidata"], two["madb"]) == ("direct", "")


def test_gap_reasons():
    classes = {"Q1": ["Q11424"], "Q2": ["Q21198342"], "Q3": []}
    assert [gap_reason(q, classes) for q in ("", "Q1", "Q2", "Q3")] == [
        "article_without_item", "item_typed_only_as_film", "item_about_something_else", "item_without_class"]


def test_mediawiki_errors_are_not_read_as_empty_categories():
    class Failing:
        def fetch_json(self, *args, **kwargs):
            return {"error": {"code": "maxlag"}}

    with pytest.raises(FetchError):
        fetch_frame(Failing())
