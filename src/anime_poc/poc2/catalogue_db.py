"""The experimental catalogue as one SQLite file, always outside the repository: it holds values of the sources."""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from .unify import Catalogue, Registry, Tie

SCHEMA = """
CREATE TABLE series (id TEXT PRIMARY KEY, title TEXT) WITHOUT ROWID;
CREATE TABLE unit (
    id TEXT PRIMARY KEY, series_id TEXT REFERENCES series(id), division INTEGER NOT NULL,
    title TEXT, format TEXT, premiere TEXT, premiere_precision TEXT, missing TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE member (  -- which records of the sources make each entity
    provider TEXT NOT NULL, source_id TEXT NOT NULL, entity_id TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('unit', 'series')), why TEXT NOT NULL,
    PRIMARY KEY (provider, source_id)
) WITHOUT ROWID;
CREATE TABLE fact (  -- every value of every source; 'selected' marks the one shown
    unit_id TEXT NOT NULL REFERENCES unit(id), name TEXT NOT NULL, value TEXT NOT NULL, lang TEXT, qualifier TEXT,
    provider TEXT NOT NULL, source_id TEXT NOT NULL, source_field TEXT NOT NULL, licence TEXT NOT NULL,
    derived INTEGER NOT NULL, selected INTEGER NOT NULL
);
CREATE TABLE conflict (unit_id TEXT NOT NULL REFERENCES unit(id), name TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE review (a_provider TEXT, a_id TEXT, b_provider TEXT, b_id TEXT, method TEXT NOT NULL, reasons TEXT NOT NULL);
CREATE TABLE redirect (old_id TEXT PRIMARY KEY, new_id TEXT NOT NULL) WITHOUT ROWID;  -- '' = gone from every source
CREATE INDEX unit_title ON unit(title);
CREATE INDEX unit_premiere ON unit(premiere);
CREATE INDEX unit_series ON unit(series_id);
CREATE INDEX fact_unit ON fact(unit_id, name);
"""
TABLES = ("series", "unit", "member", "fact", "conflict", "review", "redirect")


def write(path: Path, c: Catalogue, doubts: Iterable[Tie] = ()) -> None:
    """Build aside and swap at the end: a failure leaves the previous catalogue untouched."""
    partial = path.with_suffix(".part")
    partial.unlink(missing_ok=True)
    by_id = {u.id: u for u in c.units}
    title = lambda u: u.title.value if u.title else None  # noqa: E731
    why = {}
    for t in c.ties:
        if t.status == "auto":
            why.setdefault(t.a, t.method)
            why.setdefault(t.b, t.method)
    with closing(sqlite3.connect(partial)) as conn, conn:
        conn.executescript(SCHEMA)
        conn.executemany("INSERT INTO series VALUES (?,?)",
                         [(sid, next((x for uid in inside if (x := title(by_id[uid]))), None)) for sid, inside in c.series.items()])
        for u in c.units:
            start, fmt = u.value("start_date"), u.value("format")
            conn.execute("INSERT INTO unit VALUES (?,?,?,?,?,?,?,?)",
                         (u.id, u.series or None, int(u.division), title(u), fmt and fmt.value, start and start.value,
                          start and start.qualifier, ",".join(u.missing)))
            conn.executemany("INSERT INTO member VALUES (?,?,?,'unit',?)", [(*n, u.id, why.get(n, "alone")) for n in u.nodes])
            conn.executemany("INSERT INTO fact VALUES (?,?,?,?,?,?,?,?,?,?,?)", [
                (u.id, a.name, a.value, a.lang, a.qualifier, *f.node, a.source_field, a.license_id, int(a.derived), int(f.selected))
                for f in u.facts for a in (f.attribute,)])
            conn.executemany("INSERT INTO conflict VALUES (?,?,?)", [(u.id, *x) for x in u.conflicts])
        conn.executemany("INSERT INTO member VALUES (?,?,?,'series',?)",
                         [(*n, sid, c.evidence[n]) for sid, nodes in c.series_nodes.items() for n in nodes])
        conn.executemany("INSERT INTO review VALUES (?,?,?,?,?,?)", [(*t.a, *t.b, t.method, "; ".join(t.reasons)) for t in doubts])
        conn.executemany("INSERT INTO redirect VALUES (?,?)",
                         sorted({**c.registry.redirects, **c.series_registry.redirects}.items()))
    partial.replace(path)


def registries(path: Path) -> tuple[Registry, Registry]:
    """Ids already given, read back from the last catalogue."""
    if not path.exists():
        return Registry(), Registry()
    out = Registry(), Registry()
    with closing(sqlite3.connect(path)) as conn:
        inside: dict[str, list] = {}
        for provider, sid, entity, role in conn.execute("SELECT provider, source_id, entity_id, role FROM member"):
            out[role == "series"].owner[provider, sid] = entity
            if role == "unit":
                inside.setdefault(entity, []).append((provider, sid))
        whole = {entity for (entity,) in conn.execute("SELECT entity_id FROM member WHERE role = 'series'")}
        for uid, series in conn.execute("SELECT id, series_id FROM unit WHERE series_id IS NOT NULL"):
            if series not in whole:  # a series without a record of its own is remembered by its seasons
                out[1].owner.update({n: series for n in inside[uid]})
        for old, new in conn.execute("SELECT old_id, new_id FROM redirect"):
            out[old.startswith("s_")].redirects[old] = new
    return out


def fingerprint(path: Path) -> str:
    """Hash of the content, not of the file, whose bytes depend on the version of SQLite."""
    digest = hashlib.sha256()
    with closing(sqlite3.connect(path)) as conn:
        for table in TABLES:
            for row in sorted(map(repr, conn.execute(f"SELECT * FROM {table}"))):  # noqa: S608 - fixed names
                digest.update(row.encode())
    return digest.hexdigest()
