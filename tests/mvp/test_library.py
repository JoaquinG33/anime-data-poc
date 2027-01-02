"""The viewer's own database: new columns, copies, recovery and rules of a record. Always on a temporary folder."""

import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from anime_poc.catalog import entity_id
from anime_poc.poc2.sync import UnsafeUpdate
from anime_project import cli, library, queries, release
from anime_project.library import InvalidProgress, change

FIRST_SCHEMA = """
CREATE TABLE tracking (
    id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK (state IN ('planned','watching','completed')),
    seen INTEGER NOT NULL CHECK (seen>=0 AND seen<=999999),
    revision TEXT NOT NULL, updated_at TEXT NOT NULL,
    kind TEXT NOT NULL, parent TEXT, ordinal INTEGER,
    title TEXT NOT NULL, provider TEXT NOT NULL, source_id TEXT NOT NULL,
    source_field TEXT NOT NULL, license_id TEXT NOT NULL, retrieved_at TEXT NOT NULL,
    CHECK (state<>'planned' OR seen=0)
);
CREATE INDEX tracking_updated ON tracking(updated_at);
"""


def key(sid):
    return entity_id([("wikidata", sid)])


def rows(root, name="library.sqlite"):
    with closing(sqlite3.connect(root / name)) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute("SELECT * FROM tracking ORDER BY id")]


@pytest.fixture
def db(small_release):
    library.initialize(small_release)
    with closing(library.connect(small_release)) as connection:
        yield connection


@pytest.fixture
def old_list(small_release):
    """A list written by the version in use before this phase."""
    with closing(sqlite3.connect(small_release / "library.sqlite")) as db, db:
        db.executescript(FIRST_SCHEMA)
        where = ("rev", "2026-12-31T10:00:00+00:00", "season", key("Q1"))
        what = ("wikidata", "label@en", "cc0-1.0", "2026-12-30")
        for sid, state, seen, n in (
            ("Q2", "completed", 12, 1),
            ("Q3", "watching", 4, 2),
            ("Q900", "planned", 0, 7),
        ):
            row = (key(sid), state, seen, *where, n, f"Title {sid}", what[0], sid, *what[1:])
            db.execute(f"INSERT INTO tracking VALUES ({','.join('?' * len(row))})", row)
    return small_release


def test_first_list_keeps_every_value_and_gets_a_copy(old_list):
    before = rows(old_list)
    library.initialize(old_list)
    after = rows(old_list)
    assert [{k: r[k] for k in before[0]} for r in after] == before
    assert {(r["score"], r["started"], r["finished"], r["rewatches"]) for r in after} == {
        (None, None, None, 0)
    }
    (copy,) = (old_list / "backups").iterdir()
    assert rows(copy.parent, copy.name) == before
    library.initialize(old_list)
    assert rows(old_list) == after
    with closing(library.connect(old_list)) as db:
        assert change(db, key("Q3"), "save", "rev", state="paused", seen=4) == "paused"


def test_interrupted_migration_leaves_the_old_list_usable(old_list, monkeypatch):
    before = rows(old_list)
    monkeypatch.setattr(library, "SCHEMA", library.SCHEMA + "CREATE TABLE broken (;\n")
    with pytest.raises(sqlite3.Error):
        library.initialize(old_list)
    assert rows(old_list) == before
    monkeypatch.undo()
    monkeypatch.setattr(library.audit, "MINIMUMS", {})
    library.initialize(old_list)
    assert len(rows(old_list)) == 3


def test_damaged_and_newer_lists_are_not_written(old_list):
    path = old_list / "library.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA user_version=99")
    newer = path.read_bytes()
    with pytest.raises(UnsafeUpdate, match="más nueva"):
        library.initialize(old_list)
    assert path.read_bytes() == newer
    path.write_bytes(b"SQLite format 3\0" + b"\xff" * 5000)
    with pytest.raises(UnsafeUpdate, match="dañada"):
        library.initialize(old_list)
    assert path.read_bytes().endswith(b"\xff" * 100)
    assert not (old_list / "backups").exists()


def test_copies_are_daily_limited_and_restorable(old_list, monkeypatch):
    library.initialize(old_list)
    library.initialize(old_list)
    assert len(library.copies(old_list)) == 1, "one a day on start"
    with closing(library.connect(old_list)) as db:
        change(db, key("Q2"), "remove", "rev")
    for _ in range(library.BACKUPS + 2):
        library.backup(old_list)
    copies = library.copies(old_list)
    assert len(copies) == library.BACKUPS and {c["works"] for c in copies} == {2}
    with closing(library.connect(old_list)) as db:
        change(db, key("Q3"), "remove", "rev")
    (old_list / "library.sqlite-journal").write_bytes(b"left by a crash")
    used, aside = library.restore(old_list, copies[0]["name"])
    assert used.name == copies[0]["name"] and len(rows(old_list)) == 2
    assert len(rows(old_list, aside.name)) == 1, "the list that was in use is set aside"
    assert not (old_list / "library.sqlite-journal").exists()
    with pytest.raises(UnsafeUpdate, match="ese nombre"):
        library.restore(old_list, "../library.sqlite")


def test_restoring_a_first_version_copy_upgrades_it_on_the_next_start(old_list):
    library.initialize(old_list)
    oldest = library.copies(old_list)[-1]["name"]
    library.restore(old_list, oldest)
    library.initialize(old_list)
    with closing(library.connect(old_list)) as db:
        assert queries.get_entry(db, key("Q2"))["score"] is None


def test_an_empty_list_does_not_leave_empty_copies(small_release):
    library.initialize(small_release)
    library.initialize(small_release)
    assert library.copies(small_release) == []


@pytest.mark.parametrize(
    "values,problem",
    [
        ({"score": 0}, "puntuación"),
        ({"score": 101}, "puntuación"),
        ({"score": 8.5}, "puntuación"),
        ({"started": "2022-13"}, "fecha"),
        ({"started": "2022-02-30"}, "no existe"),
        ({"started": "22"}, "fecha"),
        ({"started": "2022-05-01", "finished": "2022-04-30"}, "anterior"),
        ({"started": "2022-05", "finished": "2022-04-30"}, "anterior"),
        ({"rewatches": -1}, "volviste"),
        ({"rewatches": 10_000}, "volviste"),
    ],
)
def test_impossible_details_are_refused_without_partial_changes(db, values, problem):
    with pytest.raises(InvalidProgress, match=problem):
        change(db, key("Q2"), "save", "", state="watching", seen=1, details=values)
    assert library.totals(db)["all"] == 0


@pytest.mark.parametrize(
    "started,finished", [("2022", "2022-03"), ("2022-05-09", "2022"), ("2022-05", "2022-05-01")]
)
def test_dates_with_different_precision_are_compared_only_as_far_as_both_know(db, started, finished):
    change(
        db,
        key("Q2"),
        "save",
        "",
        state="watching",
        seen=1,
        details={"started": started, "finished": finished},
    )
    assert queries.get_entry(db, key("Q2"))["started"] == started


def test_quick_buttons_keep_score_and_dates(db):
    details = {"score": 87, "started": "2022-10", "finished": None, "rewatches": 2}
    change(db, key("Q2"), "save", "", state="paused", seen=3, details=details)
    change(db, key("Q2"), "advance", queries.get_entry(db, key("Q2"))["revision"])
    item = queries.get_entry(db, key("Q2"))
    assert (item["state"], item["seen"], item["score"], item["started"], item["rewatches"]) == (
        "watching", 4, 87, "2022-10", 2,
    )  # fmt: skip


def test_list_commands_show_restore_and_export(old_list, monkeypatch, capsys, tmp_path):
    import json

    monkeypatch.setattr(release, "home", lambda: old_list)
    library.initialize(old_list)
    assert cli.main(["restore-list"]) == 0
    (copy,) = json.loads(capsys.readouterr().out)["copies"]
    assert copy["works"] == 3
    target = tmp_path / "mine.json"
    assert cli.main(["export", str(target)]) == 0
    assert json.loads(capsys.readouterr().out)["works"] == 3
    assert len(json.loads(target.read_text(encoding="utf-8"))["entries"]) == 3
    assert cli.main(["export", str(target)]) == 1, "never over an existing file"
    assert cli.main(["restore-list", copy["name"]]) == 0
    assert cli.main(["restore-list", "missing"]) == 1


CRASH = """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1], isolation_level=None)
db.execute("PRAGMA cache_size=1")
db.execute("BEGIN IMMEDIATE")
db.execute("UPDATE tracking SET title=hex(randomblob(30000)), seen=0")
os._exit(1)
"""


def crash_while_writing(path):
    """A process that stops in the middle of a transaction, with part of it already in the file."""
    subprocess.run([sys.executable, "-c", CRASH, str(path)], check=False)
    journal = path.with_name(path.name + "-journal")
    assert journal.exists() and journal.stat().st_size > 512
    readonly = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    with closing(readonly), pytest.raises(sqlite3.OperationalError):
        readonly.execute("SELECT count(*) FROM tracking").fetchone()


def test_a_crash_while_writing_is_recovered_on_the_next_start(old_list):
    library.initialize(old_list)
    before = rows(old_list)
    crash_while_writing(old_list / "library.sqlite")
    library.initialize(old_list)
    assert rows(old_list) == before


def test_restoring_after_a_crash_keeps_both_lists_whole(old_list):
    library.initialize(old_list)
    (copy,) = library.copies(old_list)
    with closing(library.connect(old_list)) as db:
        change(db, key("Q3"), "advance", "rev")
    crash_while_writing(old_list / "library.sqlite")
    _, aside = library.restore(old_list, copy["name"])
    assert {r["id"]: r["seen"] for r in rows(old_list)}[key("Q3")] == 4
    assert {r["id"]: r["seen"] for r in rows(old_list, aside.name)}[key("Q3")] == 5


def test_a_restore_that_stopped_halfway_is_finished_on_the_next_start(old_list, monkeypatch):
    library.initialize(old_list)
    (copy,) = library.copies(old_list)
    real = Path.replace

    def stop(self, target):
        if self.name == "library.restoring":
            raise KeyboardInterrupt
        return real(self, target)

    monkeypatch.setattr(Path, "replace", stop)
    with pytest.raises(KeyboardInterrupt):
        library.restore(old_list, copy["name"])
    monkeypatch.setattr(Path, "replace", real)
    library.initialize(old_list)
    assert len(rows(old_list)) == 3


def test_one_damaged_copy_does_not_hide_the_others(old_list):
    library.initialize(old_list)
    (good,) = library.copies(old_list)
    bad = old_list / "backups" / "library-20270101-000000-000000.sqlite"
    bad.write_bytes(b"not a database, but long enough to look like one" * 30)
    assert library.copies(old_list) == [good, {"name": bad.name, "works": None}]
    before = rows(old_list)
    with pytest.raises(UnsafeUpdate, match="Esa copia está dañada"):
        library.restore(old_list, bad.name)
    assert rows(old_list) == before


def test_many_imports_do_not_push_out_the_daily_copies(old_list):
    library.initialize(old_list)
    (daily,) = library.copies(old_list)
    for _ in range(library.BACKUPS + 3):
        library.backup(old_list, reason="import")
    names = [c["name"] for c in library.copies(old_list)]
    assert daily["name"] in names and len(names) == library.BACKUPS + 1
    (old_list / "backups" / daily["name"]).unlink()
    library.initialize(old_list)
    assert len(library.copies(old_list)) == library.BACKUPS + 1, "an import is not the copy of the day"


def test_a_list_that_cannot_be_opened_is_not_called_damaged(old_list):
    library.initialize(old_list)
    path = old_list / "library.sqlite"
    kept = path.rename(old_list / "kept.sqlite")
    path.mkdir()  # SQLite cannot open it, as when another program has it for itself
    with pytest.raises(UnsafeUpdate, match="otro programa"):
        library.initialize(old_list)
    path.rmdir()
    kept.rename(path)
    library.initialize(old_list)
    assert len(rows(old_list)) == 3


def test_a_restore_that_fails_leaves_nothing_behind(old_list, monkeypatch):
    library.initialize(old_list)
    (copy,) = library.copies(old_list)
    (old_list / "library.restoring").write_bytes(b"left by something else" * 100)
    real = Path.replace

    def busy(self, target):
        if self.name == "library.sqlite":
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", busy)
    with pytest.raises(PermissionError):
        library.restore(old_list, copy["name"])
    monkeypatch.setattr(Path, "replace", real)
    assert not (old_list / "library.restoring").exists() and len(rows(old_list)) == 3
    library.restore(old_list, copy["name"])
    assert len(rows(old_list)) == 3


@pytest.mark.parametrize("content", [b"", b"not a database, but long enough to look like one" * 30])
def test_an_unusable_leftover_is_not_taken_as_the_list(old_list, content):
    library.initialize(old_list)
    (copy,) = library.copies(old_list)
    (old_list / "library.sqlite").unlink()
    (old_list / "library.restoring").write_bytes(content)
    with pytest.raises(UnsafeUpdate, match="a medias"):
        library.initialize(old_list)
    library.restore(old_list, copy["name"])
    library.initialize(old_list)
    assert len(rows(old_list)) == 3


def test_a_file_that_is_held_for_an_instant_does_not_stop_the_copy(old_list, monkeypatch):
    """An antivirus opens each new file on Windows."""
    real, tries = Path.replace, []

    def held(self, target):
        if self.suffix == ".partial" and len(tries) < 2:
            tries.append(1)
            raise PermissionError("held")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", held)
    library.initialize(old_list)
    assert len(tries) == 2 and len(library.copies(old_list)) == 1


def test_a_first_start_that_stopped_is_not_a_damaged_list(small_release):
    (small_release / "library.sqlite").write_bytes(b"")
    library.initialize(small_release)
    assert rows(small_release) == []


def test_two_copies_at_the_same_instant_do_not_share_a_file(old_list, monkeypatch):
    library.initialize(old_list)
    instant, used, real = datetime(2027, 1, 2, tzinfo=UTC), [], library._move

    class Stopped(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant

    def watch(source, target):
        used.append(source.name)
        real(source, target)

    monkeypatch.setattr(library, "datetime", Stopped)
    monkeypatch.setattr(library, "_move", watch)
    assert library.backup(old_list) == library.backup(old_list)
    assert len(set(used)) == 2
