import copy
import json
import sqlite3
from pathlib import Path

import pytest

from anime_poc.poc2.model import ask, broken_rules, check_case, create, load_case

FILE = Path(__file__).parents[1] / "data" / "validation" / "poc2" / "model_cases.json"
CASES = {c["id"]: c for c in json.loads(FILE.read_text(encoding="utf-8"))["cases"]}


@pytest.mark.parametrize("name", CASES)
def test_hard_real_case(name):
    assert check_case(CASES[name]) == []


def test_there_are_enough_cases():
    assert len(CASES) >= 20  # plan, E4


def test_a_wrong_expectation_is_reported():
    case = copy.deepcopy(CASES["split-cour"])
    case["nodes"][3]["episodes"] = 11
    assert check_case(case) == ["episode_total(s1): expected [25], got [24]"]


def node(**kw):
    return {"id": "x", "kind": "season", "parent": "s", "ordinal": 1, **kw}


BASE = [{"id": "f", "kind": "franchise"}, {"id": "s", "kind": "series", "parent": "f"}, node(id="s1")]


@pytest.mark.parametrize("extra", [
    node(),  # two seasons with number 1
    node(ordinal=None),  # season without number
    node(ordinal=2, parent="f"),  # season straight under a franchise
    node(ordinal=2, parent="s1"),  # season inside a season: must be a part
    node(ordinal=2, parent="missing"),
    node(kind="series", ordinal=None, parent=None),  # series outside any franchise
    node(kind="part", parent="s"),
    node(ordinal=2, ids=[["mal", "1", "exact"], ["mal", "1", "exact"]]),
])
def test_impossible_structures_are_refused(extra):
    assert check_case({"id": "bad", "nodes": [*BASE, extra], "expected": []})[0].startswith("cannot be represented")


def test_one_external_id_cannot_be_exact_for_two_nodes():
    nodes = [*BASE, node(id="s2", ordinal=2, ids=[["mal", "1", "exact"]]), node(id="s3", ordinal=3, ids=[["mal", "1", "exact"]])]
    assert "UNIQUE" in check_case({"id": "bad", "nodes": nodes, "expected": []})[0]
    nodes[-1]["ids"][0][2] = "covers_more"
    assert check_case({"id": "ok", "nodes": nodes, "expected": []}) == []


@pytest.mark.parametrize(("change", "rule"), [
    ({"nodes": [*BASE[:2], node(id="s1", episodes=3), {"id": "p", "kind": "part", "parent": "s1", "ordinal": 1}]},
     "episodes_in_season_and_in_its_parts"),
    ({"nodes": [*BASE, {"id": "e", "kind": "series", "parent": "f"}]}, "empty_series"),
    ({"relations": [["s1", "continues", "s2"], ["s2", "continues", "s1"]],
      "nodes": [*BASE, node(id="s2", ordinal=2)]}, "sequel_loop"),
    ({"releases": [{"id": "r", "node": "s1", "kind": "first", "start": "2020-05-01", "end": "2020-04"}]},
     "ends_before_it_starts"),
    ({"redirects": {"a": "s1", "s": "s1"}}, "live_node_also_redirected"),
])
def test_rules_find_bad_data(change, rule):
    conn = create()
    load_case(conn, {"id": "bad", "nodes": BASE, "expected": [], **change})
    assert rule in broken_rules(conn)


def test_every_value_has_provenance():
    conn = create()
    load_case(conn, CASES["titles-and-merged-duplicate"])
    for table in ("title", "release", "external_id"):
        assert conn.execute(f"SELECT count(*) FROM {table} LEFT JOIN claim ON claim.id=claim_id "
                            "WHERE provider IS NULL OR license_id IS NULL OR field IS NULL").fetchone() == (0,)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO title VALUES ('s', 'x', 'en', NULL, NULL, 'alias', NULL)")


def test_the_same_question_can_have_no_answer():
    conn = create()
    load_case(conn, {"id": "x", "nodes": BASE, "expected": []})
    assert ask(conn, "first_shown", "s1") == [] and ask(conn, "title_for", "s1", "en") == []
