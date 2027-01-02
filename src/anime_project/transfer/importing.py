"""Preview, apply and resolve an import. Everything happens in the viewer's own database and in one transaction.

Reading the same file again changes nothing. A later export of the same account updates only what nobody has edited here.
A record that the viewer changed or removed by hand is never touched unless they ask for it.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from collections import Counter
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from .. import library
from ..library import InvalidProgress, StaleProgress
from .formats import Item, Listing, Unresolved
from .matching import Match, Matcher

ADD, SAME, UPDATE, CONFLICT, PENDING, IGNORED = ("add", "same", "update", "conflict", "pending", "ignored")
STATUSES = (ADD, UPDATE, CONFLICT, PENDING, SAME, IGNORED)
KEEP, REPLACE = "keep", "replace"


@dataclass(frozen=True, slots=True)
class Step:
    item: Item
    status: str
    match: Match
    entry: sqlite3.Row | None = None  # where it goes
    current: sqlite3.Row | None = None  # what the list has there
    previous: sqlite3.Row | None = None  # what an earlier import kept


@dataclass(slots=True)
class Draft:
    token: str
    source: str
    created_at: str
    steps: list[Step]
    unresolved: list[Unresolved]

    @property
    def counts(self) -> dict[str, int]:
        found = Counter(s.status for s in self.steps)
        return {status: found[status] for status in STATUSES}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _packed(listing: Listing) -> str:
    waiting = [[u.source, u.status, u.item.dump()] for u in listing.unresolved]
    return json.dumps({"items": [i.dump() for i in listing.items], "unresolved": waiting}, ensure_ascii=False)


def save_draft(db: sqlite3.Connection, listing: Listing) -> None:
    """One draft at a time: the last file. It waits in the viewer's database until they confirm or cancel."""
    values = (secrets.token_hex(16), listing.source, _packed(listing), _now())
    with db:
        db.execute("DELETE FROM import_draft")
        db.execute("INSERT INTO import_draft VALUES (1,?,?,?,?)", values)


def discard(db: sqlite3.Connection) -> None:
    with db:
        db.execute("DELETE FROM import_draft")


def load_draft(db: sqlite3.Connection) -> Draft | None:
    row = db.execute("SELECT * FROM import_draft").fetchone()
    if row is None:
        return None
    content = json.loads(row["items"])
    items = [Item.load(text) for text in content["items"]]
    waiting = [Unresolved(source, status, Item.load(text)) for source, status, text in content["unresolved"]]
    steps = plan(db, row["source"], items)
    return Draft(f"{row['token']}-{_seen(db, steps)}", row["source"], row["created_at"], steps, waiting)


def _seen(db: sqlite3.Connection, steps: list[Step]) -> str:
    """What the viewer saw: if the list or the catalogue change after the preview, it is not the same decision."""
    shown = [
        (s.status, s.entry["id"] if s.entry else None, s.current["revision"] if s.current else None)
        for s in steps
    ]
    edition = db.execute("SELECT fingerprint FROM edition").fetchone()[0]
    return hashlib.sha256(json.dumps([edition, shown]).encode()).hexdigest()[:16]


def adapt(item: Item, entry: sqlite3.Row) -> tuple[Item, tuple[str, ...]]:
    """The few things that the list cannot hold as the file says them. Each one is told and the original is kept."""
    notes = []
    if item.state == "planned" and item.seen:
        item = replace(item, state="paused")
        notes.append("planned_with_episodes")
    total = entry["episodes"]
    if total and item.state == "completed" and item.seen != total:
        item = replace(item, seen=total)
        notes.append("completed_count")
    if total and item.state == "watching" and item.seen == total:
        item = replace(item, state="completed")
        notes.append("watching_to_the_end")
    if (a := item.started) and (b := item.finished) and b[: len(a)] < a[: len(b)]:
        item = replace(item, started=None, finished=None)
        notes.append("reversed_dates")
    return item, tuple(notes)


def _values(item: Item) -> tuple:
    return (item.state, item.seen, item.score, item.started, item.finished, item.rewatches)


def plan(db: sqlite3.Connection, source: str, items: list[Item]) -> list[Step]:
    """What would happen, without writing. The same function decides the preview and the real import."""
    matcher = Matcher(db, source)
    before = {r["external_id"]: r for r in db.execute("SELECT * FROM imported WHERE source=?", (source,))}
    current = {r["id"]: r for r in db.execute("SELECT * FROM tracking")}
    earlier = [before[i.external_id] for i in items if i.external_id in before]
    decided = {r["entry_id"] for r in earlier if r["entry_id"] and r["status"] != IGNORED}
    steps = []
    for item, match in zip(items, matcher.find_all(items), strict=True):
        previous = before.get(item.external_id)
        if previous and previous["entry_id"] in matcher.entries:
            match = Match(previous["entry_id"], "chosen_before")  # what was decided once is not asked again
        elif match.entry_id in decided:
            match = Match(None, "several_for_one", (match.entry_id,))  # of another work of the file
        entry, now = matcher.entries.get(match.entry_id), current.get(match.entry_id)
        if now and any(now[k] != entry[k] for k in ("kind", "parent", "ordinal")):
            # The list keeps a record of another season under this entry. Only the viewer can untangle it.
            match, entry = Match(None, "moved", (match.entry_id,)), None
        if entry is not None and not now and matcher.children.get(entry["id"]):
            # Chosen when the series was a single entry. Now it has seasons and the progress goes in one of them.
            match, entry = Match(None, "moved", (entry["id"],)), None
        step = Step(item, PENDING, match, entry, now, previous)
        step = replace(step, status=_status(step))
        if step.status == PENDING and entry is not None and item.state:
            step = replace(step, match=Match(entry["id"], "too_many"))
        steps.append(step)
    return steps


def _status(step: Step) -> str:
    item, previous, now = step.item, step.previous, step.current
    if previous and previous["status"] == IGNORED:
        return IGNORED
    if step.entry is None or not item.state:
        return PENDING
    wanted = adapt(item, step.entry)[0]
    if now is not None and _values(wanted) == tuple(now[k] for k in ("state", "seen", *library.DETAILS)):
        return SAME
    if step.entry["episodes"] and wanted.seen > step.entry["episodes"]:
        return PENDING  # the list refuses it, and one work must not stop the others
    if now is None:
        # Linked or written once and no longer in the list: the viewer removed it here.
        return CONFLICT if previous and (previous["status"] == "linked" or previous["applied"]) else ADD
    return UPDATE if previous and previous["applied"] == now["revision"] else CONFLICT


def confirm(db: sqlite3.Connection, root: Path, token: str, policy: str = KEEP) -> dict[str, int]:
    """Apply the draft that the viewer has seen. A second click finds no draft and changes nothing."""
    if policy not in (KEEP, REPLACE):
        raise InvalidProgress("Elige qué hacer con las obras que ya tenías.")
    with db:
        db.execute("BEGIN IMMEDIATE")
        draft = load_draft(db)
        if draft is None or draft.token.split("-")[0] != token.split("-")[0]:
            raise StaleProgress("Esa vista previa ya no está disponible. Elige el archivo de nuevo.")
        if draft.token != token:
            raise StaleProgress(
                "Tu lista cambió después de la vista previa. Ábrela otra vez antes de importar."
            )
        library.backup(root, reason="import")
        done = Counter()
        for step in draft.steps:
            done[_apply(db, draft.source, step, policy)] += 1
        for u in draft.unresolved:
            db.execute(
                """INSERT INTO imported (source,external_id,item,status,reason,imported_at) VALUES (?,?,?,?,?,?)
                   ON CONFLICT(source,external_id) DO NOTHING""",
                (u.source, u.item.external_id, u.item.dump(), u.status, "waiting_before", _now()),
            )
        db.execute("DELETE FROM import_draft")
    return {status: done[status] for status in (*STATUSES, "kept")}


def _apply(db: sqlite3.Connection, source: str, step: Step, policy: str) -> str:
    item, status, previous = step.item, step.status, step.previous
    applied = previous["applied"] if previous else None
    if status in (PENDING, IGNORED):
        # What was decided or written before is kept: a later file, or a later catalogue, may make it useful again.
        reason = step.match.reason if item.state else "unknown_state"
        entry_id = step.entry["id"] if step.entry is not None else previous["entry_id"] if previous else None
        _keep(
            db, source, item, status, previous["reason"] if status == IGNORED else reason, entry_id, applied
        )
        return status
    if status in (ADD, UPDATE) or status == CONFLICT and policy == REPLACE:
        applied = put(db, item, step.entry["id"])
        outcome = status
    else:
        if status == SAME and not previous:
            # Already equal the first time: a later file may update it as if the import had written it.
            applied = step.current["revision"]
        outcome = SAME if status == SAME else "kept"
    _keep(db, source, item, "linked", step.match.reason, step.entry["id"], applied)
    return outcome


def put(db: sqlite3.Connection, item: Item, entry_id: str) -> str:
    target = library.find(db, entry_id)
    item, _ = adapt(item, target)
    return library.write(db, target, item.state, item.seen, {k: getattr(item, k) for k in library.DETAILS})


def _keep(
    db, source: str, item: Item, status: str, reason: str, entry_id: str | None, applied: str | None
) -> None:
    db.execute(
        """INSERT INTO imported (source,external_id,item,status,reason,entry_id,applied,imported_at)
           VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(source,external_id) DO UPDATE SET item=excluded.item,
           status=excluded.status,reason=excluded.reason,entry_id=excluded.entry_id,applied=excluded.applied,
           imported_at=excluded.imported_at""",
        (source, item.external_id, item.dump(), status, reason, entry_id, applied, _now()),
    )


@dataclass(frozen=True, slots=True)
class Waiting:
    number: int
    source: str
    item: Item
    status: str
    reason: str


def waiting(
    db: sqlite3.Connection, status: str = "pending", *, limit: int = 50, offset: int = 0
) -> list[Waiting]:
    rows = db.execute(
        "SELECT * FROM imported WHERE status=? ORDER BY number LIMIT ? OFFSET ?", (status, limit, offset)
    )
    return [Waiting(r["number"], r["source"], Item.load(r["item"]), r["status"], r["reason"]) for r in rows]


def waiting_count(db: sqlite3.Connection) -> dict[str, int]:
    return dict(db.execute("SELECT status,count(*) FROM imported GROUP BY status"))


def get_waiting(db: sqlite3.Connection, number: int) -> Waiting | None:
    r = db.execute("SELECT * FROM imported WHERE number=? AND status<>'linked'", (number,)).fetchone()
    return Waiting(r["number"], r["source"], Item.load(r["item"]), r["status"], r["reason"]) if r else None


def candidates(db: sqlite3.Connection, records: list[Waiting]) -> dict[int, tuple[str, ...]]:
    """What the catalogue has closest to each record. Only to help the viewer: none of them is the answer."""
    found, matchers = {}, {}
    for r in records:
        matcher = matchers.setdefault(r.source, None) or Matcher(db, r.source)
        matchers[r.source] = matcher
        match = matcher.find(r.item)
        found[r.number] = (match.entry_id,) if match.entry_id else match.candidates
    return found


def resolve(db: sqlite3.Connection, number: int, action: str, entry_id: str = "", state: str = "") -> str:
    """The viewer's decision about one pending record. A record already in the list is linked and not overwritten."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        record = get_waiting(db, number)
        if record is None:
            raise StaleProgress("Esa obra ya estaba resuelta.")
        if action in ("ignore", "restore"):
            status = "ignored" if action == "ignore" else "pending"
            db.execute("UPDATE imported SET status=? WHERE number=?", (status, number))
            return status
        if action != "link":
            raise InvalidProgress("Acción de importación no válida.")
        target = library.find(db, entry_id)
        if target is None:
            raise StaleProgress("La ficha ya no está disponible. Busca otra.")
        if target["has_seasons"]:
            raise InvalidProgress("Elige una temporada para registrar los episodios por separado.")
        item = record.item
        if not item.state:
            if state not in library.STATES:
                raise InvalidProgress("El archivo no dice un estado conocido. Elige uno.")
            item = replace(item, state=state)
        total = target["episodes"]
        if total and item.seen > total:
            raise InvalidProgress(
                f"El archivo dice {item.seen} episodios vistos y esta ficha tiene {total}. Elige otra."
            )
        applied = None
        kept = db.execute("SELECT 1 FROM tracking WHERE id=?", (entry_id,)).fetchone()
        if kept and not target["same_scope"]:
            raise InvalidProgress(
                "Tu lista guarda en esa ficha el progreso de otra temporada. Quita ese registro de Mi lista y vuelve a intentarlo."
            )
        if not kept:
            applied = put(db, item, entry_id)
        db.execute(
            "UPDATE imported SET status='linked',reason='chosen',entry_id=?,applied=? WHERE number=?",
            (entry_id, applied, number),
        )
        return "kept" if kept else "linked"
