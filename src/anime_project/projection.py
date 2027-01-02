"""Materialize an app-specific index over the disposable, single-provider PoC catalogue."""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from anime_poc.catalog import build_catalog, entity_id
from anime_poc.evaluation import input_manifest
from anime_poc.models import SEASON, TITLE_ATTRIBUTES, WORK, Attribute, SourceRecord
from anime_poc.normalize import kana_to_romaji, parse_date, romaji_key, title_key

from . import consistency
from .placement import Slot, place
from .source import PROVIDER, Records

SCHEMA_VERSION = 2
SCHEMA = """
CREATE TABLE entry (
    id TEXT PRIMARY KEY REFERENCES entity(entity_id),
    source_id TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title))>0),
    title_lang TEXT, japanese TEXT, sort_title TEXT NOT NULL,
    premiere TEXT, ending TEXT,
    episodes INTEGER CHECK (episodes>0), declared_seasons INTEGER CHECK (declared_seasons>0),
    parent TEXT REFERENCES entry(id), ordinal INTEGER CHECK (ordinal>0),
    studio TEXT, genre TEXT,
    UNIQUE(parent, ordinal),
    CHECK ((kind='season' AND parent IS NOT NULL AND ordinal IS NOT NULL)
        OR (kind<>'season' AND parent IS NULL AND ordinal IS NULL))
);
CREATE INDEX entry_date ON entry(premiere, id);
CREATE INDEX entry_kind ON entry(kind, premiere);
CREATE INDEX entry_title ON entry(sort_title, id);
CREATE TABLE review (source_id TEXT PRIMARY KEY, reason TEXT NOT NULL);
CREATE TABLE caution (
    id TEXT NOT NULL REFERENCES entry, reason TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('note','warning')), detail TEXT NOT NULL, PRIMARY KEY (id,reason)
);
CREATE TABLE twin (id TEXT NOT NULL REFERENCES entry, source_id TEXT NOT NULL, PRIMARY KEY (id,source_id));
CREATE TABLE sound_index (key TEXT NOT NULL, entity_id TEXT NOT NULL REFERENCES entry);
CREATE INDEX sound_lookup ON sound_index(entity_id);
CREATE TABLE origin (
    provider TEXT NOT NULL, source_id TEXT PRIMARY KEY,
    retrieved_at TEXT NOT NULL, version TEXT NOT NULL
);
CREATE INDEX fact_qualifier ON fact(name, qualifier, value);
CREATE INDEX title_lookup ON title_index(entity_id);
CREATE TABLE edition (
    version INTEGER NOT NULL, source_count INTEGER NOT NULL, fingerprint TEXT NOT NULL,
    retrieved_at TEXT NOT NULL, built_at TEXT NOT NULL
);
"""

LANGUAGES = ("es", "en", "mul", "ja", "ja-latn")
TITLE_ORDER = ("label@es", "label@en", "label@mul", "label@ja", "P1476")
MIN_SOUND = 5  # shorter romanizations match almost anything
KANJI = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff々]")
# 'X (anime)' or 'X (serie de 2023)': the encyclopaedia tells its own articles apart. It is not part of the title.
ARTICLE_NOTE = re.compile(
    r"\s*\((?:serie|pel[ií]cula|anime|animaci[oó]n|ova|ona|tv|film|season)?(?: ?(?:de|anime|televisi[oó]n|tv|series?|film|(?:19|20)\d{2}))*\)$",
    re.IGNORECASE,
)


def _priority(order: tuple, value: str | None) -> int:
    return order.index(value) if value in order else len(order)


def names(r: SourceRecord) -> list:
    def order(a: Attribute) -> tuple:
        return (
            a.value.casefold().startswith("anexo:"),
            _priority(TITLE_ORDER, a.source_field),
            _priority(LANGUAGES, a.lang),
            a.value,
        )

    titles = sorted((a for a in r.attributes if a.name in TITLE_ATTRIBUTES and a.value.strip()), key=order)
    if titles and (note := ARTICLE_NOTE.search(titles[0].value)):
        # Only when the source itself also gives the same title without the note.
        plain = title_key(titles[0].value[: note.start()])
        same = next((a for a in titles if title_key(a.value) == plain), None)
        if same:
            titles.remove(same)
            titles.insert(0, same)
    return titles


def preferred_labels(attributes: list) -> list:
    """One translation of each distinct studio/genre/franchise, in a stable order."""
    selected = {}
    for a in sorted(attributes, key=lambda a: (_priority(LANGUAGES, a.lang), a.value)):
        selected.setdefault(a.qualifier or a.value, a)
    return list(selected.values())


def _label(r: SourceRecord, field: str) -> str | None:
    attrs = preferred_labels([a for a in r.attributes if a.name == field])
    return attrs[0].value if attrs else None


def _number(r: SourceRecord, name: str) -> int | None:
    values = set(r.values(name))
    if len(values) == 1 and re.fullmatch("[1-9][0-9]{0,8}", value := values.pop()):
        return int(value)
    return None


def _date(r: SourceRecord, name: str) -> str | None:
    a = r.first(name)
    if a is not None and parse_date(a.value) != (a.value, a.qualifier):
        raise ValueError(f"Fecha o precisión no válida en {r.source_id}.")
    return a.value if a else None


def _exclude(r: SourceRecord) -> str | None:
    if r.level not in {WORK, SEASON}:
        return "out_of_scope"
    if r.format == "unknown" or not any(a.value == r.format for a in r.attributes if a.name == "format"):
        return "missing_format"
    if "hybrid_item" in r.values("note_flag"):
        return "hybrid"
    if not names(r):
        return "missing_title"
    start, end = _date(r, "start_date"), _date(r, "end_date")
    if start and end:
        common = min(len(start), len(end))
        if end[:common] < start[:common]:
            return "reversed_dates"
    return None


def placements(records: Records) -> tuple[dict[str, Slot], dict[str, str]]:
    return place(records, {sid: reason for sid, r in records.items() if (reason := _exclude(r))})


def _with_derived_place(r: SourceRecord, slot: Slot | None) -> SourceRecord:
    """A number or a series read from a title becomes a claim of its own, marked as derived and with its field."""
    if slot is None or not (slot.order_field or slot.series_field):
        return r
    extra = []
    if slot.order_field:
        extra.append(_derived("season_number", str(slot.ordinal), slot.order_field, slot.parent))
    if slot.series_field:
        extra.append(_derived("relation", slot.parent, slot.series_field, "part_of_series"))
    return replace(r, attributes=[*r.attributes, *extra])


def _derived(name: str, value: str, field: str, qualifier: str) -> Attribute:
    return Attribute(name, value, None, qualifier, field, True, PROVIDER.license_id)


def _uid(qid: str) -> str:
    return entity_id([(PROVIDER.name, qid)])


def _cautions(db: sqlite3.Connection, placed: dict[str, Slot]) -> None:
    """Explain what does not add up. Kept next to the entries so that every view tells the same."""
    entries = {row["id"]: row for row in _rows(db, "SELECT * FROM entry")}
    titles: dict[str, set[str]] = {}
    for row in _rows(db, "SELECT entity_id,key FROM title_index"):
        titles.setdefault(row["entity_id"], set()).add(row["key"])
    found = consistency.check(entries)
    pairs = set()
    for a, b in consistency.twins(entries, titles):
        pairs |= {(a, entries[b]["source_id"]), (b, entries[a]["source_id"])}
    found += [consistency.Caution(eid, "same_title_date") for eid in sorted({eid for eid, _ in pairs})]
    for sid, slot in placed.items():
        eid = _uid(sid)
        pairs |= {(eid, other) for other in slot.twins}
        for reason, present in (
            ("twin_season", slot.twins),
            ("ordinal_from_title", slot.order_field),
            ("series_from_title", slot.series_field),
        ):
            if present:
                found.append(consistency.Caution(eid, reason))
    for row in _rows(
        db,
        """SELECT entity_id,name,group_concat(DISTINCT value) AS detail FROM fact
           WHERE name IN ('episode_count','season_count') GROUP BY entity_id,name HAVING count(DISTINCT value)>1""",
    ):
        found.append(consistency.Caution(row["entity_id"], row["name"], row["detail"]))
    db.executemany(
        "INSERT INTO caution VALUES (?,?,?,?)", ((c.id, c.reason, c.level, c.detail) for c in sorted(found))
    )
    db.executemany("INSERT INTO twin VALUES (?,?)", sorted(pairs))
    db.execute("UPDATE fact SET selected=0 WHERE (entity_id,name) IN (SELECT id,reason FROM caution)")


def _rows(db: sqlite3.Connection, sql: str) -> list[sqlite3.Row]:
    cursor = db.cursor()
    cursor.row_factory = sqlite3.Row
    return cursor.execute(sql).fetchall()


def sound(text: str) -> str:
    """'Shōjo', 'Shoujo' and 'しょうじょ' are the same word. Empty when it cannot be read aloud or is too short."""
    if KANJI.search(text):
        return ""
    key = romaji_key(kana_to_romaji(text))
    return key if len(key) >= MIN_SOUND else ""


def _row(r: SourceRecord, slot: Slot | None) -> tuple:
    labels = names(r)
    primary = labels[0]
    jp = next((a.value for a in labels if a.name == "title_ja" and a.value != primary.value), None)
    return (
        _uid(r.source_id),
        r.source_id,
        SEASON if slot else r.format,
        primary.value,
        primary.lang,
        jp,
        title_key(primary.value),
        _date(r, "start_date"),
        _date(r, "end_date"),
        _number(r, "episode_count"),
        _number(r, "season_count"),
        _uid(slot.parent) if slot else None,
        slot.ordinal if slot else None,
        _label(r, "studio"),
        _label(r, "genre"),
    )


def build_index(records: Records, path: Path, built_at: str) -> None:
    """Only write to an unpublished path. A season has exactly one row, even with many aliases."""
    placed, hidden = placements(records)
    visible = {
        sid: _with_derived_place(r, placed.get(sid)) for sid, r in records.items() if sid not in hidden
    }
    build_catalog({PROVIDER.name: visible}, path)
    metadata = input_manifest({PROVIDER.name: records})["sources"][PROVIDER.name]
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.execute(
            "INSERT INTO edition VALUES (?,?,?,?,?)",
            (SCHEMA_VERSION, len(records), metadata["content_sha256"], metadata["retrieved_to"], built_at),
        )
        db.executemany(
            "INSERT INTO origin VALUES (?,?,?,?)",
            ((r.provider, r.source_id, r.retrieved_at, r.dataset_version) for r in visible.values()),
        )
        db.executemany("INSERT INTO review VALUES (?,?)", sorted(hidden.items()))
        ordered = sorted(visible.values(), key=lambda r: (r.level == SEASON, r.source_id))
        db.executemany(
            "INSERT INTO entry VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (_row(r, placed.get(r.source_id)) for r in ordered),
        )
        _cautions(db, placed)
        # A series alias should reach all its seasons, without creating fake season titles.
        db.execute("""INSERT INTO title_index SELECT t.key,e.id FROM entry e
                      JOIN title_index t ON t.entity_id=e.parent WHERE e.kind='season'""")
        db.executemany(
            "INSERT INTO sound_index VALUES (?,?)",
            (
                (k, _uid(r.source_id))
                for r in ordered
                for k in sorted({sound(a.value) for a in names(r)} - {""})
            ),
        )
        db.execute("""INSERT INTO sound_index SELECT s.key,e.id FROM entry e
                      JOIN sound_index s ON s.entity_id=e.parent WHERE e.kind='season'""")
        db.execute("ANALYZE")
