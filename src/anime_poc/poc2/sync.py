"""E5-E7: compare snapshots of a source and apply only the differences, safely.

A source can be wrong for a day (vandalism, a truncated export, a renamed class). So the stored copy
only changes through a reviewed difference: every change is logged with its old value, records that
vanish are kept as tombstones, and an unusually large loss stops the update.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from collections.abc import Iterable
from contextlib import closing
from dataclasses import dataclass, field

from ..models import SourceRecord
from ..store import SourceStore

MAX_LOSS = 0.02  # share of the stored records that one update may remove without a human decision

LOG_SCHEMA = """
CREATE TABLE IF NOT EXISTS change (at TEXT NOT NULL, source_id TEXT NOT NULL, kind TEXT NOT NULL,
    name TEXT, old TEXT, new TEXT);
CREATE TABLE IF NOT EXISTS tombstone (source_id TEXT PRIMARY KEY, removed_at TEXT NOT NULL,
    merged_into TEXT, content TEXT NOT NULL) WITHOUT ROWID;
"""
Values = dict[str, list[tuple]]


class UnsafeUpdate(RuntimeError):
    """The new data loses too much to be applied without a person looking at it."""


def values_of(r: SourceRecord) -> Values:
    out: dict[str, set[tuple]] = {"level": {(r.level,)}, "format_class": {(r.format,)}}
    for a in r.attributes:
        out.setdefault(a.name, set()).add((a.value, a.lang or "", a.qualifier or ""))
    return {k: sorted(v) for k, v in out.items()}


@dataclass(slots=True)
class Delta:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    changed: dict[str, dict[str, tuple[list, list]]] = field(default_factory=dict)
    stored: int = 0

    @property
    def touched(self) -> int:
        return len(self.added) + len(self.removed) + len(self.changed)

    def by_attribute(self) -> Counter:
        return Counter(name for changes in self.changed.values() for name in changes)


def compare(old: dict[str, SourceRecord], new: dict[str, SourceRecord]) -> Delta:
    delta = Delta(sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys()), stored=len(old))
    for sid in sorted(old.keys() & new.keys()):
        before, after = values_of(old[sid]), values_of(new[sid])
        if before != after:
            delta.changed[sid] = {n: (before.get(n, []), after.get(n, []))
                                  for n in sorted(before.keys() | after.keys()) if before.get(n) != after.get(n)}
    return delta


def update(store: SourceStore, incoming: Iterable[SourceRecord], at: str, *, complete: bool = True,
           removed: dict[str, str | None] | None = None, allow_loss: bool = False) -> Delta:
    """Bring ``store`` up to date in one transaction and log what changed.

    ``complete``  the incoming records are the whole source: whatever is missing was removed.
    ``removed``   for partial updates, ids known to be gone, with the id they were merged into.
    """
    new = {r.source_id: r for r in incoming}  # network errors surface here, before touching the store
    old = store.load()
    gone = dict(removed or {})
    if complete:
        gone |= {sid: gone.get(sid) for sid in old.keys() - new.keys()}
    target = {**old, **new}
    for sid in gone:
        target.pop(sid, None)
    delta = compare(old, target)
    if old and not allow_loss and len(delta.removed) > max(MAX_LOSS * len(old), 5):
        raise UnsafeUpdate(f"{len(delta.removed)} of {len(old)} records would disappear")
    with closing(sqlite3.connect(store.path)) as conn, conn:
        conn.executescript(LOG_SCHEMA)
        conn.execute("BEGIN")
        for sid in delta.removed:
            content = json.dumps(values_of(old[sid]), ensure_ascii=False)
            conn.execute("INSERT OR REPLACE INTO tombstone VALUES (?,?,?,?)", (sid, at, gone.get(sid), content))
            conn.execute("INSERT INTO change VALUES (?,?,?,?,?,?)", (at, sid, "removed", None, None, gone.get(sid)))
        for sid in delta.added:
            conn.execute("DELETE FROM tombstone WHERE source_id=?", (sid,))
            conn.execute("INSERT INTO change VALUES (?,?,?,?,?,?)", (at, sid, "added", None, None, None))
        for sid, changes in delta.changed.items():
            conn.executemany("INSERT INTO change VALUES (?,?,?,?,?,?)", [
                (at, sid, "changed", name, json.dumps(before, ensure_ascii=False), json.dumps(after, ensure_ascii=False))
                for name, (before, after) in changes.items()])
        for sid in [*delta.removed, *delta.changed]:
            conn.execute("DELETE FROM attribute WHERE source_id=?", (sid,))
            conn.execute("DELETE FROM record WHERE source_id=?", (sid,))
        SourceStore.insert(conn, (target[sid] for sid in [*delta.added, *delta.changed]))
    return delta
