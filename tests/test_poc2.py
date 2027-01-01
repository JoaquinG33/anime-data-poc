from dataclasses import replace

import httpx
import pytest

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import SEASON, WORK, Attribute, SourceRecord
from anime_poc.poc2 import costs, run, structure
from anime_poc.providers import wikidata_entities
from anime_poc.poc2.references import IdMap, Listing, parse_listings
from anime_poc.poc2.season_coverage import OWN, SERIES, UNKNOWN, base_title, coverage_summary, season_table
from anime_poc.poc2.sync import values_of


def record(sid, title, start=None, level=WORK, **attributes):
    rows = [Attribute("title_ja", title, source_field="t", license_id="x")]
    if start:
        precision = {4: "year", 7: "month", 10: "day"}[len(start)]
        rows.append(Attribute("start_date", start, qualifier=precision, source_field="d", license_id="x"))
    rows += [Attribute(n, v, source_field=n, license_id="x") for n, v in attributes.items()]
    return SourceRecord("wikidata", sid, level, "tv", "u", "v", "now", rows)


def listing(tid, title, year, month):
    return Listing(str(tid), title, "", "10", year, month, None, None, "", 12, "")


def classify(listings, *records, ids=None):
    table = season_table(listings, {"wikidata": {r.source_id: r for r in records}}, {}, ids or IdMap(set(), {}, {}, {}))
    return {r["tid"]: r["class"] for r in table}


def test_a_new_season_is_not_covered_by_the_record_of_the_first_one():
    got = classify([listing(1, "作品名テスト", 2020, 4), listing(2, "作品名テスト 第2期", 2022, 10), listing(3, "別の番組", 2021, 1)],
                   record("Q1", "作品名テスト", "2020-04-05"))
    assert got == {"1": OWN, "2": SERIES, "3": UNKNOWN}


def test_one_undated_record_serves_only_one_season():
    got = classify([listing(1, "作品名テスト", 2020, 4), listing(2, "作品名テスト", 2022, 10)], record("Q1", "作品名テスト"))
    assert sorted(got.values()) == [OWN, SERIES]


@pytest.mark.parametrize(("title", "base"), [("作品 第2期", "作品"), ("作品Ⅱ", "作品"), ("作品 2nd season", "作品"),
                                             ("86", "86"), ("作品", "作品")])
def test_sequel_marks_are_removed(title, base):
    assert base_title(title) == base


def test_coverage_counts_annict_only_where_the_map_says_so():
    ids = IdMap({"9"}, {"2": [{"annict_id": 9}]}, {}, {})
    table = season_table([listing(1, "作品名テスト", 2021, 1), listing(2, "別の番組", 2021, 1)],
                         {"wikidata": {"Q1": record("Q1", "作品名テスト", "2021-01")}}, {}, ids)
    values = {r["metric"]: r["ok"] for r in coverage_summary(table) if r["value_of_slice"] == "2020-2026"}
    assert (values["baseline_season"], values["annict_present_minimum"], values["baseline_season_or_annict"]) == (1, 1, 2)


def test_listing_parser_tolerates_control_characters_and_reports_errors():
    xml = ("<R><TitleItems><TitleItem id='7'><TID>7</TID><Title>題\x0b名</Title><Cat>1</Cat><FirstYear>2020</FirstYear>"
           "<FirstMonth>4</FirstMonth><SubTitles>*01*a\n*02*b</SubTitles></TitleItem></TitleItems>"
           "<Result><Code>{}</Code></Result></R>")
    row, = parse_listings(xml.format(200).encode())
    assert (row.tid, row.title, row.year, row.episodes) == ("7", "題名", 2020, 2)
    with pytest.raises(FetchError):
        parse_listings(xml.format(500).encode())


def claim(value, rank="normal", kind="value"):
    return {"rank": rank, "mainsnak": {"snaktype": kind, "datavalue": {"value": value}}}


def entity(**extra):
    return {"labels": {"ja": {"value": "作品𠮷"}}, "aliases": {}, "claims": {
        "P31": [claim({"id": "Q63952888"})],
        "P1113": [claim({"amount": "+12"}), claim({"amount": "+13"}, "preferred"), claim({"amount": "+99"}, "deprecated")],
        "P580": [claim({"time": "+2020-04-00T00:00:00Z", "precision": 10}), claim(None, kind="somevalue")], **extra}}


def test_entity_api_respects_rank_and_date_precision():
    r = wikidata_entities.records_of({"Q1": entity(), "Q2": {"id": "Q2", "missing": ""}})["Q1"]
    assert r.values("episode_count") == ["13"]
    assert (r.first("start_date").value, r.first("start_date").qualifier) == ("2020-04", "month")


def test_text_damaged_by_the_new_service_is_read_again(tmp_path):
    records = {"Q1": record("Q1", "作品\ufffd\ufffd"), "Q2": record("Q2", "作品二")}
    before = values_of(records["Q2"])
    http = HttpClient(tmp_path, min_interval=0, transport=httpx.MockTransport(
        lambda r: httpx.Response(200, json={"entities": {"Q1": entity()}})))
    assert wikidata_entities.repair(http, records) == {"Q1"}
    assert records["Q1"].values("title_ja") == ["作品𠮷"] and values_of(records["Q2"]) == before
    assert wikidata_entities.repair(http, records) == set() and http.network_requests == 1


def test_placement_needs_one_series_and_one_free_number():
    link = lambda parent, n: [{"parent": parent, "ordinal": n, "before": "", "after": ""}]  # noqa: E731
    items = {"S": record("S", "a"), **{q: record(q, q, level=SEASON) for q in "ABCDEF"}}
    links = {"A": link("S", "1"), "B": link("S", "2"), "C": link("S", "2"), "D": link("S", ""), "E": link("A", "1")}
    assert structure.placement(items, links) == {"clear": 1, "same_ordinal_twice": 2, "no_single_ordinal": 1,
                                                 "season_inside_a_season": 1, "no_parent": 1}


VOLUMES = costs.Volumes(250, 500, 20000, 0.1, 0.1, 1000)


def test_costs_add_up_and_grow_with_each_scenario():
    totals = [costs.estimate(VOLUMES, costs.SCENARIOS[n])["hours_week_total"] for n in ("favourable", "central", "adverse")]
    assert totals == sorted(totals) and len(set(totals)) == 3
    only_changes = costs.Assumptions(6, 0, 0, 1, 0, 0, 0, 10, 0)
    assert costs.weekly_hours(VOLUMES, only_changes)["changed_values"] == pytest.approx(20000 * 0.1 * 6 / 60 / 52)
    assert costs.estimate(replace(VOLUMES, backlog_links=60), only_changes)["backlog_hours_once"] == 6


def test_verdict_uses_the_thresholds_of_the_plan():
    assert [costs.verdict(h) for h in (10, 10.1, 40, 40.1)] == ["acceptable", "conditional", "conditional", "rethink"]


def test_labelled_errors_move_the_published_share():
    table = [{"tid": str(i), "class": c, "year": 2021} for i, c in enumerate([OWN] * 6 + [SERIES] * 2 + [UNKNOWN] * 2)]
    labels = [{"tid": "0", "true_class": "A"}, {"tid": "6", "true_class": "A"}, {"tid": "7", "true_class": "B"},
              {"tid": "8", "true_class": "C"}]
    rows, share = run.label_check(table, labels)
    assert [r["ok"] for r in rows] == [1, 1, 1] and share["season_share_corrected"] == 0.7
