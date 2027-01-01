"""Closing with one audit, with invented answers. The frozen comparison is tested in test_blind_audit.py."""

import hashlib

import pytest
from test_blind_audit import CLASSES, FINE, answers, deliver

from anime_poc.poc2 import audit_closing as closing
from anime_poc.poc2 import blind_audit
from anime_poc.report import write_csv


def resolution(tid, supported="auditor", proposal="work", coverage="work", other=""):
    return {"tid": tid, "supported": supported, "cause": "x", "impact": "x", "reason": "x",
            "proposal": proposal, "coverage": coverage, "other_record": other}


def prepared(root, rows):
    path = root / "private" / "original_answers.csv"
    write_csv(path, answers())
    deliver(root, "claude", rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_one_valid_audit_can_be_read_but_the_frozen_comparison_still_needs_two(tmp_path, monkeypatch):
    published = prepared(tmp_path, answers(wrong_coverages=3))
    original, audit, declaration = closing.load(tmp_path, "claude", CLASSES, published)
    assert len(original) == len(audit) == 120 and declaration == FINE
    monkeypatch.setattr(blind_audit, "LABELS", tmp_path / "private" / "original_answers.csv")
    with pytest.raises(SystemExit, match="nothing has been compared"):
        blind_audit.compare(tmp_path, CLASSES)


def test_it_refuses_an_invalid_audit_and_changed_original_answers(tmp_path):
    rows = answers()
    rows[0]["evidence"] = ""
    published = prepared(tmp_path, rows)
    with pytest.raises(SystemExit, match="not valid"):
        closing.load(tmp_path, "claude", CLASSES, published)
    with pytest.raises(SystemExit, match="frozen"):
        closing.load(tmp_path, "claude", CLASSES, "another hash")


def test_kappa_discounts_chance():
    assert closing.kappa([("a", "a"), ("b", "b")]) == 1
    assert closing.kappa([("a", "a"), ("a", "b"), ("b", "a"), ("b", "b")]) == 0
    assert closing.kappa([("a", "a")] * 5) is None


def test_agreement_leaves_out_the_rows_without_a_proposal():
    audit = answers(wrong_proposals=5)
    rows = closing.agreement_by(answers(), audit, {"all": dict.fromkeys(CLASSES, "all")})
    assert [(r["question"], r["same"], r["rows"]) for r in rows] == [("proposal", 75, 80), ("coverage", 120, 120)]


def test_every_disagreement_is_resolved_once_and_open_means_unsure():
    different = closing.disagreements(answers(), answers(wrong_proposals=2))
    assert different == {"1", "2"}
    good = [resolution("1"), resolution("2", "open", "?", "?"), resolution("9", "neither", "work", "own", "Q1")]
    assert closing.check_resolutions(good, different) == []
    for bad in (good[1:], [*good, good[0]], [good[0], resolution("2", "open"), good[2]], [*good[:2], resolution("9")],
                [resolution("1", "neither"), *good[1:]], [{**good[0], "reason": ""}, *good[1:]]):
        assert closing.check_resolutions(bad, different)


def test_the_scenarios_do_not_touch_the_original_nor_the_audit():
    first, second = answers(), answers(wrong_proposals=2)
    before = [dict(r) for r in first], [dict(r) for r in second]
    got = closing.scenarios(first, second, [resolution("1", proposal="same", coverage="own"), resolution("2", "open", "?", "?")])
    value = {name: [r["proposal"] for r in rows[:3]] for name, rows in got.items()}
    assert value == {"original": ["work"] * 3, "auditor": ["wrong", "wrong", "work"], "resolved": ["same", "?", "work"],
                     "resolved_open_as_original": ["same", "work", "work"], "resolved_open_as_auditor": ["same", "wrong", "work"]}
    assert (first, second) == before


def test_a_right_proposal_is_a_known_work_whatever_else_was_found_outside():
    rows = [resolution("1", coverage="own", other="https://x/Q1"), resolution("2", coverage="own", other="https://x/Q2"),
            resolution("3", proposal="none", other="https://x/Q1")]
    got = closing.seen_from_our_data(rows, {"Q2"})
    assert [(r["coverage"], r["other_record"][-2:]) for r in got] == [("work", ""), ("own", "Q2"), ("work", "Q1")]
    assert closing.hidden_records(rows, dict.fromkeys("123", "B_series_only"), {"Q2"}) == {"in_our_data": 1, "outside_our_classes": 1}

