"""Blind package and approval criteria, with invented titles and answers."""

import csv
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

import pytest

from anime_poc.poc2 import blind_audit as audit
from anime_poc.poc2 import review
from anime_poc.poc2.season_coverage import OWN, UNKNOWN
from anime_poc.report import read_csv, write_csv

ROOT = Path(__file__).parents[1]
CLASSES = {str(n): OWN if n <= 80 else UNKNOWN for n in range(1, 121)}
FINE = {"web_access": True, "saw_previous_answers": False}


def sheet():
    return [{**dict.fromkeys(audit.CASE, ""), "tid": t, "title": "架空", "class": "SECRET", "proposal": "SECRET", "notes": "SECRET"}
            for t in CLASSES]


def answers(wrong_proposals=0, wrong_coverages=0):
    """Rows 1-80 have a proposal. The first ones differ in the way that is asked for."""
    rows = []
    for tid, kind in CLASSES.items():
        proposal, coverage = ("work", "work") if kind == OWN else ("none", "none")
        if int(tid) <= wrong_proposals:
            proposal = "wrong"
        if int(tid) <= wrong_coverages:
            coverage = "spans"
        rows.append({"tid": tid, "proposal": proposal, "coverage": coverage, "other_record": "",
                     "evidence": "https://example.org", "confidence": "high", "notes": ""})
    return rows


def met(**changes):
    return [r["met"] for r in audit.criteria("x", answers(), answers(**changes))]


def test_the_package_has_six_batches_and_only_the_columns_of_the_case():
    files = audit.package_files(sheet(), "x")
    assert "SECRET" not in "".join(files.values())
    seen = []
    for n in range(1, 7):
        cases, blank = (list(csv.DictReader(io.StringIO(files[f"{d}/batch_{n}.csv"]))) for d in ("cases", "answers"))
        assert len(cases) == 20 and [r["tid"] for r in cases] == [r["tid"] for r in blank]
        assert not any(r[c] for r in blank for c in audit.ANSWER)
        seen += [r["tid"] for r in cases]
    assert seen == list(CLASSES)


def test_the_package_is_reproducible():
    one, two = (audit.zip_bytes(audit.package_files(sheet(), "x")) for _ in range(2))
    assert one == two and "season-review/INSTRUCTIONS.md" in zipfile.ZipFile(io.BytesIO(one)).namelist()


def test_the_definitions_are_those_of_the_human_guide():
    guide, text = ((ROOT / "docs/poc2" / n).read_text(encoding="utf-8") for n in ("REVIEW_GUIDE.md", "AUDIT_INSTRUCTIONS.md"))
    rules = guide[guide.index("## 1."):guide.index("## Qué haremos")].splitlines()
    kept = [x for x in rules if x.startswith(("|", "- ", "Juzga", "Si `proposal`")) and not x.startswith("- **Minutos")]
    assert len(kept) > 18
    assert [x for x in kept if x not in text.splitlines()] == []


def test_the_instructions_do_not_condition_the_reviewer():
    text = (ROOT / "docs/poc2/AUDIT_INSTRUCTIONS.md").read_text(encoding="utf-8") + audit.PROMPT
    assert not re.search(r"95|agente|umbral|anime-data-poc|Joaqu|PoC|Annict|season_labels|clase B|chatgpt|claude", text, re.I)


def test_each_threshold_is_the_original_one():
    assert met() == [1, 1, 1]
    assert met(wrong_proposals=4) == [1, 1, 1]
    assert met(wrong_proposals=5) == [1, 0, 1]  # 115 of 120, but 75 of 80
    assert met(wrong_proposals=7) == [0, 0, 1]
    assert met(wrong_coverages=6) == [1, 1, 1] and met(wrong_coverages=7) == [1, 1, 0]


def test_an_unsure_answer_is_a_disagreement():
    rows = answers()
    for r in rows[:7]:
        r["coverage"] = "?"
    assert [r["met"] for r in audit.criteria("x", answers(), rows)] == [1, 1, 0]


@pytest.mark.parametrize("change", [{"evidence": "lo sé"}, {"confidence": ""}, {"proposal": ""}, {"proposal": "none"},
                                    {"proposal": "same"}, {"coverage": "own"}, {"coverage": "?"}, {"tid": "2"}])
def test_an_incomplete_or_contradictory_audit_is_not_valid(change):
    rows = answers()
    assert not audit.invalid(rows, FINE, CLASSES)
    rows[0].update(change)
    assert audit.invalid(rows, FINE, CLASSES)


@pytest.mark.parametrize("declaration", [{}, {**FINE, "web_access": None}, {**FINE, "saw_previous_answers": True}])
def test_independence_and_web_access_must_be_declared(declaration):
    assert audit.invalid(answers(), declaration, CLASSES)


def deliver(root, who, rows):
    for n in range(6):
        write_csv(root / "returned" / who / f"batch_{n + 1}.csv", rows[n * 20:n * 20 + 20])
    (root / "returned" / who / "declaration.json").write_text(json.dumps(FINE), encoding="utf-8")


def test_nothing_is_compared_until_both_are_valid_and_both_must_pass(tmp_path, monkeypatch):
    labels = tmp_path / "private" / "original_answers.csv"
    write_csv(labels, answers())
    monkeypatch.setattr(audit, "LABELS", labels)
    deliver(tmp_path, "claude", answers())
    with pytest.raises(SystemExit, match="nothing has been compared"):
        audit.compare(tmp_path, CLASSES)
    assert not (tmp_path / "private/differences.csv").exists()
    deliver(tmp_path, "chatgpt", answers(wrong_coverages=7))
    tables, _, passed = audit.compare(tmp_path, CLASSES)
    assert not passed and [r["met"] for r in tables["criteria"]] == [1, 1, 1, 1, 1, 0]
    assert len(read_csv(tmp_path / "private/differences.csv")) == 7
    deliver(tmp_path, "chatgpt", answers(wrong_coverages=6))
    assert audit.compare(tmp_path, CLASSES)[2]


def test_the_criteria_are_frozen():
    """They were written before the audit. A change has to be declared outside these files."""
    published = (ROOT / "results/poc2/ai_audit_sha256.txt").read_text(encoding="utf-8")
    for name in ("docs/poc2/AUDIT_CRITERIA.md", "docs/poc2/AUDIT_INSTRUCTIONS.md", "docs/poc2/REVIEW_GUIDE.md",
                 "src/anime_poc/poc2/blind_audit.py", "src/anime_poc/poc2/review.py", "data/validation/poc2/season_labels_v2.csv"):
        content = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
        assert f"{hashlib.sha256(content).hexdigest()}  {name}" in published, name


def test_the_original_answers_have_120_rows_and_40_without_proposal():
    rows = read_csv(audit.LABELS)
    assert (len(rows), sum(r["proposal"] == review.NO_PROPOSAL for r in rows)) == (120, 40)
