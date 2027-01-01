"""Second identification rule and audit of Annict, with invented titles."""

import hashlib
from pathlib import Path

import pytest

from anime_poc.models import SEASON, WORK, Attribute, SourceRecord
from anime_poc.poc2 import annict_audit, identify_eval, unify
from anime_poc.poc2 import identify as idf
from anime_poc.poc2.references import IdMap, Listing
from anime_poc.poc2.season_coverage import SeasonIndex

ROOT = Path(__file__).parents[1]
EMPTY = IdMap(set(), {}, {}, {})


def listing(title, year, month=4, tid="1"):
    return Listing(tid, title, "", "1", year, month, None, None, "", 12, "")


def known(sid, title, start, end="", fmt="tv", level=WORK):
    extra = [Attribute("end_date", end, qualifier="day")] if end else []
    return SourceRecord("wikidata", sid, level, fmt, "u", "v", "now", [
        Attribute("title_ja", title), Attribute("start_date", start, qualifier="day"), *extra])


def ask(x, *records):
    rs = {"wikidata": {r.source_id: r for r in records}}
    return idf.classify([x], SeasonIndex(rs, {}), EMPTY, ordinals={}, facts=idf.facts_of(rs))[x.tid]


FIRST = known("Q1", "赤い灯台の物語", "2020-04-05", "2020-06-28")


@pytest.mark.parametrize("title, kind", [
    ("赤い灯台の物語 第2期", idf.SERIES),  # announced season
    ("赤い灯台の物語 弐", idf.SERIES),  # old numeral
    ("赤い灯台の物語 嵐の章", idf.SERIES),  # subtitle, one year later
    ("赤い灯台の物語 ミニ劇場", idf.RELATED),  # a side work is not a season
    ("赤い灯台の物語 (2021)", idf.RELATED),  # a new version
    ("青い海の竜", idf.UNKNOWN),
])
def test_the_rest_of_the_title_decides(title, kind):
    assert ask(listing(title, 2021), FIRST).kind == kind


def test_a_subtitle_many_years_later_is_not_asserted():
    assert ask(listing("赤い灯台の物語 嵐の章", 2030), FIRST).kind == idf.RELATED


def test_a_film_does_not_answer_for_a_season():
    assert ask(listing("赤い灯台の物語 第2期", 2021), known("Q1", "赤い灯台の物語", "2020-04-05", fmt="movie")).kind == idf.RELATED


def test_a_record_of_that_month_is_the_season():
    answer = ask(listing("赤い灯台の物語 第2期", 2021), FIRST, known("Q2", "赤い灯台の物語 第2期", "2021-04-04", level=SEASON))
    assert (answer.kind, answer.known.id) == (idf.OWN, "Q2")


def test_a_final_long_vowel_is_not_extra_text_since_revision_2():
    assert idf.rest_after("赤い灯台ー", "赤い灯台", 2) == "" != idf.rest_after("赤い灯台ー", "赤い灯台", 1)


def test_the_rule_is_the_one_that_was_validated():
    """Changing the rule asks for another sample: see docs/poc2/EXTENSION.md."""
    code = (ROOT / "src/anime_poc/poc2/identify.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(code).hexdigest() in (ROOT / "results/poc2/identify_rule_sha256.txt").read_text(encoding="utf-8")


def test_score_separates_the_work_from_the_exact_answer():
    rows = [{"tid": str(n), "source_id": f"Q{n}", "class": "B_series_only"} for n in range(1, 4)]
    k = lambda n: ask(listing("赤い灯台の物語 第2期", 2021), known(f"Q{n}", "赤い灯台の物語", "2020-04-05", "2020-06-28"))  # noqa: E731
    answers = {"1": k(1), "2": k(2), "3": idf.Answer(idf.RELATED, k(3).known, "beginning")}
    labels = {("1", "Q1"): "work", ("2", "Q2"): "wrong", ("3", "Q3"): "work"}
    score = {(r["rule"], r["metric"]): (r["ok"], r["total"]) for r in identify_eval.score(rows, answers, labels)}
    assert score["second", "asserted"] == (2, 3) and score["second", "asserted_work_is_right"] == (1, 2)
    assert score["second", "right_among_not_asserted"] == (1, 1) and score["first", "asserted_work_is_right"] == (2, 3)


def annict(sid, title, **ids):
    return SourceRecord("annict", sid, WORK, "tv", "u", "v", "now", [
        Attribute("title_ja", title), Attribute("start_date", "2020", qualifier="year"),
        Attribute("note_flag", "2020-spring", qualifier="broadcast_quarter"), Attribute("format", "tv"),
        *(Attribute("external_id", v, qualifier=k) for k, v in ids.items())])


def test_audit_finds_repeated_and_misdated_ids():
    works = {"1": annict("1", "赤い灯台", myanimelist="7"), "2": annict("2", "青い海", myanimelist="7"),
             "3": annict("3", "白い塔", myanimelist="9")}
    rivals = [{"mal": {"7"}, "year": 2020}, {"mal": {"9"}, "year": 1990}]
    rows, doubtful = annict_audit.external_ids(works, EMPTY, rivals, [])
    found = {r["metric"]: r["ok"] for r in rows}
    assert found["myanimelist_id_used_by_several_works"] == 2 and found["myanimelist_id_whose_year_differs_by_more_than_one"] == 1
    assert doubtful == {"1", "2", "3"}


def test_audit_finds_twins_and_measures_dates():
    works = {"1": annict("1", "赤い灯台"), "2": annict("2", "赤い 灯台")}
    assert annict_audit.duplicates(works)[0]["ok"] == 1
    other = SourceRecord("madb", "C1", WORK, "tv", "u", "v", "now", [Attribute("start_date", "2020-05-02", qualifier="day"), Attribute("format", "tv")])
    rows = {r["metric"]: r["value"] for r in annict_audit.agreement([(works["1"], other)]) if r["period"] == "all"}
    assert rows == {"their_day_is_in_our_quarter": 1.0, "same_format": 1.0}


def test_a_rerun_or_another_quarter_is_not_the_premiere():
    base = {"seasonYear": 2020, "seasonName": "SPRING"}
    raw = [{**base, "programs": {"nodes": [{"startedAt": "2020-04-05T15:00:00Z", "rebroadcast": again}]}} for again in (True, False)]
    raw += [{**base, "programs": {"nodes": [{"startedAt": "2023-04-05T15:00:00Z", "rebroadcast": False}]}}, {**base, "programs": {"nodes": []}}]
    rows = {r["metric"]: r["ok"] for r in annict_audit.reruns(raw) if r["period"] == "all"}
    assert rows == {"no_programme": 1, "marked_as_rerun": 1, "outside_its_own_quarter": 1, "taken_as_premiere": 1}


def test_marks_of_a_title():
    assert unify.view(annict("1", "赤い灯台 第2期")).marks.season == 2
