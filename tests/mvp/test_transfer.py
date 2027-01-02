"""Import and export with invented lists. No account, no real export and no evaluation sample is used."""

import gzip
import json
import random
import sqlite3
from contextlib import closing
from time import perf_counter
from xml.sax.saxutils import escape

import pytest
from conftest import AT, fact, sample_records, work

from anime_poc.catalog import entity_id
from anime_project import audit, library, projection, queries, source
from anime_project.library import InvalidProgress, StaleProgress
from anime_project.transfer import exporting, formats, importing
from anime_project.transfer.formats import BadFile, Item, read
from anime_project.transfer.matching import Matcher


def key(sid):
    return entity_id([("wikidata", sid)])


def anime(number=1, title="Orbits I", kind="TV", episodes=12, seen=0, status="Plan to Watch", **more):
    values = {
        "series_animedb_id": number,
        "series_title": title,
        "series_type": kind,
        "series_episodes": episodes,
        "my_watched_episodes": seen,
        "my_start_date": "0000-00-00",
        "my_finish_date": "0000-00-00",
        "my_score": 0,
        "my_status": status,
        "my_times_watched": 0,
        **more,
    }
    return "<anime>" + "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in values.items()) + "</anime>"


def mal(*rows, head="<myinfo><user_name>someone</user_name></myinfo>"):
    return (
        f'<?xml version="1.0" encoding="UTF-8" ?>\n<myanimelist>{head}{"".join(rows)}</myanimelist>'.encode()
    )


def other(site, number):
    return fact("external_id", str(number), {"myanimelist": "P4086", "anilist": "P8729"}[site], site)


def linked_records():
    """The sample of conftest, with the identifiers that the source gives for another site."""
    data = sample_records()
    for sid, number in {"Q1": 101, "Q3": 103, "Q4": 104, "Q5": 105, "Q7": 107}.items():
        data[sid].attributes.append(other("myanimelist", number))
    data["Q8"] = work("Q8", "Long Road", total=24, date="2015-01-01", extra=[other("myanimelist", 108)])
    data["Q9"] = work("Q9", "Twin Name", total=10, date="2011-01-01")
    data["Q10"] = work("Q10", "Twin Name", total=10, date="2019-01-01")
    return data


@pytest.fixture(scope="module")
def linked_template(tmp_path_factory):
    root = tmp_path_factory.mktemp("linked")
    (root / "a").mkdir()
    projection.build_index(source.product_records(linked_records()), root / "a" / "catalog.sqlite", AT)
    (root / "current").write_text("a", encoding="ascii")
    return root


@pytest.fixture
def root(linked_template, tmp_path, monkeypatch):
    import shutil

    monkeypatch.setattr(audit, "MINIMUMS", {})
    shutil.copytree(linked_template, tmp_path, dirs_exist_ok=True)
    library.initialize(tmp_path)
    return tmp_path


@pytest.fixture
def db(root):
    with closing(library.connect(root)) as connection:
        yield connection


def load(db, root, data, policy="keep"):
    importing.save_draft(db, read(data))
    draft = importing.load_draft(db)
    return importing.confirm(db, root, draft.token, policy)


def record(db, sid):
    row = queries.get_entry(db, key(sid))
    return tuple(row[k] for k in ("state", "seen", "score", "started", "finished", "rewatches"))


# Reading files


def test_reads_every_field_plain_and_compressed():
    data = mal(
        anime(5, "Uno & <dos>", "OVA", 3, 2, "On-Hold", my_score=8, my_start_date="2019-04-07",
              my_finish_date="2019-00-00", my_times_watched=1, my_tags="verano"),
        anime(6, "架空の軌道　第2期", "Movie", 0, 1, "Completed"),
    )  # fmt: skip
    plain, packed = read(data), read(gzip.compress(data))
    assert plain.items == packed.items
    first, second = plain.items
    assert (first.external_id, first.title, first.kind, first.episodes) == ("5", "Uno & <dos>", "ova", 3)
    assert (first.state, first.seen, first.score, first.rewatches) == ("paused", 2, 80, 1)
    assert (first.started, first.finished) == ("2019-04-07", "2019"), (
        "the month that is not known is not invented"
    )
    assert first.raw["my_tags"] == "verano", "what the list cannot show is kept"
    assert (second.title, second.episodes, second.score, second.started) == (
        "架空の軌道 第2期",
        None,
        None,
        None,
    )
    assert Item.load(first.dump()) == first


def test_numeric_codes_repeated_rows_and_missing_identifiers():
    listing = read(mal(
        anime(5, status="1", kind="1"), anime(5, title="Again"), anime(0, "No number", status="6"),
        anime(8, status="Rewatching"), anime(9, my_score="8.5", my_start_date="soon", my_watched_episodes="many"),
    ))  # fmt: skip
    assert listing.repeated == 1 and len(listing.items) == 4
    assert (listing.items[0].state, listing.items[0].kind) == ("watching", "tv")
    assert listing.items[1].external_id == "title:No number|TV"
    assert listing.items[2].state == "" and listing.items[2].notes == ("unknown_state",)
    assert set(listing.items[3].notes) == {"unreadable_count", "unreadable_date", "unreadable_score"}
    assert listing.items[3].raw["my_score"] == "8.5"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "iso-8859-1"])
def test_declared_text_encodings(encoding):
    name = "utf-8" if encoding == "utf-8-sig" else encoding
    text = mal(anime(title="Órbitas")).decode().replace("UTF-8", name)
    assert read(text.encode(encoding)).items[0].title == "Órbitas"


BOMB = '<!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">' + "".join(
    f'<!ENTITY {b} "{("&" + a + ";") * 10}">' for a, b in zip("abcdefgh", "bcdefghi", strict=True)
)


@pytest.mark.parametrize(
    "data,problem",
    [
        (b"", "vacío"),
        (b"title,score\n1,2\n", "No se reconoce"),
        (b"\x89PNG\r\n\x1a\n", "No se reconoce"),
        (b"PK\x03\x04 zip", "No se reconoce"),
        (mal(), "ninguna obra"),
        (mal("<manga><manga_mangadb_id>1</manga_mangadb_id></manga>"), "manga"),
        (b"<html><body>Log in</body></html>", "no una lista"),
        (mal(anime())[:-30], "incompleto"),
        (mal(anime()).replace(b"</anime>", b""), "incompleto"),
        (b"<myanimelist><anime>\xff\xfe\xfa</anime></myanimelist>", "incompleto|codificación"),
        (b'<?xml version="1.0" encoding="klingon"?><myanimelist/>', "incompleto|codificación"),
        (
            (BOMB + "]><myanimelist><anime><series_title>&i;</series_title></anime></myanimelist>").encode(),
            "entidades",
        ),
        (b'<!DOCTYPE m SYSTEM "file:///C:/Windows/win.ini"><myanimelist/>', "entidades"),
        (b'<!DOCTYPE m [<!ENTITY x SYSTEM "http://127.0.0.1/">]><myanimelist>&x;</myanimelist>', "entidades"),
        (b"<myanimelist>" + b"<a>" * 5000, "niveles"),
        (mal(anime(title="x" * 20_001)), "demasiado largo"),
        (gzip.compress(mal(anime()))[:-12], "incompleto"),
        (b"\x1f\x8b" + b"\0" * 50, "dañado"),
        (b'{"format": "anime-project-list", "version": 1, "entries": [', "dañado"),
        (b"[" * 200_000, "No se reconoce"),
        (b'{"a":' * 200_000, "dañado"),
        (b'{"format": "other", "entries": []}', "no una lista"),
        (b'{"format": "anime-project-list", "version": 2, "entries": []}', "otra versión"),
        (b'{"format": "anime-project-list", "version": 1, "entries": [1]}', "formato esperado"),
        (b'{"format": "anime-project-list", "version": 1, "entries": []}', "ninguna obra"),
    ],
)
def test_wrong_damaged_and_hostile_files_are_explained(data, problem):
    with pytest.raises(BadFile, match=problem):
        read(data)


def test_size_limits_stop_before_using_the_memory(monkeypatch):
    bomb = gzip.compress(b"<myanimelist>" + b" " * (formats.MAX_CONTENT + 10))
    assert len(bomb) < 100_000
    with pytest.raises(BadFile, match="se expande demasiado"):
        read(bomb)
    with pytest.raises(BadFile, match="8 MB"):
        read(b"<" * (formats.MAX_FILE + 1))
    monkeypatch.setattr(formats, "MAX_ITEMS", 2)
    with pytest.raises(BadFile, match="supera las 2 obras"):
        read(mal(anime(1), anime(2), anime(3)))


OWN = {
    "wikidata": "Q3",
    "title": "x",
    "kind": "season",
    "series": "Q1",
    "ordinal": 2,
    "state": "watching",
    "seen": 1,
}


@pytest.mark.parametrize(
    "change",
    [
        {"wikidata": "Q0"}, {"wikidata": None}, {"wikidata": ["Q3"]}, {"state": "seen"}, {"state": None}, {"seen": -1},
        {"seen": True}, {"seen": 1.5}, {"seen": 10**7}, {"score": 11}, {"score": "8"}, {"started": "yesterday"},
        {"title": {"a": 1}}, {"title": "\ud800"}, {"title": "x" * 30_000},
    ],
)  # fmt: skip
def test_edited_own_files_are_checked_field_by_field(change):
    document = {"format": "anime-project-list", "version": 1, "entries": [{**OWN, **change}]}
    with pytest.raises(BadFile):
        read(json.dumps(document).encode())


@pytest.mark.parametrize(
    "change",
    [{"kind": "zzz"}, {"state": "x"}, {"seen": None}, {"score": 200}, {"raw": []}, {"raw": {"a": []}}, {"notes": "no"},
     {"external_id": ""}, {"started": 5}, {"title": None}, {"extra": 1}],
)  # fmt: skip
def test_edited_pending_works_are_checked_too(change):
    item = json.loads(read(mal(anime())).items[0].dump())
    row = {"source": "myanimelist", "status": "pending", "record": {**item, **change}}
    document = {"format": "anime-project-list", "version": 1, "entries": [], "unresolved": [row]}
    with pytest.raises(BadFile):
        read(json.dumps(document).encode())


def test_random_damage_never_escapes_as_another_error():
    """Flipped, cut and repeated bytes: a file is read or refused, and nothing else happens."""
    rng = random.Random(20270102)
    good = mal(*(anime(n, f"Orbits {n}", seen=n) for n in range(1, 8)))
    own = json.dumps({"format": "anime-project-list", "version": 1, "entries": [OWN] * 3}).encode()
    outcomes = {"read": 0, "refused": 0}
    for n in range(3000):
        data = bytearray((good, own, gzip.compress(good))[n % 3])
        mild = n % 2 == 0  # one printable character: most of these files can still be read
        for _ in range(1 if mild else rng.randint(1, 6)):
            at = rng.randrange(len(data))
            if mild:
                data[at] = rng.choice(b"0123456789abcXYZ- ")
                continue
            match rng.randrange(3):
                case 0:
                    data[at] = rng.randrange(256)
                case 1:
                    del data[at : at + rng.randint(1, 40)]
                case 2:
                    data[at:at] = data[at : at + rng.randint(1, 40)]
        try:
            listing = read(bytes(data))
            outcomes["read"] += 1
            assert all(i.title and i.external_id and i.seen >= 0 for i in listing.items)
        except BadFile:
            outcomes["refused"] += 1
    assert min(outcomes.values()) > 100, outcomes


# Finding the entry


@pytest.mark.parametrize(
    "row,expected,reason",
    [
        (anime(103, "Orbits II", episodes=9), "Q3", "id_and_title"),
        (anime(103, "Something else", episodes=9), "Q3", "id_and_episodes"),
        (anime(103, "Something else", episodes=0), None, "only_id"),
        (anime(103, "Orbits II", episodes=10), None, "contradiction"),
        (anime(103, "Orbits II", "Movie", episodes=9), None, "contradiction"),
        (anime(103, "Orbits II", episodes=0, seen=15), None, "contradiction"),
        (anime(103, "Orbits II Part 2", episodes=9), None, "contradiction"),
        # The source puts the identifier of the first season on the series.
        (anime(101, "Orbits", episodes=12), "Q2", "id_and_episodes"),
        (anime(101, "Orbits", episodes=0), None, "only_id"),
        (anime(101, "Orbits", episodes=21), None, "contradiction"),
        # Without an identifier, the title needs the number of episodes.
        (anime(999, "Long Road", episodes=24), "Q8", "title_and_episodes"),
        (anime(999, "Long Road", episodes=0), None, "only_title"),
        (anime(999, "Long Road", episodes=25), None, "contradiction"),
        (anime(999, "Orbits Season 2", episodes=9), "Q3", "title_and_episodes"),
        (anime(999, "Twin Name", episodes=10), None, "only_title"),
        (anime(999, "Orbits", "Movie", episodes=1), None, "only_title"),
        (anime(105, "Orbits", "Movie", episodes=1), "Q5", "id_and_title"),
        (anime(999, "Nowhere", episodes=12), None, "not_found"),
    ],
)  # fmt: skip
def test_two_signs_and_no_contradiction(db, row, expected, reason):
    match = Matcher(db, "myanimelist").find(read(mal(row)).items[0])
    assert (match.entry_id, match.reason) == (key(expected) if expected else None, reason)


def test_two_works_of_the_file_are_never_the_same_entry(db):
    items = read(mal(anime(103, "Orbits II", episodes=9), anime(999, "Orbits Season 2", episodes=9))).items
    assert {m.reason for m in Matcher(db, "myanimelist").find_all(items)} == {"several_for_one"}


# Writing in the list


COMPLETE = anime(
    103, "Orbits II", episodes=9, seen=4, status="Watching", my_score=7, my_start_date="2024-01-10"
)
UNKNOWN = anime(555, "Nowhere", episodes=12, seen=5, status="Dropped", my_score=3)


def test_first_import_keeps_everything_and_pending_works_stay_whole(db, root):
    done = load(
        db, root, mal(COMPLETE, UNKNOWN, anime(108, "Long Road", episodes=24, seen=24, status="Completed"))
    )
    assert (done["add"], done["pending"]) == (2, 1)
    assert record(db, "Q3") == ("watching", 4, 70, "2024-01-10", None, 0)
    assert record(db, "Q8") == ("completed", 24, None, None, None, 0)
    (pending,) = importing.waiting(db)
    assert (pending.item.title, pending.item.seen, pending.item.score, pending.item.state) == (
        "Nowhere",
        5,
        30,
        "dropped",
    )
    assert pending.reason == "not_found"
    assert importing.load_draft(db) is None


def test_the_same_file_again_changes_nothing(db, root):
    data = mal(COMPLETE, UNKNOWN)
    load(db, root, data)
    before = [tuple(r) for r in db.execute("SELECT * FROM tracking")]
    for policy in ("keep", "replace", "keep"):
        done = load(db, root, data, policy)
        assert (done["same"], done["pending"], done["add"], done["update"]) == (1, 1, 0, 0)
    assert [tuple(r) for r in db.execute("SELECT * FROM tracking")] == before
    assert importing.waiting_count(db) == {"linked": 1, "pending": 1}


def test_a_later_file_updates_only_what_nobody_edited_here(db, root):
    both = [anime(103, "Orbits II", episodes=9, seen=4, status="Watching"),
            anime(108, "Long Road", episodes=24, seen=2, status="Watching")]  # fmt: skip
    load(db, root, mal(*both))
    library.change(db, key("Q8"), "advance", queries.get_entry(db, key("Q8"))["revision"])
    later = mal(anime(103, "Orbits II", episodes=9, seen=6, status="Watching"),
                anime(108, "Long Road", episodes=24, seen=9, status="Watching"))  # fmt: skip
    done = load(db, root, later)
    assert (done["update"], done["kept"]) == (1, 1)
    assert record(db, "Q3")[1] == 6 and record(db, "Q8")[1] == 3
    assert load(db, root, later)["same"] >= 1 and record(db, "Q8")[1] == 3
    assert (
        load(db, root, mal(anime(108, "Long Road", episodes=24, seen=10, status="Watching")), "replace")[
            "conflict"
        ]
        == 1
    )
    assert record(db, "Q8")[1] == 10


def test_existing_and_removed_records_are_respected(db, root):
    library.change(db, key("Q3"), "save", "", state="paused", seen=2, details={"score": 95})
    data = mal(COMPLETE)
    assert load(db, root, data)["kept"] == 1
    assert record(db, "Q3") == ("paused", 2, 95, None, None, 0)
    library.change(db, key("Q3"), "remove", queries.get_entry(db, key("Q3"))["revision"])
    assert load(db, root, data)["same"] == 1
    assert record(db, "Q3")[0] is None, "a record that the viewer removed does not come back alone"
    newer = COMPLETE.replace("<my_watched_episodes>4<", "<my_watched_episodes>5<")
    assert load(db, root, mal(newer))["kept"] == 1 and record(db, "Q3")[0] is None
    assert load(db, root, mal(newer.replace(">5<", ">6<")), "replace")["conflict"] == 1
    assert record(db, "Q3")[1] == 6


def test_what_the_list_cannot_hold_is_adapted_and_told(db, root):
    importing.save_draft(db, read(mal(
        anime(103, "Orbits II", episodes=9, seen=3, status="Plan to Watch"),
        anime(108, "Long Road", episodes=24, seen=20, status="Completed"),
        anime(107, "A <script>alert(1)</script>", "OVA", episodes=3, seen=3, status="Watching",
              my_start_date="2020-05-01", my_finish_date="2019-01-01"),
    )))  # fmt: skip
    draft = importing.load_draft(db)
    told = {s.entry["source_id"]: importing.adapt(s.item, s.entry)[1] for s in draft.steps}
    assert told == {"Q3": ("planned_with_episodes",), "Q8": ("completed_count",),
                    "Q7": ("watching_to_the_end", "reversed_dates")}  # fmt: skip
    importing.confirm(db, root, draft.token)
    assert record(db, "Q3")[:2] == ("paused", 3) and record(db, "Q8")[:2] == ("completed", 24)
    assert record(db, "Q7") == ("completed", 3, None, None, None, 0)
    kept = [json.loads(r[0])["raw"] for r in db.execute("SELECT item FROM imported ORDER BY number")]
    assert kept[1]["my_watched_episodes"] == "20" and kept[2]["my_finish_date"] == "2019-01-01"


def test_draft_expires_and_a_second_confirmation_does_nothing(db, root):
    importing.save_draft(db, read(mal(COMPLETE)))
    token = importing.load_draft(db).token
    with pytest.raises(StaleProgress):
        importing.confirm(db, root, "other")
    with pytest.raises(InvalidProgress):
        importing.confirm(db, root, token, "overwrite")
    importing.confirm(db, root, token)
    revision = queries.get_entry(db, key("Q3"))["revision"]
    with pytest.raises(StaleProgress):
        importing.confirm(db, root, token)
    assert queries.get_entry(db, key("Q3"))["revision"] == revision


def test_a_failure_in_the_middle_writes_nothing_and_keeps_the_draft(db, root, monkeypatch):
    importing.save_draft(
        db, read(mal(COMPLETE, anime(108, "Long Road", episodes=24, seen=2, status="Watching")))
    )
    token, real, calls = importing.load_draft(db).token, library.write, []

    def fail_on_second(*args):
        calls.append(1)
        if len(calls) == 2:
            raise sqlite3.OperationalError("disk full")
        return real(*args)

    monkeypatch.setattr(library, "write", fail_on_second)
    with pytest.raises(sqlite3.OperationalError):
        importing.confirm(db, root, token)
    assert library.totals(db)["all"] == 0 and not importing.waiting_count(db)
    monkeypatch.undo()
    assert importing.confirm(db, root, token)["add"] == 2


def test_import_makes_a_copy_of_the_previous_list(db, root):
    library.change(db, key("Q8"), "plan", "")
    load(db, root, mal(COMPLETE))
    assert library.copies(root)[0]["works"] == 1


# Deciding what was not clear


def test_resolve_link_ignore_restore_and_never_overwrite(db, root):
    load(db, root, mal(UNKNOWN, anime(556, "Elsewhere", episodes=12, seen=30, status="Watching"),
                       anime(557, "Third", episodes=3, seen=1, status="Watching")))  # fmt: skip
    first, second, third = importing.waiting(db)
    with pytest.raises(InvalidProgress, match="temporada"):
        importing.resolve(db, first.number, "link", key("Q1"))
    with pytest.raises(StaleProgress):
        importing.resolve(db, first.number, "link", "ani_000000000000")
    with pytest.raises(InvalidProgress, match="30 episodios"):
        importing.resolve(db, second.number, "link", key("Q2"))
    assert importing.resolve(db, first.number, "link", key("Q2")) == "linked"
    assert record(db, "Q2") == ("dropped", 5, 30, None, None, 0)
    with pytest.raises(StaleProgress):
        importing.resolve(db, first.number, "link", key("Q2"))
    assert importing.resolve(db, third.number, "link", key("Q2")) == "kept"
    assert record(db, "Q2")[1] == 5
    assert importing.resolve(db, second.number, "ignore") == "ignored"
    assert (
        load(db, root, mal(anime(556, "Elsewhere", episodes=12, seen=31, status="Watching")))["ignored"] == 1
    )
    assert importing.resolve(db, second.number, "restore") == "pending"
    assert importing.waiting(db)[0].item.seen == 31


def test_a_decision_is_remembered_by_later_files(db, root):
    load(db, root, mal(UNKNOWN))
    importing.resolve(db, importing.waiting(db)[0].number, "link", key("Q2"))
    done = load(db, root, mal(UNKNOWN.replace("<my_watched_episodes>5<", "<my_watched_episodes>7<")))
    assert done["update"] == 1 and record(db, "Q2")[1] == 7


def test_unknown_state_waits_for_the_viewer(db, root):
    load(db, root, mal(anime(103, "Orbits II", episodes=9, seen=2, status="Rewatching")))
    (r,) = importing.waiting(db)
    assert r.reason == "unknown_state"
    with pytest.raises(InvalidProgress, match="Elige uno"):
        importing.resolve(db, r.number, "link", key("Q3"))
    assert importing.resolve(db, r.number, "link", key("Q3"), "watching") == "linked"


def test_a_series_that_later_gets_seasons_does_not_block_the_import(db, root):
    load(db, root, mal(UNKNOWN))
    importing.resolve(db, importing.waiting(db)[0].number, "link", key("Q8"))
    with db:
        db.execute("UPDATE imported SET entry_id=?", (key("Q1"),))  # as if Q8 had been split like Q1
        db.execute("DELETE FROM tracking")
    done = load(db, root, mal(UNKNOWN.replace(">5<", ">6<"), COMPLETE))
    assert (done["pending"], done["add"]) == (1, 1)
    assert importing.waiting(db)[0].reason == "moved"


def test_more_episodes_than_the_entry_has_stop_only_that_work(db, root):
    load(db, root, mal(UNKNOWN))
    importing.resolve(db, importing.waiting(db)[0].number, "link", key("Q2"))
    more = mal(UNKNOWN.replace(">5<", ">13<").replace(">12<", ">13<"), COMPLETE)
    for expected in ((1, 1, 0), (1, 0, 1)):  # the same file again leaves it waiting
        done = load(db, root, more, "replace")
        assert (done["pending"], done["add"], done["same"]) == expected
        (waiting,) = importing.waiting(db)
        assert waiting.reason == "too_many" and waiting.item.seen == 13
        assert record(db, "Q2")[1] == 5
    done = load(db, root, mal(UNKNOWN.replace(">5<", ">12<")))
    assert done["update"] == 1 and record(db, "Q2")[:2] == ("dropped", 12)
    assert not importing.waiting(db)


def test_own_file_from_a_catalogue_with_more_episodes_does_not_stop(db, root):
    library.change(db, key("Q2"), "save", "", state="watching", seen=3)
    library.change(db, key("Q3"), "save", "", state="watching", seen=3)
    exported = json.loads(exporting.export(db))
    next(e for e in exported["entries"] if e["wikidata"] == "Q2")["seen"] = 30
    with db:
        db.execute("DELETE FROM tracking")
    done = load(db, root, json.dumps(exported).encode())
    assert (done["pending"], done["add"]) == (1, 1)


def test_the_reason_does_not_change_when_the_file_comes_again(db, root):
    data = mal(anime(1, "Nowhere"), anime(2, "Nowhere else"), anime(108, "Other name", episodes=0), COMPLETE)
    load(db, root, data)
    first = {w.item.external_id: w.reason for w in importing.waiting(db)}
    assert first == {"1": "not_found", "2": "not_found", "108": "only_id"}
    load(db, root, data)
    assert {w.item.external_id: w.reason for w in importing.waiting(db)} == first


def test_an_entry_chosen_for_one_work_is_not_given_to_another(db, root):
    load(db, root, mal(UNKNOWN))
    importing.resolve(db, importing.waiting(db)[0].number, "link", key("Q3"))
    twin = anime(103, "Orbits II", episodes=9, seen=2, status="Watching")
    done = load(db, root, mal(UNKNOWN, twin), "replace")
    assert (done["same"], done["pending"], done["conflict"]) == (1, 1, 0)
    assert importing.waiting(db)[0].reason == "several_for_one" and record(db, "Q3")[1] == 5


# Taking the list out


def test_export_is_open_complete_and_comes_back_identical(db, root, linked_template, tmp_path_factory):
    import shutil

    load(
        db,
        root,
        mal(
            COMPLETE, UNKNOWN, anime(108, "Long Road", episodes=24, seen=24, status="Completed", my_score=10)
        ),
    )
    library.change(
        db,
        key("Q5"),
        "save",
        "",
        state="dropped",
        seen=0,
        details={"score": 87, "finished": "2021", "rewatches": 3},
    )
    text = exporting.export(db)
    document = json.loads(text)
    assert document["format"] == "anime-project-list" and len(document["entries"]) == 3
    third = next(e for e in document["entries"] if e["wikidata"] == "Q3")
    assert (third["series"], third["ordinal"], third["score"], third["other_ids"]) == (
        "Q1",
        2,
        7.0,
        {"myanimelist": ["103"]},
    )
    assert document["unresolved"][0]["record"]["raw"]["my_status"] == "Dropped"
    assert "someone" not in text, "the account name of the file is not kept"

    fresh = tmp_path_factory.mktemp("other")
    shutil.copytree(linked_template, fresh, dirs_exist_ok=True)
    library.initialize(fresh)
    with closing(library.connect(fresh)) as new:
        done = load(new, fresh, text.encode())
        assert done["add"] == 3
        for sid in ("Q3", "Q5", "Q8"):
            assert record(new, sid) == record(db, sid)
        assert [w.item for w in importing.waiting(new)] == [w.item for w in importing.waiting(db)]
        assert load(new, fresh, text.encode())["same"] == 3
        assert importing.waiting_count(new)["pending"] == 1
        again = json.loads(exporting.export(new))
        strip = lambda d: sorted(({**e, "updated_at": 0} for e in d["entries"]), key=lambda e: e["wikidata"])
        assert strip(again) == strip(document) and again["unresolved"] == document["unresolved"]


def test_own_file_with_another_place_stays_pending(db, root):
    document = {
        "format": "anime-project-list",
        "version": 1,
        "entries": [{**OWN, "ordinal": 3}, {**OWN, "wikidata": "Q77"}],
    }
    assert load(db, root, json.dumps(document).encode())["pending"] == 2
    assert {w.reason for w in importing.waiting(db)} == {"moved", "not_found"}


# Lists of different sizes


@pytest.fixture(scope="module")
def big(tmp_path_factory):
    """3,000 invented works: single series, series with seasons and films, a third of them without an identifier."""
    data = {}
    for n in range(1, 2001):
        sid = f"Q{n}"
        extra = [other("myanimelist", n)] if n % 3 else []
        if n % 4 == 0:
            data[sid] = work(sid, f"Synthetic story number {n}", total=24, date="2010-01-01")
            for k in (1, 2):
                child = f"Q{n * 10 + k + 100_000}"
                ids = [other("myanimelist", n * 10 + k + 100_000)] if n % 3 else []
                data[child] = work(child, f"Synthetic story number {n} Season {k}", total=12, parent=sid, ordinal=k,
                                   date=f"{2010 + k}-01-01", extra=ids)  # fmt: skip
        else:
            data[sid] = work(
                sid, f"Synthetic story number {n}", total=n % 30 + 2, date="2012-01-01", extra=extra
            )
    root = tmp_path_factory.mktemp("big")
    (root / "a").mkdir()
    projection.build_index(source.product_records(data), root / "a" / "catalog.sqlite", AT)
    (root / "current").write_text("a", encoding="ascii")
    return root, data


@pytest.mark.parametrize("size", [0, 1, 40, 700, 2000])
def test_lists_of_every_size_are_idempotent_and_lose_nothing(big, size, tmp_path, monkeypatch):
    import shutil

    monkeypatch.setattr(audit, "MINIMUMS", {})
    template, _ = big
    shutil.copytree(template, tmp_path, dirs_exist_ok=True)
    library.initialize(tmp_path)
    rng, rows, unknown = random.Random(size), [], 0
    for n in rng.sample([n for n in range(1, 2001) if n % 4], k=min(size, 1500)) + list(
        range(5000, 5000 + size - 1500)
    ):
        total = n % 30 + 2
        seen = rng.randint(0, total)
        unknown += n >= 5000
        status = "Completed" if seen == total else rng.choice(["Watching", "On-Hold", "Dropped"])
        rows.append(
            anime(n, f"Synthetic story number {n}", episodes=total, seen=seen, status=status, my_score=n % 11)
        )
    with closing(library.connect(tmp_path)) as db:
        if not size:
            with pytest.raises(BadFile):
                read(mal())
            return
        start = perf_counter()
        done = load(db, tmp_path, mal(*rows))
        spent = perf_counter() - start
        assert done["add"] == size - unknown and done["pending"] == unknown, (
            "every work is in one of the two places"
        )
        assert library.totals(db)["all"] + importing.waiting_count(db).get("pending", 0) == size
        first = [tuple(r) for r in db.execute("SELECT * FROM tracking ORDER BY id")]
        assert load(db, tmp_path, mal(*rows))["same"] == size - unknown
        assert [tuple(r) for r in db.execute("SELECT * FROM tracking ORDER BY id")] == first
        assert spent < 10, f"{size} works took {spent:.1f} s"
