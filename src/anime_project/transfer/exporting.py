"""The viewer's list in an open format. docs/phase2/LIBRARY_IMPORT.md describes every field; OwnList reads it back."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

from .formats import OwnList


def export(db: sqlite3.Connection) -> str:
    """Everything that the viewer wrote, and the records of other sites that are still without an entry."""
    sites: dict[str, dict[str, list[str]]] = {}
    for f in db.execute(
        """SELECT t.id,f.qualifier,f.value FROM tracking t JOIN fact f ON f.entity_id=t.id
           WHERE f.name='external_id' ORDER BY t.id,f.qualifier,f.value"""
    ):
        sites.setdefault(f["id"], {}).setdefault(f["qualifier"], []).append(f["value"])
    entries = [
        {
            "wikidata": r["source_id"],
            "title": f"{r['series']} · Temporada {r['ordinal']}" if r["series"] else r["title"],
            "kind": r["kind"],
            "series": r["series_source"],
            "ordinal": r["ordinal"],
            "state": r["state"],
            "seen": r["seen"],
            "score": r["score"] / 10 if r["score"] else None,
            "started": r["started"],
            "finished": r["finished"],
            "rewatches": r["rewatches"],
            "updated_at": r["updated_at"],
            "other_ids": sites.get(r["id"], {}),
        }
        for r in db.execute(
            """SELECT t.*,p.title AS series,p.source_id AS series_source FROM tracking t
               LEFT JOIN entry p ON p.id=t.parent ORDER BY t.updated_at DESC,t.id"""
        )
    ]
    unresolved = [
        {
            "source": r["source"],
            "external_id": r["external_id"],
            "status": r["status"],
            "record": json.loads(r["item"]),
        }
        for r in db.execute("SELECT * FROM imported WHERE status<>'linked' ORDER BY number")
    ]
    document = {
        "format": OwnList.FORMAT,
        "version": OwnList.VERSION,
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "entries": entries,
        "unresolved": unresolved,
    }
    return json.dumps(document, ensure_ascii=False, indent=1) + "\n"
