import json
from collections import Counter

import pytest

from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.poc2 import annict_quality, formats, review
from anime_poc.poc2.references import IdMap, Listing
from anime_poc.poc2.season_coverage import OWN, SERIES, UNKNOWN

CLASSES = {"1": OWN, "2": OWN, "3": SERIES, "4": SERIES, "5": UNKNOWN, "6": UNKNOWN}


def row(tid, proposal, coverage, other="", first="", second=""):
    return {"tid": tid, "proposal": proposal, "coverage": coverage, "other_record": other,
            "minutes_proposal": first, "minutes_search": second, "notes": ""}


SHEET = [row("1", "same", "own", first="1"), row("2", "work", "own", "Q9", "2", "6,5"), row("3", "work", "own", "Q8"),
         row("4", "?", "?", first="4", second="10"), row("5", "none", "none", second="3"), row("6", "none", "own", "Q7")]


def test_a_record_found_by_the_reviewer_is_not_a_success_of_the_system():
    season, work = review.identification(SHEET, CLASSES)
    assert (season["ok"], season["judged"]) == (1, 2)
    assert (work["ok"], work["judged"], work["unsure"]) == (1, 1, 1)
    assert (work["if_unsure_wrong"], work["if_unsure_right"]) == (0.5, 1.0)


def test_every_failure_gets_its_own_name():
    assert {(r["class"], r["result"]): r["rows"] for r in review.errors(SHEET, CLASSES)} == {
        (OWN, "correct"): 1, (OWN, "false_season"): 1, (SERIES, "season_record_not_found"): 1, (SERIES, "ambiguous"): 1,
        (UNKNOWN, "correct"): 1, (UNKNOWN, "season_record_not_found"): 1}


def test_coverage_counts_what_exists_and_separates_what_is_not_ingested():
    population = Counter({OWN: 50, SERIES: 25, UNKNOWN: 25})
    values = {r["metric"]: r for r in review.effective_coverage(SHEET, CLASSES, population, lambda r: r["other_record"] != "Q7")}
    assert values["own_record"]["value"] == 0.75  # both A rows, the judged B row, and no C row
    assert values["own_record_anywhere_in_source"]["value"] == 0.875
    assert values["own_record"]["if_unsure_missing"] == 0.625


def test_times_are_kept_per_task_and_blanks_are_not_zero():
    got = {(r["task"], r["class"]): r for r in review.times(SHEET, CLASSES)}
    assert (got["minutes_proposal", "all"]["rows"], got["minutes_proposal", "all"]["rows_without_time"]) == (3, 3)
    assert got["minutes_search", OWN]["total"] == 6.5


@pytest.mark.parametrize("bad", [row("1", "same", "none"), row("3", "work", "own"), row("5", "same", "own"), row("1", "none", "own", "Q1"),
                                 row("1", "yes", "own"), row("9", "same", "own"), row("1", "same", "own", first="un rato")])
def test_contradictory_answers_are_reported(bad):
    assert review.problems([bad], CLASSES)


def test_a_clean_or_empty_sheet_has_no_problems():
    assert not review.problems([*SHEET, row("1", "", "")], CLASSES)


def entries(tmp_path, *rows):
    base = {"type": "ONA", "animeSeason": {"year": 2022}, "status": "FINISHED", "synonyms": [], "studios": [], "tags": []}
    data = [{**base, "title": f"t{i}", **r, "sources": [f"https://myanimelist.net/anime/{i}", f"https://anilist.co/anime/{i}"]}
            for i, r in enumerate(rows)]
    path = tmp_path / "rivals.json"
    path.write_text(json.dumps({"data": data}), encoding="utf-8")
    out = formats.load_entries(path)
    formats.classify(out)
    return out


def test_origin_uses_the_strongest_evidence(tmp_path):
    tagged = [{"tags": ["japanese production"], "studios": ["jp"]}] * 3 + [{"tags": ["chinese animation"], "studios": ["cn"]}] * 3
    got = entries(tmp_path, *tagged, {"studios": ["jp"]}, {"studios": ["cn"], "synonyms": ["アニメ"]}, {"synonyms": ["アニメ"]}, {},
                  {"tags": ["japanese production", "chinese production"]})
    assert [(e.origin, e.evidence) for e in got[6:]] == [
        ("japanese", "studio"), ("foreign", "studio"), ("japanese", "kana_title"), ("unclear", "none"), ("coproduction", "tag")]


def test_only_short_pieces_are_music_videos(tmp_path):
    got = entries(tmp_path, {"tags": ["music"], "duration": {"value": 240}}, {"tags": ["music"], "duration": {"value": 1500}},
                  {"tags": ["music"], "type": "MOVIE", "duration": {"value": 240}})
    assert [e.content for e in got] == ["music_video", "story", "story"]


def test_the_first_measurement_is_the_sum_of_the_refined_ones(tmp_path):
    got = entries(tmp_path, {"tags": ["japanese production"]}, {"tags": ["chinese animation"]}, {})
    formats.mark_presence(got, {"wikidata": {}}, IdMap(set(), {}, {"0": {"annict_id": 5}}, {}))
    total = {r["universe"]: (r["ok"], r["total"]) for r in formats.coverage(got) if r["metric"] == "annict"}
    assert total["all"] == (1, 3) and total["japanese"] == (1, 1) and total["foreign"] == (0, 1)
    assert {r["cause"]: r["missing"] for r in formats.gap_causes(got)} == {"foreign": 1, "unclear:story": 1}


def work(sid, tid, day=None, mal=None):
    rows = [("title_ja", "架空", None), ("format", "tv", None), ("external_id", tid, "syobocal")]
    rows += [("start_date", day, "day")] if day else [("start_date", "2021", "year")]
    rows += [("external_id", mal, "myanimelist")] if mal else []
    return SourceRecord("annict", sid, WORK, "tv", "u", "v", "now",
                        [Attribute(n, v, qualifier=q, source_field="f", license_id="x") for n, v, q in rows])


def test_annict_is_compared_with_the_estimate_and_with_its_condition():
    listings = [Listing(str(t), "架空", "", "10", 2021, 4, 2021, 6, "", 12, "") for t in (1, 2, 3)]
    table = [{"tid": str(t), "class": UNKNOWN} for t in (1, 2, 3)]
    ids = IdMap({"10", "99"}, {"1": [{"annict_id": 10, "mal_id": 7}], "3": [{"annict_id": 99}]}, {}, {})
    annict = {"10": work("10", "1", "2021-04-03", "7"), "11": work("11", "2")}
    rows, verdict = annict_quality.measure(listings, table, annict, ids, (2021, 4))
    got = {(r["group"], r["metric"]): (r["ok"], r["total"]) for r in rows}
    assert got["tv_since_2020", "present"] == (2, 3)
    assert got["tv_since_2020", "estimate_confirmed"] == (1, 2)  # the map names a work that no longer exists
    assert got["tv_since_2020", "present_but_not_in_the_estimate"] == (1, 3)
    assert got["tv_since_2020", "has:title_format_and_day"] == (1, 2)
    assert got["tv_since_2020", "agrees:premiere_same_month"] == (1, 1)
    assert not verdict["condition_met"]




def test_two_reviewers_are_compared_one_question_at_a_time():
    other = [row("1", "same", "own"), row("2", "work", "none"), row("99", "same", "own")]
    got = {r["question"]: r for r in review.agreement(SHEET, other)}
    assert (got["proposal"]["same"], got["proposal"]["rows"]) == (2, 2)
    assert (got["coverage"]["same"], got["coverage"]["differences"]) == (1, "own>none:1")
