"""The viewer owns this database. It is independent of both catalogue slots."""

from __future__ import annotations

import re
import secrets
import sqlite3
from contextlib import closing, suppress
from datetime import UTC, date, datetime
from pathlib import Path
from time import sleep

from anime_poc.poc2.sync import UnsafeUpdate

from . import audit
from .release import active

STATES = {
    "watching": "Viendo",
    "planned": "Por ver",
    "paused": "En pausa",
    "completed": "Completado",
    "dropped": "Abandonado",
}
MAX_SEEN = 999_999
BACKUPS = 10
# The same source id may come back describing a different level, series or ordinal.
SAME_SCOPE = """t.id=e.id AND t.kind=e.kind AND t.parent IS e.parent AND t.ordinal IS e.ordinal
                AND t.source_id=e.source_id"""
VERSION = 1  # PRAGMA user_version. 0: three states and no score, dates or imports
TABLE = """(
    id TEXT PRIMARY KEY,
    state TEXT NOT NULL CHECK (state IN ('planned','watching','paused','completed','dropped')),
    seen INTEGER NOT NULL CHECK (seen>=0 AND seen<=999999),
    revision TEXT NOT NULL, updated_at TEXT NOT NULL,
    kind TEXT NOT NULL, parent TEXT, ordinal INTEGER,
    title TEXT NOT NULL, provider TEXT NOT NULL, source_id TEXT NOT NULL,
    source_field TEXT NOT NULL, license_id TEXT NOT NULL, retrieved_at TEXT NOT NULL,
    score INTEGER CHECK (score BETWEEN 1 AND 100),
    started TEXT, finished TEXT,
    rewatches INTEGER NOT NULL DEFAULT 0 CHECK (rewatches BETWEEN 0 AND 9999),
    CHECK (state<>'planned' OR seen=0)
)"""
# What came in a file is kept as it came, matched or not. ``applied`` is the revision that the import wrote: if the
# list still has it, nobody has edited the record since.
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS tracking {TABLE};
CREATE INDEX IF NOT EXISTS tracking_updated ON tracking(updated_at);
CREATE TABLE IF NOT EXISTS imported (
    number INTEGER PRIMARY KEY, source TEXT NOT NULL, external_id TEXT NOT NULL,
    item TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('linked','pending','ignored')),
    reason TEXT NOT NULL, entry_id TEXT, applied TEXT, imported_at TEXT NOT NULL,
    UNIQUE (source, external_id)
);
CREATE TABLE IF NOT EXISTS import_draft (
    only INTEGER PRIMARY KEY CHECK (only=1), token TEXT NOT NULL, source TEXT NOT NULL,
    items TEXT NOT NULL, created_at TEXT NOT NULL
);
"""
PARTIAL_DATE = re.compile(r"(?:19|20)[0-9]{2}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12][0-9]|3[01]))?)?")
DETAILS = ("score", "started", "finished", "rewatches")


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
    path, fresh = root / "library.sqlite", root / "library.restoring"
    if not path.exists() and fresh.exists():
        # A restore stopped between its two last steps.
        _check(fresh, "La recuperación de una copia quedó a medias. Repítela con restore-list.")
        _move(fresh, path)
    if path.exists():
        version = _check(path, empty=True)  # a first start that stopped leaves an empty file
        if version > VERSION:
            raise UnsafeUpdate("Tu lista es de una versión más nueva del programa. No se ha modificado.")
        backup(root, daily=version == VERSION)
    with closing(sqlite3.connect(path)) as db:
        _migrate(db)


DAMAGED = "Tu lista está dañada y no se ha tocado. Recupera una copia con restore-list."


def _check(path: Path, problem: str = DAMAGED, *, empty: bool = False) -> int:
    """Never write over a damaged list: say where the copies are.

    It opens to write because only then can SQLite undo what a crash left halfway. A list in that state is not damaged.
    """
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=rw", uri=True)) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master")}
            if ("tracking" in tables or empty and not tables) and db.execute("PRAGMA quick_check").fetchone()[
                0
            ] == "ok":
                return db.execute("PRAGMA user_version").fetchone()[0]
    except sqlite3.DatabaseError as exc:
        code = getattr(exc, "sqlite_errorcode", sqlite3.SQLITE_CORRUPT) & 0xFF
        if code not in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB):
            raise UnsafeUpdate(
                "No se puede abrir tu lista. Quizá la tenga abierta otro programa: ciérralo y vuelve a intentarlo."
            ) from exc
    raise UnsafeUpdate(problem)


def _move(source: Path, target: Path) -> None:
    """Rename. On Windows an antivirus may hold a new file for an instant."""
    for wait in (0.05, 0.1, 0.2, 0.4, 0):
        try:
            source.replace(target)
            return
        except PermissionError:
            if not wait:
                raise
            sleep(wait)


def _migrate(db: sqlite3.Connection) -> None:
    """Add states and columns. SQLite cannot widen a CHECK, so the table is copied in one transaction."""
    db.isolation_level = None
    db.execute("BEGIN IMMEDIATE")
    try:
        old = db.execute("SELECT 1 FROM sqlite_master WHERE name='tracking'").fetchone()
        if old and db.execute("PRAGMA user_version").fetchone()[0] == 0:
            columns = ",".join(r[1] for r in db.execute("PRAGMA table_info(tracking)"))
            db.execute("ALTER TABLE tracking RENAME TO tracking_before")
            db.execute(f"CREATE TABLE tracking {TABLE}")
            db.execute(f"INSERT INTO tracking ({columns}) SELECT {columns} FROM tracking_before")
            db.execute("DROP TABLE tracking_before")
        for statement in filter(str.strip, SCHEMA.split(";\n")):
            db.execute(statement)
        db.execute(f"PRAGMA user_version={VERSION}")
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


def backup(root: Path, *, daily: bool = False, reason: str = "") -> Path | None:
    """A copy of the viewer's list, the only data that nobody can download again. The last ones of each reason are kept."""
    path, folder = root / "library.sqlite", root / "backups"
    now = datetime.now(UTC)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='tracking'").fetchone() or not (
            db.execute("SELECT 1 FROM tracking LIMIT 1").fetchone()
        ):
            return None
        folder.mkdir(exist_ok=True)
        if daily and not all(map(_reason, folder.glob(f"library-{now:%Y%m%d}-*.sqlite"))):
            return None
        target = folder / f"library-{now:%Y%m%d-%H%M%S-%f}{reason and '-' + reason}.sqlite"
        # Two programs that start together can read the same time in the clock of Windows.
        partial = folder / f"{secrets.token_hex(8)}.partial"
        with closing(sqlite3.connect(partial)) as copy:
            db.backup(copy)
        _move(partial, target)
    # A day with many imports must not push out the copies of other days.
    alike = [c for c in sorted(folder.glob("library-*.sqlite")) if reason == _reason(c)]
    for old in alike[:-BACKUPS]:
        old.unlink(missing_ok=True)
    return target


def _reason(copy: Path) -> str:
    return "".join(copy.stem.split("-")[4:])


def copies(root: Path) -> list[dict]:
    """Newest first. A copy that cannot be read has no number of works, and the others are still shown."""
    found = []
    for path in sorted((root / "backups").glob("library-*.sqlite"), reverse=True):
        works = None
        with suppress(sqlite3.DatabaseError), closing(sqlite3.connect(path)) as db:
            works = db.execute("SELECT count(*) FROM tracking").fetchone()[0]
        found.append({"name": path.name, "works": works})
    return found


def restore(root: Path, name: str | None = None) -> tuple[Path, Path | None]:
    """Put a copy in use. The current file is set aside, never deleted."""
    copies = sorted((root / "backups").glob("library-*.sqlite"))
    chosen = next((c for c in reversed(copies) if name in (None, c.name)), None)
    if chosen is None:
        raise UnsafeUpdate(
            "No hay ninguna copia de tu lista con ese nombre." if name else "No hay copias de tu lista."
        )
    _check(chosen, "Esa copia está dañada. Elige otra.")
    path, aside = root / "library.sqlite", None
    if path.exists():
        with suppress(UnsafeUpdate):
            _check(path)  # finish what a crash left halfway, so that what is set aside is whole
    journals = [Path(f"{path}{end}") for end in ("-journal", "-wal", "-shm")]
    fresh = root / "library.restoring"
    fresh.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(chosen)) as db, closing(sqlite3.connect(fresh)) as copy:
            db.backup(copy)
        if path.exists():
            aside = root / f"library.set-aside-{datetime.now(UTC):%Y%m%d-%H%M%S-%f}.sqlite"
            # An unfinished journal belongs to the file that leaves. Beside the copy it would damage it.
            for journal in filter(Path.exists, journals):
                journal.replace(f"{aside}{journal.name.removeprefix(path.name)}")
            _move(path, aside)
        _move(fresh, path)
    except BaseException:
        if path.exists():  # nothing changed. Without a list, the next start finishes the work
            fresh.unlink(missing_ok=True)
        raise
    return chosen, aside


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
    if total is not None and seen == total and state == "watching":
        state = "completed"
    return state, seen


def checked_details(values: dict) -> dict:
    """Score in hundredths, so that other scales fit without loss, and dates with the precision that the viewer knows."""
    score, rewatches = values.get("score"), values.get("rewatches") or 0
    if score is not None and (type(score) is not int or not 1 <= score <= 100):
        raise InvalidProgress("La puntuación va de 0,1 a 10.")
    if type(rewatches) is not int or not 0 <= rewatches <= 9999:
        raise InvalidProgress("Indica cuántas veces la volviste a ver, entre 0 y 9999.")
    dates = {}
    for field in ("started", "finished"):
        value = values.get(field) or None
        if value is not None:
            if not PARTIAL_DATE.fullmatch(value):
                raise InvalidProgress("Escribe la fecha como año, año-mes o año-mes-día.")
            if len(value) == 10:
                try:
                    date.fromisoformat(value)
                except ValueError as exc:
                    raise InvalidProgress("Esa fecha no existe. Revisa el día y el mes.") from exc
        dates[field] = value
    start, end = dates["started"], dates["finished"]
    if start and end and end[: len(start)] < start[: len(end)]:
        raise InvalidProgress("La fecha final es anterior a la de inicio.")
    return {"score": score, "rewatches": rewatches, **dates}


def change(
    db: sqlite3.Connection,
    eid: str,
    action: str,
    revision: str,
    *,
    state: str = "",
    seen: int = 0,
    edition: str | None = None,
    details: dict | None = None,
) -> str:
    """Compare and write atomically. A replay cannot add an episode twice. Without ``details`` they stay as they are."""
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
        item = find(db, eid)
        if not item or (saved and not item["same_scope"]):
            raise StaleProgress(
                "La ficha cambió o ya no está disponible. Conservamos tu registro en Mi lista."
            )
        if item["has_seasons"] and not saved:
            raise InvalidProgress("Elige una temporada para registrar los episodios por separado.")
        if action == "plan" and not saved:
            state, seen = "planned", 0
        elif action == "advance" and saved:
            if saved["state"] == "completed" or item["episodes"] and saved["seen"] >= item["episodes"]:
                raise InvalidProgress("Ya registraste todos los episodios de esta ficha.")
            state, seen = "watching", saved["seen"] + 1
        elif action != "save":
            raise InvalidProgress("Acción de lista no válida.")
        if details is None:
            details = {k: saved[k] for k in DETAILS} if saved else {}
        write(db, item, state, seen, details)
        return db.execute("SELECT state FROM tracking WHERE id=?", (eid,)).fetchone()[0]


def find(db: sqlite3.Connection, eid: str) -> sqlite3.Row | None:
    """An entry with what the list keeps about it: where its title comes from and whether the saved scope is the same."""
    return db.execute(
        f"""
        SELECT e.*,t.id AS same_scope,f.provider,f.source_field,f.license_id,o.retrieved_at,
               EXISTS(SELECT 1 FROM entry WHERE parent=e.id) AS has_seasons
        FROM entry e LEFT JOIN tracking t ON {SAME_SCOPE}
        JOIN origin o ON o.source_id=e.source_id
        JOIN fact f ON f.entity_id=e.id AND f.value=e.title AND f.name LIKE 'title_%'
        WHERE e.id=? ORDER BY (f.lang IS e.title_lang) DESC, f.source_field LIMIT 1""",
        (eid,),
    ).fetchone()


def write(db: sqlite3.Connection, item: sqlite3.Row, state: str, seen: int, details: dict) -> str:
    """The only place that writes a record. The caller holds the transaction and has checked the revision."""
    state, seen = _validated(state, seen, item["episodes"])
    details = checked_details(details)
    revision = secrets.token_hex(16)
    values = {
        "id": item["id"],
        "state": state,
        "seen": seen,
        "revision": revision,
        "updated_at": datetime.now(UTC).isoformat(timespec="microseconds"),
        **{k: item[k] for k in ("kind", "parent", "ordinal", "title", "provider", "source_id", "source_field",
                                "license_id", "retrieved_at")},
        **details,
    }  # fmt: skip
    db.execute(
        f"""INSERT INTO tracking ({",".join(values)}) VALUES ({",".join(":" + k for k in values)})
            ON CONFLICT(id) DO UPDATE SET state=excluded.state,seen=excluded.seen,revision=excluded.revision,
            updated_at=excluded.updated_at,score=excluded.score,started=excluded.started,
            finished=excluded.finished,rewatches=excluded.rewatches""",
        values,
    )
    return revision
