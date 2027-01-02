"""Recurrent audit: each level means one thing, files carry no titles and another process writes the same bytes."""

import json
import os
import subprocess
import sys
from contextlib import closing

import pytest
from conftest import AT, fact, work

from anime_project import audit, consistency, inventory, projection, source


@pytest.fixture
def build(tmp_path):
    def make(records, name="catalog.sqlite"):
        path = tmp_path / name
        path.unlink(missing_ok=True)
        projection.build_index(source.product_records(records), path, AT)
        return path

    return make


def codes(path):
    with closing(audit.read_only(path)) as db:
        return {(f.code, f.source_id, f.other, f.detail) for f in inventory.findings(db)}


def test_contradictions_and_gaps(build, records):
    def link(other, kind):
        return fact("relation", other, {"follows": "P155", "followed_by": "P156"}[kind], kind)

    rows = [
        work("Q10", "Nova", date="2010-01-01", extra=[fact("season_count", "6", "P2437")]),
        work("Q11", "Nova season 4", date="2012-01-01", parent="Q10", ordinal=2),
        work("Q12", "Nova", date="2014-01-01", parent="Q10", ordinal=5),
        work("Q13", "Ten", date="2001-01-01", extra=[link("Q14", "follows"), link("Q14", "followed_by")]),
        work("Q14", "Ten II", date="2002-01-01", extra=[link("Q999", "follows")]),
        work("Q15", "Orbits season 2", date="2023-01-01"),
        work("Q16", "Nova", fmt="ova", date="2010-01-01"),
        work(
            "Q17", "Old", date="1970-01-01", total=9000, extra=[fact("end_date", "1985-01-01", "P582", "day")]
        ),
        work("Q18", "Undated"),
    ]
    found = codes(build(records | {r.source_id: r for r in rows}))
    assert {
        ("numbering_gap", "Q10", "", "1 3 4"),
        ("fewer_than_declared", "Q10", "", "2<6"),
        ("number_against_title", "Q11", "Q10", "2!=4"),
        ("relation_cycle", "Q13", "Q14", ""),
        ("relation_out_of_reach", "Q14", "Q999", "absent"),
        ("sequel_as_work", "Q15", "Q1", "2"),
        ("same_title_other_kind", "Q10", "Q16", "tv/ova"),
        ("fast_broadcast", "Q17", "", "9000/5480"),
        ("long_run_without_seasons", "Q17", "", "1970-1985"),
        ("same_title_undated", "Q18", "Q6", ""),
    } <= found


@pytest.mark.parametrize(
    "start,end,total,expected",
    [
        ("2020-01-08", "2021-03-30", 24, set()),  # one day of difference is a late-night schedule
        ("2020-02-01", "2021-03-30", 24, {"season_before_start"}),
        ("2020-01-07", "2020-03-25", 12, {"series_end_outdated", "series_episodes_outdated"}),
        ("2020-01-07", "2020-12-01", 13, {"season_after_end", "season_episode_sum"}),
        ("2020", "2020", None, {"series_end_outdated"}),
        ("2019", "2019", None, {"season_after_end"}),
    ],
)
def test_series_record_explained_or_reported(start, end, total, expected):
    def entry(eid, ordinal, first, last, episodes):
        return {"id": eid, "parent": ordinal and "s", "ordinal": ordinal, "premiere": first, "ending": last,
                "episodes": episodes, "declared_seasons": None}  # fmt: skip

    entries = {
        "s": entry("s", None, start, end, total),
        "a": entry("a", 1, "2020-01-07", "2020-03-25", 12),
        "b": entry("b", 2, "2021-01-06", "2021-03-31", 12),
    }
    assert {c.reason for c in consistency.check(entries)} == expected


def test_files_have_ids_only_and_every_code_is_explained(build, records, tmp_path):
    records["Q8"] = work("Q8", "Órbitas")
    result = inventory.write(build(records), tmp_path / "out")
    text = "".join(p.read_text(encoding="utf-8") for p in sorted((tmp_path / "out").iterdir()))
    assert "rbit" not in text.lower() and "New Light" not in text
    assert json.loads((tmp_path / "out" / "summary.json").read_text()) == result
    assert result["levels"] == {"error": 0, "warning": 1, "candidate": 0}
    assert "Dos fichas con un título" in text
    assert set(consistency.LEVELS) <= set(inventory.CODES)


def test_own_rule_broken_is_an_error(build, records):
    import sqlite3

    path = build(records)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM fact WHERE name='season_number' AND source_id='Q3'")
    with closing(audit.read_only(path)) as db:
        errors = {f.code for f in inventory.findings(db) if f.level == inventory.ERROR}
    assert errors == {"invalid_positions", "silent_inference"}


def test_changes_between_two_copies(build, records):
    before = build(records, "before.sqlite")
    records["Q3"] = work("Q3", "Orbits II", date="2024-01-10", total=9, parent="Q1", ordinal=3)
    records["Q8"] = work("Q8", "New")
    del records["Q7"]
    records["Q6"].attributes.append(fact("note_flag", "hybrid_item", "P31"))
    assert inventory.changes(before, build(records, "after.sqlite")) == {
        "added": 1,
        "recovered": {},
        "removed": [{"source_id": "Q6", "reason": "hybrid"}, {"source_id": "Q7", "reason": "absent"}],
        "moved": ["Q3"],
        "edited": {"title": 0, "premiere": 1, "ending": 0, "episodes": 0},
    }


def test_same_bytes_in_another_process(tmp_path):
    """Hash randomization changes the order of the sets between processes. It must not reach the results."""
    code = """
import sys; from pathlib import Path; sys.path.insert(0, 'tests/mvp')
from conftest import AT, sample_records, work
from anime_project import inventory, projection, source
rows = sample_records() | {f'Q{i}': work(f'Q{i}', f'Orbits season {i % 4}', parent='Q1') for i in range(20, 40)}
rows |= {f'Q{i}': work(f'Q{i}', 'Same', date='2020-01-01') for i in range(40, 46)}
out = Path(sys.argv[1]); out.mkdir()
projection.build_index(source.product_records(rows), out / 'c.sqlite', AT); inventory.write(out / 'c.sqlite', out)
import sqlite3; (out / 'dump.sql').write_text('\\n'.join(sqlite3.connect(out / 'c.sqlite').iterdump()), encoding='utf-8')
"""
    for seed in ("1", "2"):
        env = os.environ | {"PYTHONHASHSEED": seed}
        subprocess.run([sys.executable, "-c", code, str(tmp_path / seed)], env=env, check=True, timeout=60)
    names = ("findings.csv", "hidden.csv", "summary.json", "report.md", "dump.sql")
    for name in names:
        assert (tmp_path / "1" / name).read_bytes() == (tmp_path / "2" / name).read_bytes(), name
