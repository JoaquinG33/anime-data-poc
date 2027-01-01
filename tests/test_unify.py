"""Unified catalogue with invented works: what is joined, what is left in doubt and what happens to the ids."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from anime_poc.models import SEASON, WORK, Attribute, SourceRecord
from anime_poc.poc2 import catalogue_db, competitive, formats, maintenance, merge_eval, unify
from anime_poc.poc2.references import IdMap

ROOT = Path(__file__).resolve().parents[1]
LICENCE = {"annict": "annict-api", "madb": "madb", "wikidata": "cc0-1.0"}


def rec(provider, sid, title, start="", fmt="tv", *, level=WORK, quarter="", mal="", episodes=0, seasons=0, parent="", reading=""):
    add = []
    if title:
        add.append(("title_ja", title, None))
    if reading:
        add.append(("title_kana", reading, None))
    if start:
        add.append(("start_date", start, {10: "day", 7: "month", 4: "year"}[len(start)]))
    if quarter:
        add.append(("note_flag", quarter, "broadcast_quarter"))
    for name, value in (("episode_count", episodes), ("season_count", seasons)):
        if value:
            add.append((name, str(value), None))
    if mal:
        add.append(("external_id", mal, "myanimelist"))
    if parent:
        add.append(("relation", parent, "part_of_series"))
    add.append(("format", fmt, None))
    return SourceRecord(provider, sid, level, fmt, "u", "v", "now", [
        Attribute(n, v, qualifier=q, source_field="title" if n == "title_ja" else n, license_id=LICENCE[provider]) for n, v, q in add])


def build(*records, **options):
    by: dict = {"annict": {}, "madb": {}, "wikidata": {}}
    for r in records:
        by[r.provider][r.source_id] = r
    return unify.build(by, {}, **options)


def together(c, *nodes):
    return len({c.registry.owner[n] for n in nodes}) == 1


A, M, W = ("annict", "1"), ("madb", "C1"), ("wikidata", "Q1")


def test_same_title_and_quarter_are_joined():
    c = build(rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring"), rec("madb", "C1", "銀の森の 約束", "2020-04-05"),
              rec("wikidata", "Q1", "銀の森の約束", "2020-04-05"))
    assert together(c, A, M, W) and len(c.units) == 1
    assert c.units[0].value("start_date").value == "2020-04-05" and not c.units[0].missing


@pytest.mark.parametrize("other, reason", [
    (rec("madb", "C1", "銀の森の約束", "2020-11-05"), "premieres months apart"),
    (rec("madb", "C1", "銀の森の約束", "2020-04-05", "movie"), "format tv/movie"),
    (rec("madb", "C1", "銀の森の約束"), None),  # nobody else uses that name: the date may be missing
    (rec("madb", "C1", "銀の森の約束", "1999-04-05"), None),
])
def test_doubts_are_not_joined(other, reason):
    c = build(rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring"), other)
    reasons = [r for t in c.ties for r in t.reasons]
    assert together(c, A, M) is (other.first("start_date") is None)
    assert reason is None or reason in reasons


def test_an_id_does_not_beat_a_contradicting_date():
    c = build(rec("annict", "1", "赤い灯台", "2020", quarter="2020-spring", mal="7"), rec("wikidata", "Q1", "赤い灯台", "2012-04-05", mal="7"))
    assert not together(c, A, W) and "id contradicted by the date" in unify.queue(c)[0].reasons


def test_a_page_for_the_whole_series_is_never_a_season():
    whole = rec("wikidata", "Q1", "青い海の竜", "2018-04-01", seasons=2, mal="1")
    c = build(whole, rec("annict", "1", "青い海の竜", "2018", quarter="2018-spring", mal="1"),
              rec("annict", "2", "青い海の竜 第2期", "2020", quarter="2020-spring", mal="2"))
    assert W not in c.registry.owner and len(c.units) == 2
    (sid, inside), = c.series.items()
    assert c.series_nodes[sid] == [W] and len(inside) == 2


def test_two_works_that_claim_one_page_reveal_a_series():
    c = build(rec("wikidata", "Q1", "青い海の竜", "2018-04-01", mal="1"), rec("annict", "1", "青い海の竜", "2018", quarter="2018-spring", mal="1"),
              rec("annict", "2", "青い海の竜", "2018", quarter="2018-autumn", mal="1"))
    assert c.evidence[W] == "its ids name several works of another source"


@pytest.mark.parametrize("title, joined", [
    ("銀の森の約束 SILVER PROMISE", True), ("銀の森の約束 第2期", False), ("ミニ 銀の森の約束 スペシャル", False)])
def test_similar_titles_need_the_same_season_and_kind(title, joined):
    c = build(rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring"), rec("madb", "C1", title, "2020-04-05"))
    assert together(c, A, M) is joined


def test_two_equally_close_titles_go_to_a_person():
    c = build(rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring"), rec("madb", "C1", "銀の森の約束 前編", "2020-04-05"),
              rec("madb", "C2", "銀の森の約束 後編", "2020-04-05"))
    assert not together(c, A, M) and not together(c, A, ("madb", "C2")) and unify.queue(c)


def test_two_records_of_one_source_never_share_a_unit():
    c = build(rec("annict", "1", "赤い灯台", "2020", quarter="2020-spring", mal="7"), rec("annict", "2", "赤い灯台", "2020", quarter="2020-spring"),
              rec("madb", "C1", "赤い灯台", "2020-04-05"), rec("wikidata", "Q1", "赤い灯台", "2020-04-05", mal="7"))
    assert all(len({n[0] for n in u.nodes}) == len(u.nodes) for u in c.units)


def test_every_value_keeps_its_origin_and_conflicts_are_listed():
    c = build(rec("annict", "1", "赤い灯台", "2020", quarter="2020-spring", episodes=12), rec("madb", "C1", "赤い灯台", "2020-04-05", episodes=13),
              rec("wikidata", "Q1", "赤い灯台", "2020-04-06", episodes=13))
    unit, = c.units
    assert set(unit.conflicts) == {("start_date", "another day"), ("episode_count", "different")}
    assert unit.value("episode_count").value == "13"  # two sources against one
    assert len([f for f in unit.facts if f.attribute.name == "episode_count"]) == 3
    assert all(f.attribute.license_id == LICENCE[f.node[0]] for f in unit.facts)


def test_a_latin_official_title_counts_as_title():
    r = rec("annict", "1", "", "2020-04-05")
    r.attributes.append(Attribute("title_alt", "RED TOWER", source_field="title", license_id="x"))
    assert build(r).units[0].missing == []


def test_input_order_does_not_matter_and_the_file_comes_back(tmp_path):
    rs = [rec("annict", str(n), f"架空の物語その{n}", "2020", quarter="2020-spring") for n in range(1, 9)]
    rs += [rec("madb", f"C{n}", f"架空の物語その{n}", "2020-04-05") for n in range(3, 12)]
    one, two = build(*rs), build(*reversed(rs))
    for name, c in (("a", one), ("b", two)):
        catalogue_db.write(tmp_path / f"{name}.sqlite", c)
    assert catalogue_db.fingerprint(tmp_path / "a.sqlite") == catalogue_db.fingerprint(tmp_path / "b.sqlite")
    assert catalogue_db.registries(tmp_path / "a.sqlite") == (one.registry, one.series_registry)
    assert catalogue_db.registries(tmp_path / "none.sqlite") == (unify.Registry(), unify.Registry())


def test_a_failed_write_keeps_the_previous_catalogue(tmp_path):
    path = tmp_path / "c.sqlite"
    catalogue_db.write(path, build(rec("madb", "C1", "赤い灯台", "2020-04-05")))
    before = catalogue_db.fingerprint(path)
    broken = build(rec("madb", "C1", "赤い灯台", "2020-04-05"))
    broken.units.append(broken.units[0])  # repeated key
    with pytest.raises(Exception):
        catalogue_db.write(path, broken)
    assert catalogue_db.fingerprint(path) == before


def test_when_the_source_merges_two_records_the_old_id_leads_to_the_survivor():
    old, new = rec("wikidata", "Q1", "赤い灯台", "2020-04-05"), rec("wikidata", "Q2", "Red Tower film", "2021-04-05", "movie")
    first = build(old, new)
    gone = first.registry.owner[W]
    lost = build(new, registry=first.registry)
    assert lost.registry.redirects[gone] == ""
    told = build(new, registry=first.registry, moved={W: ("wikidata", "Q2")})
    now = told.registry.owner["wikidata", "Q2"]
    assert told.registry.redirects.get(gone, gone) == now and told.registry.redirects.get(first.registry.owner["wikidata", "Q2"], now) == now


def test_a_correction_does_not_split_what_was_joined():
    annict, madb = rec("annict", "1", "赤い灯台", "2020", quarter="2020-spring"), rec("madb", "C1", "赤い灯台", "2020-04-05")
    first = build(annict, madb)
    odd = rec("madb", "C1", "赤い灯台", "2016-04-05")
    assert not together(build(annict, odd), A, M)  # from scratch they would stay apart
    later = build(annict, odd, registry=first.registry)
    assert later.registry.owner == first.registry.owner and unify.queue(later)[0].status == unify.KEPT
    assert ("start_date", "another year") in later.units[0].conflicts


def year(n):
    return [rec("annict", str(k), f"架空の物語その{k}", "2020", quarter="2020-spring", episodes=12) for k in range(1, 40)] + [
        rec("madb", f"C{k}", f"架空の物語その{k}", "2020-04-05") for k in range(1, 40)] + [
        rec("annict", str(k), f"新しい冒険{k}", f"2021-{(k - 40) % 12 + 1:02}-10", episodes=12) for k in range(40, 40 + n)]


def records(*rs):
    out: dict = {"annict": {}, "madb": {}}
    for r in rs:
        out[r.provider][r.source_id] = r
    return out


def test_replay_adds_each_work_in_its_month():
    rows, state = maintenance.replay(records(*year(24)), {}, 2021 * 12)
    assert [r["records_added"] for r in rows] == [2] * 12 and rows[-1]["units"] == 39 + 24
    assert not any(r["ids_without_destination"] or r["records_moved_to_another_id"] for r in rows)


def test_invented_events_are_repeatable_and_leave_no_id_behind():
    rates = maintenance.Rates({"start_date": 0.3, "title_ja": 0.3}, 0.3, 0.3)
    run = lambda rates=rates, **o: maintenance.synthetic(records(*year(24)), {}, 2021 * 12, rates, [1, -1], 1, **o)[0]  # noqa: E731
    drop = lambda rows: [{k: v for k, v in r.items() if k != "seconds"} for r in rows]  # noqa: E731
    rows = run()
    assert drop(rows) == drop(run()) and sum(r["corrections"] for r in rows) and sum(r["merges"] for r in rows)
    assert not any(r["ids_without_destination"] for r in rows)
    down = run(rates.times(0), outage={"annict": {5}})
    assert down[4]["new_units"] == 0 and down[5]["new_units"] == 4  # it catches up


def test_losing_a_source_keeps_the_ids_of_the_rest():
    rs = records(*year(0))
    rows = {r["sources"]: r for r in maintenance.without(rs, unify.build(rs, {}), {}, 2020)}
    assert rows["without_annict"]["units_lost"] == 0 == rows["without_madb"]["units_lost"]
    assert rows["without_annict"]["records_with_another_id_when_it_returns"] == 0
    assert all(r["ids_without_destination"] == 0 for r in rows.values())


def test_the_queue_grows_when_there_are_not_enough_hours():
    rows = [{"month": m, "new_doubts": 60, "new_serious_conflicts": 0, "new_units": 0} for m in (1, 2)]
    few, many = (maintenance.workload(rows, 0, 10, 0, h) for h in (1, 10))
    assert few[1]["hours_waiting"] > few[0]["hours_waiting"] > 0 == many[1]["hours_waiting"]


def test_merge_validation_counts_errors_and_missed_twins(monkeypatch):
    monkeypatch.setattr(merge_eval, "held_out", lambda sid: True)
    c = build(rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring"), rec("madb", "C1", "銀の森の約束", "2020-04-05"),
              rec("annict", "2", "赤い灯台", "2020", quarter="2020-spring"), rec("madb", "C2", "赤色灯台の謎", "2020-04-05"))
    drawn = merge_eval.draw(c, set())
    assert sorted(drawn) == [("alone", ("annict", "2")), ("joined", A)]
    score = {(r["stratum"], r["metric"]): r["ok"] for r in merge_eval.score(drawn, c, {(A, M): "different", (("annict", "2"), ("madb", "C2")): "same"})}
    assert score["joined", "joined_pairs_are_the_same_work"] == 0
    assert score["alone", "records_with_a_twin_left_apart"] == 1
    by = {"annict": {"1": rec("annict", "1", "銀の森の約束", "2020", quarter="2020-spring")}, "madb": {"C1": rec("madb", "C1", "銀の森の約束", "2020-04-05")}}
    c = unify.build(by, {})
    text = merge_eval.sheet([("joined", A)], merge_eval.candidates([("joined", A)], c, by), by)
    assert "銀の森の約束" in text and "joined" not in text


@pytest.mark.parametrize("present, complete, expected", [
    (0.95, 0.90, "competes"), (0.94, 0.99, "acceptable_with_notice"), (0.99, 0.89, "acceptable_with_notice"),
    (0.99, 0.74, "do_not_include_yet"), (0.84, 1, "do_not_include_yet")])
def test_reading_of_the_comparison(present, complete, expected):
    assert competitive.reading(present, complete) == expected


def test_comparison_counts_only_japanese_stories():
    def entry(mal, tags, kind="TV"):
        return formats.Entry(mal, kind, 2021, {mal}, {mal}, tags, set(), ["架空の話"], 1400, False)

    entries = [entry("1", {"japanese production"}), entry("2", {"japanese production"}), entry("3", {"chinese production"}),
               entry("4", {"japanese production", "music"}, "ONA")]
    formats.classify(entries)
    entries[3].content = "music_video"
    by = {"annict": {"1": rec("annict", "1", "架空の話", "2021-04-05", mal="1")}}
    rows, verdicts = competitive.measure(entries, unify.build(by, {}), by, IdMap(set(), {}, {}, {}))
    assert [(v["type"], v["works"], v["present"], v["title_type_and_day"]) for v in verdicts] == [("TV", 2, 0.5, 1.0)]


@pytest.mark.parametrize("a, b, reason", [
    (dict(title="銀の森の約束 第1話「朝」"), dict(title="銀の森の約束"), "only one is a single episode"),
    (dict(title="銀の森の約束", episodes=12), dict(title="銀の森の約束", episodes=25), "the other one is much longer"),
    (dict(title="銀の森の約束", episodes=25), dict(title="銀の森の約束", episodes=12), None),  # the count of the other source is just wrong
])
def test_a_part_is_not_the_whole(a, b, reason):
    c = build(rec("annict", "1", start="2020-04-05", mal="7", **a), rec("wikidata", "Q1", start="2020-04-05", mal="7", **b))
    assert together(c, A, W) is (reason is None)
    assert reason is None or reason in unify.queue(c)[0].reasons


def test_the_year_is_enough_when_nobody_else_uses_the_name():
    year = rec("wikidata", "Q1", "銀の森の約束", "2020", "movie")
    one = rec("annict", "1", "銀の森の約束", "2020", "movie", quarter="2020-spring")
    assert together(build(one, year), A, W)
    c = build(one, year, rec("annict", "2", "銀の森の約束", "1987", "movie", quarter="1987-spring"))
    assert not together(c, A, W) and "only the year is known" in unify.queue(c)[0].reasons


def test_annict_has_no_type_for_specials():
    c = build(rec("annict", "1", "銀の森の約束", "2020-04-05"), rec("wikidata", "Q1", "銀の森の約束", "2020-04-05", "special"))
    assert together(c, A, W) and c.units[0].value("format").value == "special"


def test_the_measured_rule_has_not_changed():
    """A different rule needs a new blind sample: see docs/poc2/EXTENSION.md."""
    code = (ROOT / "src/anime_poc/poc2/unify.py").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(code).hexdigest() in (ROOT / "results/poc2/unify_rule_sha256.txt").read_text(encoding="utf-8")


def test_cross_check_uses_ids_that_the_rules_do_not_read():
    def with_anilist(r, value):
        return SourceRecord(r.provider, r.source_id, r.level, r.format, r.url, r.dataset_version, r.retrieved_at, [
            *r.attributes, Attribute("external_id", value, qualifier="anilist", source_field="P8729", license_id="cc0-1.0")])

    records = {"annict": {}, "madb": {}, "wikidata": {}}
    for n, title in (("1", "銀の森の約束"), ("2", "赤い灯台の夏")):
        records["annict"][n] = rec("annict", n, title, "2020-04-05", mal=n)
        records["wikidata"]["Q" + n] = with_anilist(rec("wikidata", "Q" + n, title, "2020-04-05"), "10" + n)
    site = "https://{}/anime/{}".format
    entries = [{"sources": [site("anilist.co", "101"), site("myanimelist.net", "1")]},
               {"sources": [site("anilist.co", "102"), site("myanimelist.net", "9")]}]
    rows = {(r["stratum"], r["metric"]): (r["ok"], r["total"]) for r in merge_eval.cross_check(unify.build(records, {}), records, entries)}
    assert rows == {("joined_by_title_only", "pairs_that_can_be_checked"): (2, 2),
                    ("joined_by_title_only", "confirmed_by_ids_the_rules_never_read"): (1, 2)}


def test_every_run_gives_the_same_file(tmp_path):
    """Python orders sets differently in every process: the reasons of the links changed although the units did not."""
    script = """
import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1])
from test_unify import rec, build, unify, catalogue_db
from anime_poc.models import Attribute
records = []
for n in range(12):  # two titles that lead to two records, for two different reasons
    a = rec("annict", str(n), f"銀の森の約束と{n}番目の灯台", "2020-04-05", reading="ぎんのもり" + "あいうえおかきくけこさし"[n])
    a.attributes.append(Attribute("title_alt", f"赤い海の{n}番目の星空", source_field="alias", license_id="annict-api"))
    w = rec("wikidata", f"Q{n}", f"赤い海の{n}番目の星空", "2020-04-05")
    m = rec("madb", f"C{n}", f"銀の森の約束と{n}番目の灯台", "2020-04-05", reading="ぎんのもり" + "あいうえおかきくけこさし"[n])
    records += [a, w, m]
c = build(*records)
catalogue_db.write(Path(sys.argv[2]), c, unify.queue(c))
print(catalogue_db.fingerprint(Path(sys.argv[2])))
"""
    runs = [subprocess.Popen([sys.executable, "-c", script, str(ROOT / "tests"), str(tmp_path / f"{seed}.sqlite")], text=True,
                             stdout=subprocess.PIPE, env={**os.environ, "PYTHONHASHSEED": str(seed), "PYTHONUTF8": "1"}) for seed in range(4)]
    assert len({r.communicate(timeout=60)[0] for r in runs}) == 1 and all(r.returncode == 0 for r in runs)
