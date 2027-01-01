"""The viewer owns this database. It is independent of both catalogue slots."""

from __future__ import annotations

import secrets
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from anime_poc.poc2.sync import UnsafeUpdate

from . import audit
from .release import active

STATES = {"planned": "Por ver", "watching": "Viendo", "completed": "Completado"}
MAX_SEEN = 999_999
# The same source id may come back describing a different level, series or ordinal.
SAME_SCOPE = """t.id=e.id AND t.kind=e.kind AND t.parent IS e.parent AND t.ordinal IS e.ordinal
                AND t.source_id=e.source_id"""
SCHEMA = """
CREATE TABLE IF NOT EXISTS tracking (
    id TEXT PRIMARY KEY, state TEXT NOT NULL CHECK (state IN ('planned','watching','completed')),
    seen INTEGER NOT NULL CHECK (seen>=0 AND seen<=999999),
    revision TEXT NOT NULL, updated_at TEXT NOT NULL,
    kind TEXT NOT NULL, parent TEXT, ordinal INTEGER,
    title TEXT NOT NULL, provider TEXT NOT NULL, source_id TEXT NOT NULL,
    source_field TEXT NOT NULL, license_id TEXT NOT NULL, retrieved_at TEXT NOT NULL,
    CHECK (state<>'planned' OR seen=0)
);
CREATE INDEX IF NOT EXISTS tracking_updated ON tracking(updated_at);
"""


class InvalidProgress(ValueError):
    """The requested edit would produce an inconsistent viewing log."""


class StaleProgress(InvalidProgress):
    """A changed entry must be read again before editing."""


def initialize(root: Path) -> None:
    slot = active(root)
    if slot is None:
        raise UnsafeUpdate("Falta el catálogo. Ejecuta python -m anime_project prepare.")
    with closing(audit.read_only(slot / "catalog.sqlite")) as catalog:
        audit.edition_info(catalog)
    with closing(sqlite3.connect(root / "library.sqlite")) as db:
        db.executescript(SCHEMA)


def connect(root: Path) -> sqlite3.Connection:
    release = active(root)
    if release is None:
        raise UnsafeUpdate("No hay un catálogo activo.")
    path = (root / "library.sqlite").resolve().as_uri()
    catalog = (release / "catalog.sqlite").resolve().as_uri()
    db = sqlite3.connect(path + "?mode=rw", uri=True)
    try:
        db.row_factory = sqlite3.Row
        db.execute("ATTACH DATABASE ? AS catalogue", (catalog + "?mode=ro",))
        audit.edition_info(db)
        return db
    except BaseException:
        db.close()
        raise


def totals(db: sqlite3.Connection) -> dict[str, int]:
    counts = dict(db.execute("SELECT state,count(*) FROM tracking GROUP BY state"))
    return {**{key: counts.get(key, 0) for key in STATES}, "all": sum(counts.values())}


def _validated(state: str, seen: int, total: int | None) -> tuple[str, int]:
    if state not in STATES:
        raise InvalidProgress("Elige un estado válido para tu lista.")
    if type(seen) is not int or not 0 <= seen <= MAX_SEEN:
        raise InvalidProgress("Indica un número entero de episodios entre 0 y 999999.")
    if total is not None and seen > total:
        raise InvalidProgress(f"Esta ficha tiene {total} episodios. Revisa el número que ingresaste.")
    if state == "planned" and seen:
        raise InvalidProgress("Para guardar episodios vistos, elige «Viendo» o «Completado».")
    if state == "completed" and total is not None:
        seen = total
    if total is not None and seen == total:
        state = "completed"
    return state, seen


def change(
    db: sqlite3.Connection,
    eid: str,
    action: str,
    revision: str,
    *,
    state: str = "",
    seen: int = 0,
    edition: str | None = None,
) -> str:
    """Compare and write atomically. A replay cannot add an episode twice."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        saved = db.execute("SELECT * FROM tracking WHERE id=?", (eid,)).fetchone()
        if (saved["revision"] if saved else "") != revision:
            raise StaleProgress(
                "Tu lista cambió en otra pestaña. Vuelve a abrir la ficha para ver el progreso actual."
            )
        if action == "remove":
            if not saved:
                raise StaleProgress("La ficha ya no está en tu lista.")
            db.execute("DELETE FROM tracking WHERE id=?", (eid,))
            return "removed"
        if edition is not None and db.execute("SELECT fingerprint FROM edition").fetchone()[0] != edition:
            raise StaleProgress("El catálogo se actualizó. Abre la ficha de nuevo para comprobar los datos.")
        item = db.execute(
            f"""
            SELECT e.*,t.id AS same_scope,f.provider,f.source_field,f.license_id,o.retrieved_at,
                   EXISTS(SELECT 1 FROM entry WHERE parent=e.id) AS has_seasons
            FROM entry e LEFT JOIN tracking t ON {SAME_SCOPE}
            JOIN origin o ON o.source_id=e.source_id
            JOIN fact f ON f.entity_id=e.id AND f.value=e.title AND f.name LIKE 'title_%'
            WHERE e.id=? ORDER BY (f.lang IS e.title_lang) DESC, f.source_field LIMIT 1""",
            (eid,),
        ).fetchone()
        if not item or (saved and not item["same_scope"]):
            raise StaleProgress(
                "La ficha cambió o ya no está disponible. Conservamos tu registro en Mi lista."
            )
        if item["has_seasons"] and not saved:
            raise InvalidProgress("Elige una temporada para registrar los episodios por separado.")
        if action == "plan" and not saved:
            state, seen = "planned", 0
        elif action == "advance" and saved:
            if saved["state"] == "completed":
                raise InvalidProgress("Esta ficha ya está completada.")
            state, seen = "watching", saved["seen"] + 1
        elif action != "save":
            raise InvalidProgress("Acción de lista no válida.")
        state, seen = _validated(state, seen, item["episodes"])
        db.execute(
            """INSERT INTO tracking
          (id,state,seen,revision,updated_at,kind,parent,ordinal,title,provider,source_id,
           source_field,license_id,retrieved_at)
          VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
          ON CONFLICT(id) DO UPDATE SET state=excluded.state, seen=excluded.seen,
             revision=excluded.revision, updated_at=excluded.updated_at""",
            (
                eid,
                state,
                seen,
                secrets.token_hex(16),
                datetime.now(UTC).isoformat(timespec="microseconds"),
                item["kind"],
                item["parent"],
                item["ordinal"],
                item["title"],
                item["provider"],
                item["source_id"],
                item["source_field"],
                item["license_id"],
                item["retrieved_at"],
            ),
        )
        return state
