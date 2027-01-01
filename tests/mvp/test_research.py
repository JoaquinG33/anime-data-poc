"""Follow-up tools only. Fixtures cannot read or change frozen labels or real answers."""

from dataclasses import replace

import pytest
from conftest import AT, work

from anime_poc.poc2.references import Listing
from anime_poc.providers.annict import AnnictProvider
from scripts import check_research as checks


def test_packet_has_no_answers_no_formula_cells_and_no_overwrites(tmp_path):
    chosen = [{"tid": "900", "year": 2025, "provider": "wikidata", "source_id": "Q1"}]
    listings = {"900": Listing("900", "=test", "", "1", 2025, 3, None, None, "  +test", 0, "")}
    rows = checks.packet_rows(chosen, listings, {"wikidata": {"Q1": work("Q1", "@test", date=None)}})
    (row,) = rows
    assert row["title"] == "'=test" and row["channel"] == "'  +test" and row["candidate_title"] == "'@test"
    assert not any(row[k] for k in ("verdict", "minutes", "notes", "episodes", "candidate_start"))
    assert row["broadcast_start"] == "2025-03" and "class" not in row
    path = tmp_path / "blind.csv"
    checks.write_packet(path, rows)
    assert checks.read_csv(path) == rows
    with pytest.raises(FileExistsError):
        checks.write_packet(path, rows)
    with pytest.raises(ValueError, match="pendiente"):
        checks.read_answers(chosen, path)
    listings["900"].year = 2024
    with pytest.raises(ValueError, match="cambiado"):
        checks.packet_rows(chosen, listings, {})


def test_wrong_baseline_or_selection_never_draws_replacements(tmp_path, monkeypatch):
    table = tmp_path / "other.csv"
    table.write_text("tid,year\n1,2001\n", encoding="utf-8")
    monkeypatch.setattr(checks, "TABLE", table)
    with pytest.raises(ValueError, match="difiere"):
        checks.baseline()
    with pytest.raises(ValueError, match="selección"):
        checks.selection([])


@pytest.mark.parametrize("minutes", ["", "0", "nan", "Infinity", "-2", "abc"])
def test_empty_and_invalid_times_do_not_pass(minutes, tmp_path):
    path = tmp_path / "answers.csv"
    path.write_text(f"tid;verdict;minutes;notes\n10;?;{minutes};test\n", encoding="utf-8")
    with pytest.raises(ValueError, match="positivo"):
        checks.read_answers([{"tid": "10"}], path)
    with pytest.raises(ValueError, match="identificador"):
        checks.read_answers([{"tid": "11"}], path)


def test_synthetic_scoring_separates_class_accuracy_and_agreement(tmp_path):
    chosen = [{"tid": k, "class": v} for k, v in checks.TRUE_CLASS.items()]
    path = tmp_path / "tiny.csv"
    path.write_text("tid;verdict;minutes;notes\nA;A;0,5;test\nB;?;2;test\nC;B;1;test\n", encoding="utf-8")
    parsed = checks.read_answers(chosen, path)
    labels = [{"tid": k, "true_class": v} for k, v in (("A", "A"), ("B", "B"), ("C", "B"))]
    result = checks.score(chosen, parsed, labels)
    assert result["undecided"] == 1 and result["matches_agent"] == 2
    assert not result["agent_agreement_at_least_95_percent"]
    assert [g["correct"] for g in result["by_predicted_class"].values()] == [1, 0, 0]
    assert result["minutes"] == {"mean": 1.17, "median": 1.0, "total": 3.5}


def annict(sid, tid, **changes):
    data = {
        "annictId": sid,
        "title": "Example",
        "media": "TV",
        "syobocalTid": tid,
        "seasonYear": 2025,
        **changes,
    }
    return AnnictProvider().parse_work(data, AT)


def test_annict_exact_and_year_only_counts_keep_unlinked_and_ambiguous_in_denominator():
    frame = [{"tid": str(i)} for i in range(1, 7)]
    rows = [
        annict(101, 1),
        annict(102, 2, programs={"nodes": [{"startedAt": "2025-01-05T12:00:00Z"}]}),
        annict(103, 3),
        annict(104, 3),
        annict(105, 4, media="OTHER"),
        annict(106, 5, seasonYear=None),
    ]
    result = checks.measure_annict(frame, {r.source_id: r for r in rows})
    assert result["reference_seasons"] == 6
    assert result["counts"] == {
        "direct": 4,
        "unlinked": 1,
        "ambiguous": 1,
        "title": 4,
        "format": 3,
        "date": 3,
        "all_three": 2,
        "all_three_day": 1,
        "tv_all_three": 2,
    }
    assert not any(result["at_least_95_percent"].values())
    assert result["percent_of_reference"]["all_three"] == 33.33
    assert "Example" not in str(result)


def test_annict_boundary_exact_counts_and_no_deduction_from_id_maps():
    frame = [{"tid": str(i)} for i in range(20)]
    records = {str(i): annict(i, i + 1) for i in range(1, 20)}
    records["1"] = annict(1, 1)
    records["19"] = annict(19, 2)
    report = checks.measure_annict(frame, records)
    assert report["counts"]["direct"] == 19
    assert report["at_least_95_percent"]["all_three"]
    assert not report["at_least_95_percent"]["all_three_day"]
    assert report["requires_identity_review"]
    records["1"] = replace(records["1"], provider="other")
    with pytest.raises(ValueError, match="API"):
        checks.measure_annict(frame, records)


def test_no_annict_database_is_reported_as_pending(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(checks, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(checks, "baseline", lambda: [{"tid": "200"}])
    assert checks.main(["annict"]) == 1
    assert "Pendiente de la API" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
