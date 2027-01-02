"""Public command line, without touching the real cache, the network or a user's progress."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from anime_poc.http_client import FetchError
from anime_project import audit, cli, release, source


@pytest.fixture
def empty_home(monkeypatch, tmp_path):
    monkeypatch.setenv("ANIME_POC_DATA_DIR", str(tmp_path))
    return tmp_path / "mvp"


def test_no_first_use_without_a_catalogue_and_no_unexpected_download(empty_home, monkeypatch, capsys):
    monkeypatch.setattr(source, "collect", lambda *args: pytest.fail("Acceso de red inesperado"))
    for command in (["audit"], ["benchmark"], ["prepare", "--offline"]):
        assert cli.main(command) == 1
        assert "prepare" in capsys.readouterr().err
    assert not (empty_home / "current").exists()
    assert not (empty_home / "library.sqlite").exists()


def test_command_output_success_failure_and_diagnostics(small_release, monkeypatch, capsys):
    monkeypatch.setattr(release, "home", lambda: small_release)
    assert cli.main(["prepare", "--offline"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report.pop("changes") == {
        "added": 0,
        "recovered": {},
        "removed": [],
        "moved": [],
        "edited": {"title": 0, "premiere": 0, "ending": 0, "episodes": 0},
    }
    assert report["passes_local_checks"] and report["visible"] == 7
    assert cli.main(["audit"]) == 0
    assert json.loads(capsys.readouterr().out) == report
    monkeypatch.setattr(audit, "MINIMUMS", {"seasons": 1000})
    assert cli.main(["audit"]) == 1
    assert json.loads(capsys.readouterr().out)["below_minimum"] == {"seasons": 1000}
    assert cli.main(["benchmark"]) == 0
    assert {k: v["n"] for k, v in json.loads(capsys.readouterr().out).items()} == {
        "search": 30,
        "browse": 30,
        "detail": 30,
    }
    assert cli.main(["benchmark", "--titles"]) == 0
    assert json.loads(capsys.readouterr().out)["long_or_season_suffix"] == {
        "n": 0,
        "missing_on_page_one": 0,
        "too_long": 0,
    }
    assert not (small_release / "library.sqlite").exists()


def test_fetch_failure_and_interruption_report_failure(empty_home, monkeypatch, capsys):
    def fail(*args):
        raise FetchError("Sin respuesta")

    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(source, "collect", fail)
    assert cli.main(["prepare"]) == 1
    assert "caché" in capsys.readouterr().err
    monkeypatch.setattr(source, "collect", interrupt)
    assert cli.main([]) == 130
    assert "interrumpida" in capsys.readouterr().err
    assert not (empty_home / "current").exists()


@pytest.mark.parametrize("marker", ["", "outside", "../", "b"])
def test_invalid_release_marker_fails_closed(empty_home, marker, capsys):
    empty_home.mkdir(parents=True)
    (empty_home / "current").write_text(marker, encoding="ascii")
    assert cli.main(["serve"]) == 1
    assert "dañada" in capsys.readouterr().err


@pytest.mark.parametrize("port", ["0", "1023", "65536", "-1"])
def test_invalid_port_rejected(port, empty_home):
    with pytest.raises(SystemExit) as error:
        cli.main(["serve", "--port", port])
    assert error.value.code == 2


def test_first_start_prepares_once_then_only_reads_local_copy(empty_home, monkeypatch, records):
    import waitress

    requested = []

    class Server:
        effective_port = 9999

        def run(self):
            requested.append("run")

        def close(self):
            requested.append("close")

    def create(app, **kwargs):
        assert kwargs["host"] == "127.0.0.1"
        assert kwargs["port"] in (8765, 9999)
        assert not kwargs["expose_tracebacks"] and not app.debug
        assert app.test_client().get("/").status_code == 200
        return Server()

    def collect(*args):
        requested.append("collect")
        return records

    monkeypatch.setattr(source, "collect", collect)
    monkeypatch.setattr(audit, "MINIMUMS", {})
    monkeypatch.setattr(waitress, "create_server", create)
    monkeypatch.setattr(cli.webbrowser, "open", lambda url, new: requested.append(url))
    assert cli.main([]) == 0
    assert cli.main(["serve", "--port", "9999", "--open"]) == 0
    assert requested == ["collect", "run", "close", "http://127.0.0.1:9999/", "run", "close"]
    assert (empty_home / "library.sqlite").is_file()


def test_detect_tampered_values_and_missing_edition(small_release, monkeypatch, capsys):
    monkeypatch.setattr(release, "home", lambda: small_release)
    path = Path(release.active(small_release)) / "catalog.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE entry SET title='changed' WHERE source_id='Q1'")
    assert cli.main(["audit"]) == 1
    assert json.loads(capsys.readouterr().out)["violations"]["missing_title"] == 1
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("DELETE FROM edition")
    assert cli.main(["audit"]) == 1
    assert "catálogo" in capsys.readouterr().err


def test_recovery_checks_both_databases_without_touching_progress(small_release, monkeypatch, capsys):
    from anime_project import library

    monkeypatch.setattr(release, "home", lambda: small_release)
    library.initialize(small_release)
    with closing(library.connect(small_release)) as db:
        eid = db.execute("SELECT id FROM entry WHERE source_id='Q2'").fetchone()[0]
        library.change(db, eid, "save", "", state="watching", seen=4)
    assert cli.main(["recover", "b"]) == 1
    release.prepare(small_release, offline=True)
    (small_release / "current").write_bytes(b"\xff")
    assert cli.main(["audit"]) == 1
    assert cli.main(["recover", "b"]) == 0
    assert release.active(small_release) == small_release / "b"
    with closing(sqlite3.connect(small_release / "a" / "sources" / "wikidata.sqlite")) as db, db:
        db.execute("UPDATE attribute SET value='wrong' WHERE name='title_intl'")
    assert cli.main(["recover", "a"]) == 1
    assert "no corresponden" in capsys.readouterr().err
    assert release.active(small_release) == small_release / "b"
    with closing(library.connect(small_release)) as db:
        assert db.execute("SELECT seen FROM tracking WHERE id=?", (eid,)).fetchone()[0] == 4


def test_interruption_during_slot_publication_preserves_pointer(small_release, monkeypatch):
    previous = release.active(small_release)

    def fail(*args):
        raise OSError("Interrupción de prueba")

    monkeypatch.setattr(release, "_switch", fail)
    with pytest.raises(OSError):
        release.prepare(small_release, offline=True)
    assert release.active(small_release) == previous
    assert audit.inspect(previous / "catalog.sqlite")["passes_local_checks"]
