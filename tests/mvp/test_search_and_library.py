import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier

import pytest
from conftest import fact, work

from anime_project import library, queries, release
from anime_project.library import InvalidProgress, StaleProgress, change
from anime_project.queries import Filters, browse, detail, get_entry


@pytest.fixture
def db(small_release):
    library.initialize(small_release)
    with closing(library.connect(small_release)) as db:
        yield db


def by_source(db, sid):
    return get_entry(db, db.execute("SELECT id FROM entry WHERE source_id=?", (sid,)).fetchone()[0])


def ids(results):
    return [r["source_id"] for r in results.rows]


@pytest.mark.parametrize(
    "q", ["ÓRBITAS", " o-rbitas", "ＯＲＢＩＴＡＳ", "架空の軌道", "Blue Orbit", "ｂｌｕｅ·ＯＲＢＩＴ"]
)
def test_title_and_inherited_season_search(db, q):
    assert ids(browse(db, Filters(q=q))) == ["Q1", "Q2", "Q3"]


def test_search_sort_combinations_and_year_precision(db):
    assert ids(browse(db, Filters(q="ORBITAS temporada 2"))) == ["Q3"]
    assert ids(browse(db, Filters(q="Blue Orbit s1"))) == ["Q2"]
    assert ids(browse(db, Filters(q="Q4"))) == ["Q4"]
    assert ids(browse(db, Filters(q="Orbits", kind="movie"))) == ["Q5"]
    assert ids(browse(db, Filters(kind="tv", year="2025"))) == ["Q4"]
    assert ids(browse(db, Filters(q="orbits", quarter="1", year="2024"))) == ["Q3"]
    assert ids(browse(db, Filters(quarter="1", year="2025"))) == []
    assert ids(browse(db, Filters(sort="oldest")))[-1] == "Q6"
    assert "Q3" in ids(browse(db, Filters(q="Orbits", sort="title")))
    assert ids(browse(db, Filters(sort="seasons")))[0] == "Q1"
    assert ids(browse(db, Filters(q="%"))) == []
    assert ids(browse(db, Filters(q="' OR 1=1 --"))) == []
    assert queries.years(db) == ["2025", "2024", "2022", "2001"]


def test_exact_suffix_alias_or_work_not_hidden_by_season_shortcut(small_release, records):
    lengthy = "長" * 240
    records["Q10"] = work("Q10", "Orbits Season 2", extra=[fact("title_alt", lengthy, "alias@ja", lang="ja")])
    records["Q2"].attributes.append(fact("title_alt", "Old series S4", "alias@en", lang="en"))
    release.prepare(small_release)
    library.initialize(small_release)
    with closing(library.connect(small_release)) as db:
        assert ids(browse(db, Filters(q="Orbits Season 2"))) == ["Q10", "Q3"]
        assert ids(browse(db, Filters(q="Old series S4"))) == ["Q2"]
        assert ids(browse(db, Filters(q="Q1 T2"))) == ["Q3"]
        assert ids(browse(db, Filters.parse({"q": lengthy}))) == ["Q10"]


def test_page_boundaries_and_stability(db, monkeypatch):
    monkeypatch.setattr(queries, "PAGE_SIZE", 3)
    pages = [browse(db, Filters(page=n)) for n in (1, 2, 3, 99)]
    assert [p.page for p in pages] == [1, 2, 3, 3]
    assert len(set(ids(pages[0]) + ids(pages[1]) + ids(pages[2]))) == 7
    assert ids(pages[2]) == ids(pages[3])
    assert Filters.parse({"q": " test ", "kind": "tv", "page": "2"}).params(page=1) == {
        "q": "test",
        "kind": "tv",
    }


@pytest.mark.parametrize(
    "args",
    [
        {"year": "9999"},
        {"page": "0"},
        {"q": "x" * (queries.MAX_QUERY + 1)},
        {"kind": "series"},
        {"sort": "drop"},
        {"quarter": "5"},
        {"state": "planned"},
    ],
)
def test_invalid_filters(args):
    with pytest.raises(ValueError):
        Filters.parse(args)


def test_own_claims_parent_links_and_franchise_membership(db):
    info = detail(db, by_source(db, "Q1"))
    assert [r["ordinal"] for r in info["seasons"]] == [1, 2]
    assert [r["episodes"] for r in info["seasons"]] == [12, 9]
    assert len(info["related"]) == 1 and info["related"][0]["relation"] == "followed_by"
    assert [r["title"] for r in info["franchises"][0]["members"]] == ["New Light"]
    season = detail(db, by_source(db, "Q2"))
    assert season["franchises"][0]["via_parent"]
    assert {f["source_id"] for f in season["facts"]} == {"Q2"}
    assert len({f["license_id"] for f in season["facts"]}) == 1
    assert get_entry(db, "invalid") is None


def test_progress_is_local_and_season_specific(db, small_release):
    series, first, second = (by_source(db, f"Q{i}")["id"] for i in (1, 2, 3))
    with pytest.raises(InvalidProgress, match="temporada"):
        change(db, series, "plan", "")
    assert change(db, first, "plan", "") == "planned"
    assert change(db, second, "save", "", state="watching", seen=8) == "watching"
    token = get_entry(db, second)["revision"]
    assert change(db, second, "advance", token) == "completed"
    assert library.totals(db) == {
        "all": 2,
        "planned": 1,
        "watching": 0,
        "completed": 1,
        "paused": 0,
        "dropped": 0,
    }
    assert ids(browse(db, Filters(state="planned"), library=True)) == ["Q2"]
    assert ids(browse(db, Filters(q="Órbitas"), library=True)) == ["Q2", "Q3"]
    with closing(library.connect(small_release)) as other:
        assert get_entry(other, first)["seen"] == 0
        assert get_entry(other, second)["seen"] == 9
        with pytest.raises(StaleProgress):
            change(other, second, "advance", token)
        with pytest.raises(InvalidProgress):
            change(other, second, "advance", get_entry(other, second)["revision"])
        assert change(other, first, "remove", get_entry(other, first)["revision"]) == "removed"
    assert library.totals(db)["all"] == 1


@pytest.mark.parametrize(
    "state,seen",
    [("watching", -1), ("watching", 13), ("watching", 1.5), ("watching", True), ("planned", 1), ("other", 0)],
)
def test_reject_invalid_progress(db, state, seen):
    eid = by_source(db, "Q2")["id"]
    with pytest.raises(InvalidProgress):
        change(db, eid, "save", "", state=state, seen=seen)
    assert not db.in_transaction
    assert library.totals(db)["all"] == 0


def test_unknown_totals_and_read_only_catalogue(db):
    eid = by_source(db, "Q4")["id"]
    assert change(db, eid, "save", "", state="watching", seen=150) == "watching"
    assert change(db, eid, "advance", get_entry(db, eid)["revision"]) == "watching"
    assert get_entry(db, eid)["seen"] == 151
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        db.execute("DELETE FROM catalogue.entry")


def test_one_advance_per_revision_across_simultaneous_tabs(small_release, db):
    eid = by_source(db, "Q2")["id"]
    change(db, eid, "plan", "")
    revision = get_entry(db, eid)["revision"]
    ready = Barrier(4, timeout=10)

    def advance():
        with closing(library.connect(small_release)) as connection:
            ready.wait()
            try:
                return change(connection, eid, "advance", revision)
            except StaleProgress:
                return "stale"

    with ThreadPoolExecutor(max_workers=4) as pool:
        attempts = [pool.submit(advance) for _ in range(4)]
        outcomes = [future.result(timeout=15) for future in attempts]
    assert sorted(outcomes) == ["stale", "stale", "stale", "watching"]
    assert get_entry(db, eid)["seen"] == 1


def test_new_release_does_not_silently_move_progress(db, small_release, records):
    eid = by_source(db, "Q3")["id"]
    change(db, eid, "save", "", state="watching", seen=2)
    token = get_entry(db, eid)["revision"]
    fingerprint = db.execute("SELECT fingerprint FROM edition").fetchone()[0]
    records["Q3"] = work("Q3", "Different item", parent="Q1", ordinal=5)
    release.prepare(small_release)
    with closing(library.connect(small_release)) as other:
        assert not get_entry(other, eid)["state"]
        lost = browse(other, Filters(q="Orbits II"), library=True).rows[0]
        assert lost["id"] is None and lost["saved_id"] == eid and lost["seen"] == 2
        with pytest.raises(StaleProgress, match="actualizó"):
            change(other, eid, "advance", token, edition=fingerprint)
        with pytest.raises(StaleProgress, match="Conservamos"):
            change(other, eid, "advance", token)
        assert change(other, eid, "remove", token) == "removed"


def test_missing_catalogue_item_preserves_progress_and_reappears(small_release, records):
    for i in range(10, 60):
        records[f"Q{i}"] = work(f"Q{i}", f"Test {i}")
    release.prepare(small_release)
    library.initialize(small_release)
    with closing(library.connect(small_release)) as db:
        eid = by_source(db, "Q4")["id"]
        change(db, eid, "save", "", state="watching", seen=2)
    missing = records.pop("Q4")
    release.prepare(small_release)
    with closing(library.connect(small_release)) as db:
        (row,) = browse(db, Filters(), library=True).rows
        assert row["saved_title"] == "New Light" and row["id"] is None and row["seen"] == 2
        assert get_entry(db, eid) is None
    records["Q4"] = missing
    release.prepare(small_release)
    with closing(library.connect(small_release)) as db:
        assert get_entry(db, eid)["seen"] == 2
