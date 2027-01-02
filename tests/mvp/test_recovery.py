"""Failures simulated on copies. Whatever breaks, the copy in use and the viewer's list stay as they were."""

import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from conftest import work

from anime_poc.guard import UnsafeUpdate
from anime_project import audit, cli, library, release


def entry_id(root, sid):
    with closing(audit.read_only(release.active(root) / "catalog.sqlite")) as db:
        return db.execute("SELECT id FROM entry WHERE source_id=?", (sid,)).fetchone()[0]


def watch(root, sid="Q2", seen=3):
    library.initialize(root)
    with closing(library.connect(root)) as db:
        library.change(db, entry_id(root, sid), "save", "", state="watching", seen=seen)


def progress(root):
    with closing(sqlite3.connect(root / "library.sqlite")) as db:
        return db.execute("SELECT id,state,seen,revision FROM tracking ORDER BY id").fetchall()


def age(slot):
    """Turn a copy into one of the previous program: same tables, another version number."""
    with closing(sqlite3.connect(slot / "catalog.sqlite")) as db, db:
        db.execute("UPDATE edition SET version=1")


@pytest.mark.parametrize("step", range(5))
def test_disk_failure_at_every_step_of_the_switch(small_release, monkeypatch, step):
    watch(small_release)
    before, slot = progress(small_release), release.active(small_release)
    content = (slot / "catalog.sqlite").read_bytes()
    real, calls = Path.replace, []

    def replace(self, target):
        calls.append(target)
        if len(calls) == step + 1:
            raise OSError("Synthetic disk failure")
        return real(self, target)

    monkeypatch.setattr(Path, "replace", replace)
    if step < 4:  # source in the working folder, source, index and pointer
        with pytest.raises(OSError, match="Synthetic"):
            release.prepare(small_release, offline=True)
        assert release.active(small_release) == slot
    else:
        release.prepare(small_release, offline=True)
        assert len(calls) == 4
    monkeypatch.undo()
    monkeypatch.setattr(audit, "MINIMUMS", {})
    assert (slot / "catalog.sqlite").read_bytes() == content
    assert release.prepare(small_release, offline=True)["passes_local_checks"]
    assert progress(small_release) == before


def test_killed_process_leaves_no_rubbish_for_ever(small_release):
    code = """
import os, sys; from pathlib import Path
from anime_project import release
release.build_index = lambda *a: os._exit(9)
release.prepare(Path(sys.argv[1]), offline=True)
"""
    slot = release.active(small_release)
    done = subprocess.run([sys.executable, "-c", code, str(small_release)], check=False, timeout=60)
    assert done.returncode == 9 and list(small_release.glob("stage-*"))
    release.prepare(small_release, offline=True)
    assert not list(small_release.glob("stage-*"))
    assert release.active(small_release) != slot


def test_older_copy_is_rebuilt_without_the_network_when_opening(small_release, monkeypatch, capsys):
    watch(small_release)
    before = progress(small_release)
    age(release.active(small_release))
    assert release.outdated(small_release)
    with pytest.raises(UnsafeUpdate, match="otra versión"):
        library.initialize(small_release)

    class Server:
        effective_port = 8765

        def run(self):
            raise KeyboardInterrupt

        def close(self):
            pass

    import waitress

    monkeypatch.setattr(release.source, "collect", lambda *a: pytest.fail("network used"))
    monkeypatch.setattr(waitress, "create_server", lambda *a, **k: Server())
    monkeypatch.setattr(release, "home", lambda: small_release)
    assert cli.main(["serve"]) == 130
    assert "tu lista no cambia" in capsys.readouterr().out
    assert not release.outdated(small_release) and progress(small_release) == before


def test_recover_a_copy_of_the_previous_program(small_release):
    release.prepare(small_release, offline=True)
    assert release.active(small_release).name == "b"
    age(small_release / "a")
    assert release.recover(small_release, "a")["version"] == 2
    assert release.active(small_release).name == "a" and not release.outdated(small_release)


def test_recover_refuses_an_index_of_another_source(small_release, records):
    records["Q8"] = work("Q8", "New")
    release.prepare(small_release)
    shutil.copy(small_release / "a" / "catalog.sqlite", small_release / "b" / "catalog.sqlite")
    for version in (2, 1):
        if version == 1:
            age(small_release / "b")
        with pytest.raises(UnsafeUpdate, match="misma copia"):
            release.recover(small_release, "b")


def test_damaged_index_and_damaged_metadata_are_named(small_release):
    slot = release.active(small_release)
    (slot / "catalog.sqlite").write_bytes(b"not a database" * 100)
    with pytest.raises(UnsafeUpdate, match="dañados"):
        release.outdated(small_release)


def test_rebuilding_twice_gives_the_same_catalogue(small_release):
    def content(slot):
        with closing(sqlite3.connect(slot / "catalog.sqlite")) as db:
            return [line for line in db.iterdump() if "edition" not in line and 'INTO "meta"' not in line]

    first = content(release.active(small_release))
    release.prepare(small_release, offline=True)
    assert content(release.active(small_release)) == first


def test_mass_change_of_places_is_stopped(small_release, records):
    for i in range(10, 70):
        records[f"Q{i}"] = work(f"Q{i}", "Orbits", date=None, parent="Q1", ordinal=i)
    release.prepare(small_release)
    slot = release.active(small_release)
    for i in range(10, 20):
        records[f"Q{i}"] = work(f"Q{i}", "Orbits", date=None, parent="Q1", ordinal=i + 100)
    with pytest.raises(UnsafeUpdate, match="lugares"):
        release.prepare(small_release)
    assert release.active(small_release) == slot
