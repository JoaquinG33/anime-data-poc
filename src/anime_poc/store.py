"""SQLite persistence: one physically separate database per provider.

Deleting ``<provider>.sqlite`` removes that source completely; nothing else refers to it.
"""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path

from .models import Attribute, SourceRecord

SCHEMA = """
CREATE TABLE IF NOT EXISTS record (
    source_id TEXT PRIMARY KEY, level TEXT NOT NULL, format TEXT NOT NULL, url TEXT NOT NULL,
    dataset_version TEXT NOT NULL, retrieved_at TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS attribute (
    source_id TEXT NOT NULL REFERENCES record(source_id) ON DELETE CASCADE,
    name TEXT NOT NULL, value TEXT NOT NULL, lang TEXT, qualifier TEXT,
    source_field TEXT NOT NULL, derived INTEGER NOT NULL, license_id TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attribute_record ON attribute(source_id, name);
CREATE INDEX IF NOT EXISTS attribute_value ON attribute(name, value);
"""


class SourceStore:
    def __init__(self, directory: Path, provider: str) -> None:
        self.provider = provider
        self.path = directory / f"{provider}.sqlite"

    def exists(self) -> bool:
        return self.path.exists()

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.path)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)
        return conn

    def replace_all(self, records: Iterable[SourceRecord]) -> int:
        """Swap the full content in one transaction, so a failed fetch keeps the old data.

        Records are collected first: no network access may happen while the database is locked.
        """
        records = list(records)
        with closing(self._connect()) as conn, conn:
            conn.execute("DELETE FROM attribute")
            conn.execute("DELETE FROM record")
            for r in records:
                if r.provider != self.provider:
                    raise ValueError(f"record of {r.provider!r} written to {self.provider!r} store")
            self.insert(conn, records)
        return len(records)

    def archive(self) -> Path | None:
        """Copy the current content next to the stores, so that a new ingest never erases a published baseline."""
        if not self.exists():
            return None
        content = hashlib.sha256(self.path.read_bytes()).hexdigest()[:12]
        target = self.path.parent / "archive" / f"{self.provider}-{content}.sqlite"
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_suffix(".part")
            shutil.copy2(self.path, partial)
            partial.replace(target)
        return target

    def restore(self, copy: Path) -> Path | None:
        """Go back to an archived copy. The current content is archived first, so this can be undone too."""
        with closing(sqlite3.connect(f"{copy.resolve().as_uri()}?mode=ro", uri=True)) as conn:
            if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",) or not conn.execute("SELECT count(*) FROM record").fetchone()[0]:
                raise ValueError(f"{copy.name} is damaged or empty")
        current = self.archive()
        partial = self.path.with_suffix(".part")
        shutil.copy2(copy, partial)
        partial.replace(self.path)
        return current

    @staticmethod
    def insert(conn: sqlite3.Connection, records: Iterable[SourceRecord]) -> None:
        for r in records:
            conn.execute(
                "INSERT INTO record VALUES (?,?,?,?,?,?)",
                (r.source_id, r.level, r.format, r.url, r.dataset_version, r.retrieved_at),
            )
            conn.executemany(
                "INSERT INTO attribute VALUES (?,?,?,?,?,?,?,?)",
                [
                    (r.source_id, a.name, a.value, a.lang, a.qualifier, a.source_field,
                     int(a.derived), a.license_id)
                    for a in r.attributes
                ],
            )

    def load(self) -> dict[str, SourceRecord]:
        with closing(self._connect()) as conn:
            records = {
                row[0]: SourceRecord(self.provider, *row)
                for row in conn.execute(
                    "SELECT source_id, level, format, url, dataset_version, retrieved_at FROM record"
                )
            }
            for sid, name, value, lang, qual, field, derived, lic in conn.execute(
                "SELECT source_id, name, value, lang, qualifier, source_field, derived, license_id "
                "FROM attribute ORDER BY rowid"
            ):
                records[sid].attributes.append(
                    Attribute(name, value, lang, qual, field, bool(derived), lic)
                )
        return records
