"""Materialize an app-specific index over the disposable, single-provider PoC catalogue."""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from contextlib import closing
from pathlib import Path

from anime_poc.catalog import build_catalog, entity_id
from anime_poc.evaluation import input_manifest
from anime_poc.models import SEASON, TITLE_ATTRIBUTES, WORK, SourceRecord
from anime_poc.normalize import parse_date, title_key

from .source import PROVIDER, Records

SCHEMA_VERSION = 1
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
    id TEXT NOT NULL REFERENCES entry, reason TEXT NOT NULL, PRIMARY KEY (id,reason)
);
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


def _priority(order: tuple, value: str | None) -> int:
    return order.index(value) if value in order else len(order)


def names(r: SourceRecord) -> list:
    titles = [a for a in r.attributes if a.name in TITLE_ATTRIBUTES and a.value.strip()]
    return sorted(
        titles,
        key=lambda a: (
            a.value.casefold().startswith("anexo:"),
            _priority(TITLE_ORDER, a.source_field),
            _priority(LANGUAGES, a.lang),
            a.value,
        ),
    )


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


def placements(records: Records) -> tuple[dict[str, tuple[str, int]], dict[str, str]]:
    """Only one stated TV parent and a unique positive ordinal. Never promote alternatives."""
    excluded = {sid: reason for sid, r in records.items() if (reason := _exclude(r))}
    candidates, positions = {}, defaultdict(set)
    for sid, r in records.items():
        if r.level != SEASON:
            continue
        parents = {a.value for a in r.attributes if a.name == "relation" and a.qualifier == "part_of_series"}
        pairs = {(a.qualifier, a.value) for a in r.attributes if a.name == "season_number"}
        # Even a hidden or ambiguous item can make its sibling's slot unsafe.
        for parent, raw in pairs:
            if re.fullmatch(r"[0-9]{1,6}", raw):
                positions[parent, int(raw)].add(sid)
        if sid in excluded:
            continue
        if len(parents) != 1:
            excluded[sid] = "multiple_parents" if parents else "missing_parent"
            continue
        parent = next(iter(parents))
        series = records.get(parent)
        if not series or series.level != WORK or series.format != "tv" or parent in excluded:
            excluded[sid] = "unavailable_parent"
        elif len(pairs) != 1 or next(iter(pairs))[0] != parent:
            excluded[sid] = "uncertain_ordinal"
        else:
            raw = next(iter(pairs))[1]
            if not re.fullmatch(r"[1-9][0-9]{0,5}", raw):
                excluded[sid] = "uncertain_ordinal"
            else:
                candidates[sid] = (parent, int(raw))
    for sid, slot in candidates.items():
        if len(positions[slot]) != 1:
            excluded[sid] = "duplicate_ordinal"
    return {sid: slot for sid, slot in candidates.items() if sid not in excluded}, excluded


def _uid(qid: str) -> str:
    return entity_id([(PROVIDER.name, qid)])


def _flag_conflicts(db: sqlite3.Connection) -> None:
    db.execute("""INSERT INTO caution SELECT id,'same_title_date' FROM entry WHERE
                  (kind,sort_title,premiere) IN (
                    SELECT kind,sort_title,premiere FROM entry WHERE length(premiere)=10 AND sort_title<>''
                    GROUP BY kind,sort_title,premiere HAVING count(*)>1)""")
    db.execute("""INSERT INTO caution SELECT DISTINCT p.id,'ordinal_over_total' FROM entry c
                  JOIN entry p ON p.id=c.parent WHERE c.ordinal>p.declared_seasons""")
    # Compare only shared precision. A series ending in 2024 can have a premiere in June 2024.
    for season_date, parent_date, op, reason in (
        ("premiere", "ending", ">", "season_after_end"),
        ("ending", "ending", ">", "season_after_end"),
        ("premiere", "premiere", "<", "season_before_start"),
    ):
        size = f"min(length(c.{season_date}), length(p.{parent_date}))"
        db.execute(
            f"""INSERT OR IGNORE INTO caution
            SELECT DISTINCT p.id, ? FROM entry c JOIN entry p ON p.id=c.parent
            WHERE substr(c.{season_date},1,{size}) {op} substr(p.{parent_date},1,{size})""",
            (reason,),
        )
    db.execute("""INSERT INTO caution SELECT p.id,'season_episode_sum' FROM entry c
                  JOIN entry p ON p.id=c.parent GROUP BY p.id HAVING sum(c.episodes)>p.episodes""")
    db.execute("""INSERT INTO caution SELECT entity_id,name FROM fact
                  WHERE name IN ('episode_count','season_count')
                  GROUP BY entity_id,name HAVING count(DISTINCT value)>1""")
    db.execute("UPDATE fact SET selected=0 WHERE (entity_id,name) IN (SELECT id,reason FROM caution)")


def _row(r: SourceRecord, position: tuple[str, int] | None) -> tuple:
    labels = names(r)
    primary = labels[0]
    jp = next((a.value for a in labels if a.name == "title_ja" and a.value != primary.value), None)
    parent, number = position or (None, None)
    return (
        _uid(r.source_id),
        r.source_id,
        SEASON if position else r.format,
        primary.value,
        primary.lang,
        jp,
        title_key(primary.value),
        _date(r, "start_date"),
        _date(r, "end_date"),
        _number(r, "episode_count"),
        _number(r, "season_count"),
        _uid(parent) if parent else None,
        number,
        _label(r, "studio"),
        _label(r, "genre"),
    )


def build_index(records: Records, path: Path, built_at: str) -> None:
    """Only write to an unpublished path. A season has exactly one row, even with many aliases."""
    placed, hidden = placements(records)
    visible = {sid: r for sid, r in records.items() if sid not in hidden}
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
        _flag_conflicts(db)
        # A series alias should reach all its seasons, without creating fake season titles.
        db.execute("""INSERT INTO title_index SELECT t.key,e.id FROM entry e
                      JOIN title_index t ON t.entity_id=e.parent WHERE e.kind='season'""")
        db.execute("ANALYZE")
