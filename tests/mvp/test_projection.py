from contextlib import closing
from dataclasses import replace

import httpx
import pytest
from conftest import AT, fact, work
from filelock import FileLock

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.poc2.sync import UnsafeUpdate
from anime_project import audit, projection, release, source
from anime_project.placement import Slot


def test_source_enrichment_uses_qualified_order_and_records_each_origin(records):
    def query(build, ids):
        q = build(ids)
        assert len(ids) <= 400
        if "P1545" in q:
            assert "wikibase:BestRank" in q
            return [{"i": {"value": "Q2"}, "parent": {"value": "Q1"}, "n": {"value": "1"}}]
        if "IN (" in q:
            return [{"i": {"value": "Q60"}, "v": {"value": "Estudio", "xml:lang": "es"}}]
        return [{"i": {"value": "Q2"}, "v": {"value": "Órbitas I"}}]

    source.enrich(records, query)
    enriched = records["Q2"].attributes
    assert {a.source_field for a in enriched if a.value == "Órbitas I"} == {"label@es", "alias@es"}
    assert all(a.license_id == "cc0-1.0" and a.source_field for a in enriched)
    assert any(a.value == "Estudio" and a.derived for a in records["Q1"].attributes)
    assert projection.placements(records)[0]["Q2"] == Slot("Q1", 1)


def test_invalid_sparql_body_not_cached(tmp_path):
    client = source.ProjectProvider()
    with HttpClient(
        tmp_path, transport=httpx.MockTransport(lambda req: httpx.Response(200, content=b"<html>bad</html>"))
    ) as http:
        with pytest.raises(FetchError):
            client._query(http, "query", retries=0)
        assert not list(tmp_path.iterdir())


def test_preserves_disputed_episode_counts(records, tmp_path):
    provider = source.ProjectProvider()
    item = provider.parse_item(
        "Q10",
        {
            "class": [("Q63952888", None, None)],
            "label:en": [("Ambiguous", "en", None)],
            "count:P1113": [("10.0", None, None), ("11.0", None, None)],
        },
        AT,
    )
    assert item.values("episode_count") == ["10", "11"]
    records["Q10"] = item
    path = tmp_path / "catalog.sqlite"
    projection.build_index(records, path, AT)
    with closing(audit.read_only(path)) as db:
        assert db.execute("SELECT episodes FROM entry WHERE source_id='Q10'").fetchone()[0] is None
        assert db.execute("SELECT reason FROM caution").fetchone()[0] == "episode_count"
        assert not db.execute(
            "SELECT 1 FROM fact WHERE name='episode_count' AND source_id='Q10' AND selected"
        ).fetchall()


# A malformed number is a doubt of the source. The title does not settle it. Without any number, see test_placement.py.
@pytest.mark.parametrize("ordinal", ["0", "-1", "02", "1A", "1.2", "Ⅱ", "²"])
def test_no_ordinal_guesses(ordinal):
    rows = {"Q1": work("Q1", "Test"), "Q2": work("Q2", "Test season 2", parent="Q1", ordinal=ordinal)}
    assert projection.placements(rows) == ({}, {"Q2": "uncertain_ordinal"})


def test_ambiguous_scope_does_not_displace_siblings(records):
    records["Q8"] = work("Q8", "Extra", parent="Q1", ordinal=1)
    records["Q9"] = work(
        "Q9", "Extra", parent="Q1", ordinal=3, extra=[fact("relation", "Q4", "P179", "part_of_series")]
    )
    records["Q10"] = work("Q10", "Film chapter", parent="Q5", ordinal=1)
    records["Q11"] = work("Q11", None, parent="Q1", ordinal=4)
    records["Q12"] = work("Q12", "Wrong parent", parent="Q3", ordinal=1)
    records["Q13"] = work("Q13", "Mixed", extra=[fact("note_flag", "hybrid_item", "P31")])
    records["Q14"] = work("Q14", "Past", extra=[fact("end_date", "2010", "P582", "year")])
    rows, hidden = projection.placements(records)
    assert rows == {"Q3": Slot("Q1", 2)}
    assert hidden == {
        "Q2": "duplicate_ordinal",
        "Q8": "duplicate_ordinal",
        "Q9": "multiple_parents",
        "Q10": "unavailable_parent",
        "Q11": "missing_title",
        "Q12": "unavailable_parent",
        "Q13": "hybrid",
        "Q14": "reversed_dates",
    }


def test_quality_signals_and_profile_isolation(records, tmp_path):
    records["Q8"] = work("Q8", "Órbitas", extra=[fact("external_id", "not-for-export", "P8600", "tvmaze")])
    records["Q9"] = work("Q9", "Third", date="2025-01-08", parent="Q1", ordinal=3)
    rows = source.product_records(records)
    assert not rows["Q8"].values("external_id")
    path = tmp_path / "catalog.sqlite"
    projection.build_index(rows, path, AT)
    report = audit.inspect(path)
    assert report["violations"] == {}
    assert report["below_minimum"] == audit.MINIMUMS
    assert report["cautions"] == {"ordinal_over_total": 1, "same_title_date": 2}
    assert report["duplicate_candidates"] == 1
    with closing(audit.read_only(path)) as db:
        assert "tvmaze" not in "\n".join(db.iterdump()).lower()
        assert db.execute("SELECT count(*) FROM entry").fetchone()[0] == len(rows)


def test_malformed_source_rejected(records):
    rows = {**records, "Q1": replace(records["Q1"], provider="another")}
    with pytest.raises(ValueError):
        source.product_records(rows)
    records["Q1"].attributes.append(fact("title_alt", "broken", ""))
    with pytest.raises(ValueError):
        source.product_records(records)


def test_minimum_volumes_enforced_before_first_publication(tmp_path, records, monkeypatch):
    monkeypatch.setattr(source, "collect", lambda *args: records)
    with pytest.raises(UnsafeUpdate, match="Mínimos"):
        release.prepare(tmp_path)
    assert release.active(tmp_path) is None


def test_atomic_refresh_and_offline_rebuild(small_release, monkeypatch):
    old = release.active(small_release)
    before = audit.inspect(old / "catalog.sqlite")
    monkeypatch.setattr(source, "collect", lambda *args: pytest.fail("offline mode fetched"))
    after = release.prepare(small_release, offline=True)
    assert before["fingerprint"] == after["fingerprint"]
    assert release.active(small_release) != old
    assert audit.inspect(old / "catalog.sqlite") == before


def test_net_gain_cannot_hide_lost_identities(small_release, records):
    previous = release.active(small_release)
    records.pop("Q2")
    records["Q8"] = work("Q8", "Replacement")
    records["Q9"] = work("Q9", "Another")
    with pytest.raises(UnsafeUpdate, match="desaparecerían"):
        release.prepare(small_release)
    assert release.active(small_release) == previous


def test_crash_network_failure_and_simultaneous_refresh_keep_old_copy(small_release, monkeypatch):
    prior = release.active(small_release)
    before = (prior / "catalog.sqlite").read_bytes()
    with FileLock(small_release / "prepare.lock"), pytest.raises(UnsafeUpdate, match="otra actualización"):
        release.prepare(small_release)

    def offline(*args):
        raise FetchError("Synthetic timeout")

    def crash(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(source, "collect", offline)
    with pytest.raises(FetchError):
        release.prepare(small_release)
    monkeypatch.setattr(release, "build_index", crash)
    with pytest.raises(KeyboardInterrupt):
        release.prepare(small_release, offline=True)
    assert release.active(small_release) == prior
    assert (prior / "catalog.sqlite").read_bytes() == before
    assert not list(small_release.glob("stage-*"))


@pytest.mark.parametrize("status", [429, 503])
def test_rate_limit_never_splits_a_batch_or_overrides_retry_after(status, tmp_path):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(status, headers={"Retry-After": "600"})

    with HttpClient(tmp_path, transport=httpx.MockTransport(respond)) as http:
        with pytest.raises(UnsafeUpdate, match="600"):
            source.ProjectProvider()._query_items(http, source.order_query, [f"Q{i}" for i in range(1, 401)])
        assert len(calls) == http.network_requests == 1
        assert not list(tmp_path.iterdir())


def test_project_counts_do_not_round_or_overflow():
    provider = source.ProjectProvider()
    item = provider.parse_item(
        "Q1",
        {
            "class": [("Q63952888", None, None)],
            "count:P1113": [(v, None, None) for v in ("10.5", "-1", "0", "nan", "1e2000", "text", "12.0")],
        },
        AT,
    )
    assert item.values("episode_count") == ["12"]
    assert item.first("episode_count").derived


def test_unicode_fallback_does_not_select_a_conflicting_count(monkeypatch):
    records = {"Q1": work("Q1", "Broken �", total=20, extra=[fact("episode_count", "19", "P1113")])}

    def repair(http, rows, now):
        rows["Q1"] = work("Q1", "𠮷", total=20)
        return {"Q1"}

    monkeypatch.setattr(source.wikidata_entities, "repair", repair)
    assert source.repair_text(None, records) == {"Q1"}
    assert records["Q1"].values("title_intl") == ["𠮷"]
    assert set(records["Q1"].values("episode_count")) == {"19", "20"}


def test_incomplete_metadata_batches_with_same_ids_are_not_published(small_release, records):
    for i in range(50, 150):
        records[f"Q{i}"] = work(f"Q{i}", f"Test {i}", total=12)
    release.prepare(small_release)
    for i in range(50, 52):
        records[f"Q{i}"] = work(f"Q{i}", f"Test {i}")
    release.prepare(small_release)
    previous = release.active(small_release)
    for i in range(52, 55):
        records[f"Q{i}"] = work(f"Q{i}", f"Test {i}")
    with pytest.raises(UnsafeUpdate, match="recuentos"):
        release.prepare(small_release)
    assert release.active(small_release) == previous


def test_a_series_with_several_dates_out_of_order_has_one_caution(records, tmp_path):
    for sid, ordinal, year in (("Q31", 1, "2022"), ("Q32", 2, "2020"), ("Q33", 3, "2018")):
        records[sid] = work(sid, f"Backwards {ordinal}", date=f"{year}-01-01", parent="Q30", ordinal=ordinal)
    records["Q30"] = work("Q30", "Backwards")
    path = tmp_path / "catalog.sqlite"
    projection.build_index(source.product_records(records), path, AT)
    with closing(audit.read_only(path)) as db:
        found = db.execute("SELECT detail FROM caution WHERE reason='season_order'").fetchall()
    assert [r["detail"] for r in found] == ["1>2,2>3"]
