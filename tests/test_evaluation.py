import pytest

from anime_poc.evaluation import input_manifest, scope_risk, silver_evaluation, wilson
from anime_poc.matching import AUTO, SAME, Link
from anime_poc.models import WORK, Attribute, SourceRecord


def rec(provider, sid, title, start, ids=()):
    return SourceRecord(provider, sid, WORK, "tv", "u", "v", "n", [
        Attribute("title_ja", title), Attribute("start_date", start, qualifier="day"),
        *(Attribute("external_id", v, qualifier=s) for s, v in ids)])


def test_half_stated_contradictions_are_counted():
    """Regression: requiring stated ids on both ends reported a false 100 % precision."""
    records = {
        "wikidata": {"Q1": rec("wikidata", "Q1", "架空の物語", "2001-01-01", [("tvmaze", "999")])},
        "tvmaze": {"7": rec("tvmaze", "7", "架空の物語", "2001-01-01")},
    }
    rows, wrong = silver_evaluation(records, "wikidata", "tvmaze")
    judged = [r for r in rows if r["metric"] == "auto_agreement_with_stated_ids"]
    assert sum(r["total"] for r in judged) == 1
    assert sum(r["ok"] for r in judged) == 0
    assert [w[1:] for w in wrong] == [("Q1", "7")]


def test_wilson_interval():
    assert wilson(0, 0) == (0.0, 1.0)
    low, high = wilson(98, 100)
    assert low == pytest.approx(0.930, abs=0.002) and high == pytest.approx(0.994, abs=0.002)


def test_scope_risk_lists_long_shows_whose_item_has_no_end():
    def dated(provider, sid, end=None):
        r = rec(provider, sid, "架空の物語", "2001-01-01")
        if end:
            r.attributes.append(Attribute("end_date", end, qualifier="day"))
        return r

    records = {
        "tvmaze": {"1": dated("tvmaze", "1", "2005-01-01"), "2": dated("tvmaze", "2", "2001-03-30"),
                   "3": dated("tvmaze", "3")},
        "wikidata": {"Q1": dated("wikidata", "Q1"), "Q2": dated("wikidata", "Q2"),
                     "Q3": dated("wikidata", "Q3", "2001-03-30")},
    }
    links = [Link(("tvmaze", n), ("wikidata", f"Q{n}"), SAME, AUTO, 0.99, "direct_id") for n in "123"]
    reviews = [{"round": "3-random", "record_a": "1", "record_b": "Q1", "verdict": "scope_error"}]
    table, listed = scope_risk(records, links, reviews)
    assert [(r["tvmaze_id"], r["round3_verdict"]) for r in listed] == [("1", "scope_error")]
    assert {r["evidence"]: (r["links"], r["not_correct"]) for r in table} == {
        "wikidata_open_tvmaze_long": (1, 1), "wikidata_open_tvmaze_short": (1, 0), "tvmaze_open": (1, 0)}


def test_input_manifest_ignores_order_and_detects_changes():
    a, b = rec("madb", "1", "架空", "2001-01-01"), rec("madb", "2", "別作", "2002-01-01")
    one = input_manifest({"madb": {"1": a, "2": b}})["sources"]["madb"]["content_sha256"]
    assert one == input_manifest({"madb": {"2": b, "1": a}})["sources"]["madb"]["content_sha256"]
    a.attributes.append(Attribute("genre", "x"))
    assert one != input_manifest({"madb": {"1": a, "2": b}})["sources"]["madb"]["content_sha256"]
