"""PoC 2.1: identity of seasons. All the titles are invented; each case repeats the shape of an error that was found."""

import csv
import io

import pytest

from anime_poc.models import SEASON, WORK, Attribute, SourceRecord
from anime_poc.poc21 import enrich, estimate, evaluate, names, packet, resolve, split
from anime_poc.poc21.estimate import DOUBT, LINK, SEASON_ABSENT, SPANS, WORK_ABSENT, Case


def rec(sid, title="", start="", eps=None, level=WORK, fmt="tv", mal=(), tid=(), intl=(), end="", provider="wikidata", seasons=None):
    at = [Attribute("title_ja", title, lang="ja")] if title else []
    at += [Attribute("title_intl", t, lang="en") for t in intl]
    for name, value in (("start_date", start), ("end_date", end)):
        if value:
            at.append(Attribute(name, value, qualifier={10: "day", 7: "month", 4: "year"}[len(value)]))
    at += [Attribute("episode_count", str(eps))] if eps else []
    at += [Attribute("season_count", str(seasons))] if seasons else []
    at += [Attribute("external_id", m, qualifier="myanimelist") for m in mal] + [Attribute("external_id", t, qualifier="syobocal") for t in tid]
    return SourceRecord(provider, sid, level, fmt, "", "", "", at)


def extra(series="", ordinal="", labels=None, origin=None, **kw):
    return {"labels": labels or {}, "aliases": {}, "series": [{"id": series, "ordinal": ordinal, "before": "", "after": ""}] if series else [],
            "parts": [], "whole": [], "before": [], "after": [], "origin": origin or {}, **kw}


def ask(queries, records, more=None):
    """``queries`` come from Annict and ``records`` from Wikidata, with the names that ``enrich`` adds."""
    q = {r.source_id: r for r in queries}
    more = more or {}
    return resolve.resolve(q, enrich.with_names({r.source_id: r for r in records}, more), more)


# --- Titles ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("title", "base", "season", "half"), [
    ("Segunda temporada de Faro Rojo", "farorojo", 2, None), ("Anexo:Sexta temporada de Faro Rojo", "farorojo", 6, None),
    ("Rotes Licht/Staffel 3", "roteslicht", 3, None), ("undicesima stagione di Faro Rosso", "farorosso", 11, None),
    ("saison 4 de Phare Rouge", "pharerouge", 4, None), ("segona temporada d'Edicions", "edicions", 2, None),
    ("Farol (3.ª temporada)", "farol", 3, None), ("Маяк (2-й сезон)", "маяк", 2, None), ("赤灯 第二季", "赤灯", 2, None),
    ("붉은 등대 2기", "붉은등대", 2, None), ("赤い灯台 十二期", "赤い灯台", 12, None), ("赤い灯台Ⅲ", "赤い灯台", 3, None),
    ("赤い灯台 2nd Season", "赤い灯台", 2, None), ("赤い灯台 4th Season 2年生編", "赤い灯台", 4, None), ("赤い灯台！ 2", "赤い灯台", 2, None),
    ("赤い灯台 第2期 第2部", "赤い灯台", 2, 2), ("赤い灯台 第2クール", "赤い灯台", None, 2), ("赤い灯台Ⅱ ～海の底～ 2ndクール", "赤い灯台海の底", 2, 2),
    ("赤い灯台Ⅱ 前編", "赤い灯台", 2, 1), ("赤い灯台 PART6", "赤い灯台", 6, None), ("赤い灯台 第3クール", "赤い灯台", None, 3),
    ("赤い灯台(TV)", "赤い灯台", None, None), ("赤い灯台 (2018年)", "赤い灯台", None, None), ("(2018)", "2018", None, None),
    ("灯1/2", "灯12", None, None), ("灯台 100", "灯台100", None, None), ("86", "86", None, None)])
def test_place_in_the_work_is_read_in_any_language(title, base, season, half):
    found = names.parse(title)
    assert (found.base, found.season, found.half) == (base, season, half)


def test_an_item_for_two_seasons_is_not_a_season():
    assert names.parse("Faro Rojo (temporadas 1 y 2)").season is None


# --- Seasons that existed and were called missing --------------------------------------------------------------

def test_season_named_only_in_another_language_is_found():
    records = [rec("Q1", "赤い灯台", "2022-04-09", seasons=2), rec("Q2", level=SEASON, start="2026-10-04")]
    more = {"Q2": extra("Q1", "2", {"de": "Akai Todai Staffel 2"})}
    found = ask([rec("7", "赤い灯台 Season2", "2026-10-04", 12)], records, more)["7"]
    assert (found.kind, found.record, found.groups) == (LINK, "Q2", ("text", "time"))


def test_free_season_without_date_or_number_is_shown_and_not_denied():
    records = [rec("Q1", "赤い灯台", "2018-04-09", seasons=3), rec("Q2", level=SEASON)]
    more = {"Q2": extra("Q1", labels={"it": "episodi di Akai Todai King"})}
    found = ask([rec("7", "赤い灯台 キング", "2022-04-03", 18)], records, more)["7"]
    assert found.kind == DOUBT and found.candidates == ("Q2",)


def test_season_with_its_own_subtitle_and_only_the_year_is_shown():
    records = [rec("Q1", "赤い灯台", "2023-04-08", seasons=3), rec("Q2", "赤い灯台 第3期", "2027", level=SEASON)]
    found = ask([rec("7", "赤い灯台 最終試験編", "2027-01-10")], records, {"Q2": extra("Q1", "3")})["7"]
    assert found.kind == DOUBT and found.candidates == ("Q2",)


def test_wrong_date_of_the_source_is_discounted_only_with_title_id_and_length():
    records = [rec("Q1", "赤い灯台", "2019-01-12", seasons=3), rec("Q2", "赤い灯台？", "2022-04-09", 12, SEASON, mal=["5"]),
               rec("Q3", "赤い灯台 海", "2022-04-09", 13, SEASON)]
    more = {"Q2": extra("Q1", "2"), "Q3": extra("Q1", "3")}
    asked = [rec("7", "赤い灯台 2", "2020-04-11", 12, mal=["5"])]
    found = ask(asked, records, {**more, "Q2": extra("Q1", "2", {"en": "Akai Todai 2"})})["7"]
    assert (found.kind, found.record) == (LINK, "Q2")
    assert "the date of the record is that of another season" in found.notes
    without = ask([rec("7", "赤い灯台？", "2020-04-11", 12)], records, more)["7"]
    assert without.kind == DOUBT and "Q2" in without.candidates


# --- What must not be joined --------------------------------------------------------------------------------------

def test_one_group_of_evidence_is_never_enough():
    assert ask([rec("7", "赤い灯台", "2020-04-11")], [rec("Q1", "赤い灯台")])["7"].kind == DOUBT  # title only
    named = ask([rec("7", "赤い灯台 海の底編", "2020-04-11", 12)], [rec("Q1", "赤い灯台", "2020-04-11", 12)])["7"]
    assert named.kind == DOUBT  # the name of the family is not the name of the season, although the day agrees


def test_id_and_date_of_the_same_origin_count_once():
    record = rec("Q1", "青い海", "2020-04-11", 12, mal=["5"])
    asked = [rec("7", "緑の山", "2020-04-11", 12, mal=["5"])]
    assert ask(asked, [record], {"Q1": extra(origin={"start_date": ["mal"]})})["7"].kind == DOUBT
    assert ask(asked, [record], {"Q1": extra(origin={"start_date": ["wikipedia"], "myanimelist": ["wikipedia"]})})["7"].independence == "stated"
    assert ask(asked, [record], {"Q1": extra(origin={"start_date": [enrich.UNSTATED]})})["7"].independence == enrich.UNSTATED


def test_origins_that_copy_from_each_other_are_one():
    claim = lambda prop, value: {"references": [{"snaks": {prop: [{"datavalue": {"value": value}}]}}]}  # noqa: E731
    assert enrich.origins(claim("P248", {"id": "Q4044680"})) == enrich.origins(claim("P854", "https://anilist.co/anime/1")) == {"mal"}
    assert enrich.origins(claim("P854", "https://ja.wikipedia.org/wiki/X")) == {"wikipedia"}
    assert enrich.origins({}) == set()


def test_remake_with_the_same_title_is_another_work():
    found = ask([rec("7", "赤い灯台", "2024-04-11", 12)], [rec("Q1", "赤い灯台", "1989-04-07", 161)])["7"]
    assert found.kind != LINK and found.record == ""


def test_second_season_is_not_the_record_of_the_first():
    records = [rec("Q1", "赤い灯台", "2020-04-11", seasons=2), rec("Q2", "赤い灯台", "2020-04-11", 12, SEASON)]
    found = ask([rec("7", "赤い灯台", "2020-04-11", 12), rec("8", "赤い灯台 第2期", "2021-04-10", 12)], records, {"Q2": extra("Q1", "1")})
    assert (found["7"].kind, found["7"].record) == (LINK, "Q2")
    assert (found["8"].kind, found["8"].work) == (SEASON_ABSENT, "Q1")


def test_series_record_is_not_the_record_of_its_first_season():
    found = ask([rec("7", "赤い灯台", "2020-04-11", 12)], [rec("Q1", "赤い灯台", "2020-04-11", 36, seasons=3)])["7"]
    assert (found.kind, found.work) == (SEASON_ABSENT, "Q1")


def test_series_with_the_episodes_of_its_first_season_is_a_doubt():
    assert ask([rec("7", "赤い灯台", "2020-04-11", 12)], [rec("Q1", "赤い灯台", "2020-04-11", 12, seasons=2)])["7"].kind == DOUBT


def test_equals_are_a_doubt_and_never_a_coin_toss():
    twins = [rec("Q1", "赤い灯台", "2020-04-11", 12), rec("Q2", "赤い灯台", "2020-04-11", 12)]
    found = ask([rec("7", "赤い灯台", "2020-04-11", 12)], twins)["7"]
    assert found.kind == DOUBT and set(found.candidates) == {"Q1", "Q2"}


def test_record_of_one_season_against_a_listing_of_several():
    records = [rec("Q1", "赤い灯台", "2016-11-17"), rec("Q2", "赤い灯台", "2016-11-17", 43, SEASON)]
    assert ask([rec("7", "赤い灯台", "2016-11-17", 146)], records, {"Q2": extra("Q1", "1")})["7"].kind == DOUBT


# --- Seasons shown in parts -----------------------------------------------------------------------------------------

def test_both_halves_point_to_the_record_of_the_whole_season():
    record = rec("Q2", "赤い灯台 第3期", "2018-07-23", 22, SEASON, mal=["5", "6"], end="2019-07-01")
    halves = [rec("7", "赤い灯台 Season 3 Part.1", "2018-07-23", 12, mal=["5"]), rec("8", "赤い灯台 Season 3 Part.2", "2019-04-29", 10, mal=["6"])]
    found = ask(halves, [rec("Q1", "赤い灯台", seasons=3), record], {"Q2": extra("Q1", "3")})
    assert [(found[k].kind, found[k].record) for k in "78"] == [(SPANS, "Q2")] * 2


def test_two_ids_of_one_split_season_do_not_make_a_series():
    record = rec("Q1", "赤い灯台", "2021-07-03", 24, tid=["1", "2"])
    halves = [rec("7", "赤い灯台", "2021-07-03", 12, tid=["1"]), rec("8", "赤い灯台 第2クール", "2022-01-15", 12, tid=["2"])]
    found = ask(halves, [record])
    assert found["7"].kind == SPANS and found["8"].kind in (SPANS, DOUBT)


def test_scope_that_the_record_does_not_state_is_a_doubt():
    halves = [rec("7", "赤い灯台 Season2", "2026-10-04", 12), rec("8", "赤い灯台 Season2 第2クール", "2027-04")]
    found = ask(halves, [rec("Q1", "赤い灯台", seasons=2), rec("Q2", "赤い灯台 第2期", "2026-10-04", level=SEASON)], {"Q2": extra("Q1", "2")})
    assert found["7"].kind == found["8"].kind == DOUBT


def test_sum_of_two_different_seasons_is_the_series():
    asked = [rec("7", "赤い灯台", "2018-04-03", 13), rec("8", "赤い灯台 第2期", "2018-10-02", 13)]
    found = ask(asked, [rec("Q1", "赤い灯台", "2018-04-03", 26)])
    assert found["7"].kind == found["8"].kind == SEASON_ABSENT


# --- Duplicates and order -----------------------------------------------------------------------------------------------

def test_nothing_is_called_missing_next_to_an_almost_equal_free_record():
    found = ask([rec("7", "指先の熱情-幼なじみは消防士-", "2019-07-08", 8)], [rec("Q1", "指先の熱情〜幼なじみの消防士〜", "2019-07-08")])["7"]
    assert found.kind == DOUBT and found.candidates == ("Q1",)


def test_same_name_and_month_under_another_type_of_video_is_shown():
    found = ask([rec("7", "赤い灯台（OVA）", "2010-03", 1, fmt="ova")], [rec("Q1", "赤い灯台", "2010-03-20", fmt="movie")])["7"]
    assert found.kind == DOUBT and found.candidates == ("Q1",)


def test_brand_before_the_title_does_not_hide_the_record():
    found = ask([rec("7", "灯台ジャム 赤い学園の七不思議", "2019-12-27")], [rec("Q1", "赤い学園の七不思議")])["7"]
    assert found.kind == DOUBT and found.candidates == ("Q1",)


def test_answers_do_not_depend_on_the_order_of_the_records():
    records = [rec("Q1", "赤い灯台", "2020-04-11", seasons=2), rec("Q2", "赤い灯台", "2020-04-11", 12, SEASON), rec("Q3", "赤い灯台Ⅱ", "2021-04-10", 12, SEASON)]
    asked = [rec("7", "赤い灯台", "2020-04-11", 12), rec("8", "赤い灯台 第2期", "2021-04-10", 12)]
    more = {"Q2": extra("Q1", "1"), "Q3": extra("Q1", "2")}
    first = ask(asked, records, more)
    assert first == ask(asked[::-1], records[::-1], more)
    assert [first[k].record for k in "78"] == ["Q2", "Q3"]


def test_original_records_are_not_modified():
    r = rec("Q2", level=SEASON)
    named = enrich.with_names({"Q2": r}, {"Q2": extra(labels={"de": "Rotes Licht Staffel 2", "en": "Red Light"})})["Q2"]
    assert not r.attributes
    assert [(a.value, a.source_field, a.license_id) for a in named.attributes] == [("Rotes Licht Staffel 2", "label@de", "cc0-1.0")]


# --- Split and metrics ------------------------------------------------------------------------------------------------------

def test_a_family_is_never_on_both_sides():
    records = {str(n): rec(str(n), t) for n, t in enumerate(["赤い灯台", "赤い灯台 第2期", "赤い灯台 第3期"])}
    assert len({split.side(split.family_key(r)) for r in records.values()}) == 1
    assert split.reserved(records, {split.family_key(records["0"])}) == set()


def test_existing_record_called_missing_is_a_failure():
    hidden = Case("absences_known_work", SEASON_ABSENT, truth=estimate.SAME, true_record="Q2")
    assert estimate.outcome(hidden) == estimate.HIDDEN
    assert estimate.outcome(Case("", WORK_ABSENT, truth=estimate.SAME, true_record="Q9", inside=False)) == estimate.OUTSIDE
    assert estimate.outcome(Case("", LINK, "Q1", truth=estimate.COVERS, true_record="Q1")) == estimate.WRONG


def test_strata_weigh_what_they_weigh_in_the_frame():
    share, low, high = estimate.weighted_share({"a": (100, 100), "b": (50, 100)}, {"a": 900, "b": 100})
    assert share == pytest.approx(0.95) and low < share < high
    with pytest.raises(ValueError):
        estimate.weighted_share({"a": (1, 1)}, {"a": 900, "b": 100})


SIZE = {"links": {"links_evident": 1200, "links_hard": 300}, "absences": {"absences_known_work": 180, "absences_unknown_work": 1100}, "doubts": {"doubts": 200}}


def test_rate_of_doubts_does_not_depend_on_how_many_were_drawn():
    rate = {n: next(g.value for g in estimate.forward_gates(evaluate._perfect(SIZE, {**packet.SAMPLE, "doubts": n}), SIZE) if g.metric == "M5_rate") for n in (10, 60)}
    assert rate[10] == rate[60] == pytest.approx(200 / 2980)


def test_planted_errors_are_seen_by_their_gate():
    rows = evaluate.planted(SIZE, packet.SAMPLE)
    assert len(rows) == 10 and all(r["detected"] for r in rows)


def test_verdict_that_hangs_on_undecidable_cases_is_not_a_verdict():
    fine, bad = [estimate.Gate("M1", 1, 1, 1, 9, "", True)], [estimate.Gate("M1", 0, 0, 0, 9, "", False)]
    assert estimate.verdict(fine, fine, {"M6": True}) == estimate.APPROVED
    assert estimate.verdict(bad, fine, {"M6": True}) == estimate.INCONCLUSIVE
    assert estimate.verdict(bad, bad, {"M6": True}) == estimate.verdict(fine, fine, {"M6": False}) == estimate.REJECTED


# --- Relabelling ----------------------------------------------------------------------------------------------------------------

def test_old_labels_change_only_by_documented_relations():
    records = {r.source_id: r for r in (rec("Q1", "赤い灯台", "2024-04-07", 25), rec("Q2", "赤い灯台", "2024-04-07", 25, SEASON), rec("Q3", "赤い灯台 2", "2027-01", level=SEASON))}
    targets = resolve.Targets(records, {"Q2": extra("Q1", "1"), "Q3": extra("Q1", "2")})
    assert evaluate.revised(("same", "Q1"), 2024 * 12 + 3, targets)[0] == ("same", "Q2")
    assert evaluate.revised(("same", "Q1"), 2030 * 12, targets)[0] == ("none", "")
    assert evaluate.revised(("same", "Q2"), 2024 * 12 + 3, targets) == (("same", "Q2"), "")


# --- Blind audit ------------------------------------------------------------------------------------------------------------------

class Fake:
    """The parts of ``Inputs`` that a package needs, with invented content."""

    def __init__(self):
        self.annict = {str(n): rec(str(n), f"赤い灯台{chr(0x4E00 + n)}", "2020-04-11", 12, mal=[str(100 + n)], provider="annict") for n in range(1, 31)}
        self.wikidata = {f"Q{n}": rec(f"Q{n}", f"赤い灯台{chr(0x4E00 + n)}", "2020-04-11", 12) for n in range(1, 21)}
        self.extra = {}
        self.descriptors = {str(100 + n): {"title": f"Akai Todai {n}", "type": "TV", "episodes": 12, "animeSeason": {"season": "SPRING", "year": 2020},
                                           "sources": [f"https://myanimelist.net/anime/{100 + n}"], "synonyms": [f"赤い灯台{chr(0x4E00 + n)}"]} for n in range(1, 31)}
        self.answers = resolve.resolve(self.annict, self.wikidata, self.extra)


KEY = [{"case": f"F{n:03}", "frame": "forward", "stratum": "links_hard" if n < 20 else "absences_unknown_work", "id": str(n), "mal": str(100 + n), "control": ""} for n in range(1, 31)] + \
      [{"case": "R001", "frame": "reverse", "stratum": "reverse", "id": "Q1", "mal": "", "control": ""}]


def test_package_does_not_tell_the_answer_nor_its_kind():
    data = Fake()
    files, lists = packet.package(KEY, data, "text")
    text = "\n".join(files.values())
    assert not any(word in text for word in ("links_", "absences_", "stratum", "evident", "annict", "control", "work_absent"))
    rows = [r for name, body in files.items() if name.startswith("cases/forward") for r in csv.DictReader(io.StringIO(body))]
    assert len(rows) == 30 and {sum(bool(r[f"record_{n}"]) for n in range(1, 7)) for r in rows} == {6}  # the same shape for all
    places = {r["records"].split().index(data.answers[k["id"]].record) for r, k in zip(lists, KEY, strict=False) if data.answers[k["id"]].record}
    assert len(places) > 3  # the record of the system is not always in the same place
    assert packet.zip_bytes(files) == packet.zip_bytes(packet.package(KEY, Fake(), "text")[0])


def answer(case, **kw):
    base = {"match": "none", "record": "", "duplicates": "", "record_start": "", "record_episodes": "", "evidence": "https://example.org", "confidence": "high", "notes": ""}
    if case.startswith("R"):
        base = {"exists": "yes", "mal_ids": "101", "duplicates": "", "start": "", "episodes": "", "evidence": "https://example.org", "confidence": "high", "notes": ""}
    return {"case": case, **base, **kw}


HONEST = {"web_access": True, "saw_previous_answers": False, "saw_repository": False}


def test_faults_of_an_audit_are_named_without_the_answer():
    faults = lambda *rows, d=HONEST: packet.format_faults({r["case"] for r in rows}, {r["case"]: r for r in rows}, d)  # noqa: E731
    assert faults(answer("F001"), answer("R001")) == []
    assert faults(answer("F001"), d={**HONEST, "web_access": None})
    assert faults(answer("F001", match="same")) and faults(answer("F001", record="Q5")) and faults(answer("F001", match="?"))
    assert faults(answer("F001", evidence="I know it")) and faults(answer("F001", match="yes"))
    assert packet.format_faults({"F001", "F002"}, {"F001": answer("F001")}, HONEST) == ["F002: no answer"]


def test_copied_facts_are_checked_against_the_record():
    data = Fake()
    wrong = {"F001": answer("F001", match="same", record="Q1", record_start="2019-01-01")}
    assert packet.fact_faults(wrong, data, {}) == ["F001: start of Q1 is not 2019-01-01"]
    assert packet.fact_faults(wrong, data, {"Q1": {"start": "2019-01-01", "episodes": ""}}) == []  # edited after our copy
    assert packet.fact_faults({"F001": answer("F001", match="same", record="Q999")}, data, {}) == ["F001: Q999 does not exist in Wikidata"]


def test_arbiter_decides_and_what_nobody_shares_is_undecidable():
    a = {"F1": ("same", frozenset({"Q1"})), "F2": ("same", frozenset({"Q1"})), "F3": ("same", frozenset({"Q1"})), "F4": ("none", frozenset())}
    b = {"F1": ("same", frozenset({"Q1", "Q2"})), "F2": ("none", frozenset()), "F3": ("none", frozenset()), "F4": ("none", frozenset())}
    c = {"F2": ("none", frozenset()), "F3": ("spans", frozenset({"Q1"})), "F4": ("same", frozenset({"Q5"}))}
    truth, count = packet.settled(a, b, c)
    assert truth["F1"] == ("same", frozenset({"Q1", "Q2"})) and truth["F2"][0] == "none" and truth["F3"][0] == "?"
    assert (count["agreed"], count["contradicted"], count["solved_by_arbiter"], count["undecidable"]) == (2, 1, 1, 1)
    assert {"F2", "F3"} <= set(packet.arbitration(a, b))


def test_any_of_the_duplicates_of_the_source_is_right():
    row, mine = {"stratum": "links_hard"}, {"kind": LINK, "record": "Q2", "candidates": "Q2"}
    assert estimate.outcome(packet.forward_outcome(row, mine, ("same", frozenset({"Q1", "Q2"})), {"Q1", "Q2"})) == estimate.RIGHT
    assert estimate.outcome(packet.forward_outcome(row, mine, ("same", frozenset({"Q1"})), {"Q1", "Q2"})) == estimate.WRONG


def test_reverse_outcomes():
    data = Fake()
    assert packet.reverse_outcome("Q1", ("yes", frozenset({"101"})), data) == estimate.LINKED
    assert packet.reverse_outcome("Q2", ("yes", frozenset({"101"})), data) == estimate.LINKED_ELSEWHERE
    assert packet.reverse_outcome("Q2", ("yes", frozenset({"130"})), data) == estimate.SILENT
    assert packet.reverse_outcome("Q2", ("yes", frozenset({"999"})), data) == estimate.NO_TWIN
    assert packet.reverse_outcome("Q2", ("?", frozenset()), data) == estimate.UNKNOWN


def test_addresses_and_bare_numbers_are_the_same_id():
    assert packet.numbers("https://myanimelist.net/anime/51215/X_2nd") == packet.numbers("51215") == ["51215"]
    assert packet.numbers("51215 51216") == ["51215", "51216"]


# --- Freezing ------------------------------------------------------------------------------------------------------------------------

def test_frozen_files_are_the_published_ones():
    assert packet.changed(data=False) == []
