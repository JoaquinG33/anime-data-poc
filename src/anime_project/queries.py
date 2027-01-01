"""Bounded, read-only views of the catalogue and the local viewing log."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from anime_poc.normalize import title_key

from .library import SAME_SCOPE, STATES

KINDS = {
    "tv": "Serie de TV",
    "season": "Temporada",
    "movie": "Película",
    "ova": "OVA",
    "ona": "ONA",
    "special": "Especial",
    "short": "Corto",
}
QUARTERS = {"1": "Invierno", "2": "Primavera", "3": "Verano", "4": "Otoño"}
SORTS = {
    "seasons": "Más temporadas",
    "recent": "Más recientes",
    "oldest": "Más antiguos",
    "title": "Título A–Z",
}
PAGE_SIZE = 20
MAX_QUERY = 300
SEASON_TERM = re.compile(r"^(.+?)\s+(?:temporada|season|t|s)\s*([1-9][0-9]{0,5})$", re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class Filters:
    q: str = ""
    kind: str = ""
    year: str = ""
    quarter: str = ""
    sort: str = ""
    state: str = ""
    page: int = 1

    @classmethod
    def parse(cls, args: Mapping[str, str], *, library: bool = False) -> Filters:
        query = args.get("q", "").strip()
        if len(query) > MAX_QUERY or any(ord(c) < 32 for c in query):
            raise ValueError(f"Busca con un título de hasta {MAX_QUERY} caracteres.")
        year = args.get("year", "")
        if year and not re.fullmatch(r"(?:19|20)[0-9]{2}|2100", year):
            raise ValueError("Elige un año de la lista.")
        page = args.get("page", "1")
        if not re.fullmatch(r"[1-9][0-9]{0,5}", page):
            raise ValueError("El número de página no es válido.")
        selections = {}
        for name, allowed in (
            ("kind", KINDS),
            ("quarter", QUARTERS),
            ("sort", SORTS),
            ("state", STATES if library else {}),
        ):
            value = args.get(name, "")
            if value and value not in allowed:
                raise ValueError("Hay un filtro que no está disponible.")
            selections[name] = value
        return cls(q=query, year=year, page=int(page), **selections)

    def params(self, **changes) -> dict:
        values = {**asdict(self), **changes}
        return {k: v for k, v in values.items() if v and not (k == "page" and v == 1)}


@dataclass(slots=True)
class Results:
    rows: list[sqlite3.Row]
    total: int
    page: int
    pages: int


# Aliases of the parent are indexed for every season. Only the season's own facts supply totals and dates.
COLUMNS = """
    e.id, e.source_id, e.title, e.title_lang, e.japanese, e.kind, e.parent, e.ordinal,
    e.premiere, e.ending, e.episodes, e.declared_seasons, e.studio, e.genre,
    p.title AS series, p.title_lang AS series_lang,
    t.state, t.seen, t.revision, t.updated_at,
    (SELECT count(*) FROM entry child WHERE child.parent=e.id) AS children,
    EXISTS(SELECT 1 FROM caution WHERE id=e.id) AS caution,
    EXISTS(SELECT 1 FROM tracking WHERE id=e.id) AS has_record
"""
JOINED = f"FROM entry e LEFT JOIN tracking t ON {SAME_SCOPE} LEFT JOIN entry p ON p.id=e.parent"
LIST_JOINED = f"FROM tracking t LEFT JOIN entry e ON {SAME_SCOPE} LEFT JOIN entry p ON p.id=e.parent"
LIST_COLUMNS = """, t.id AS saved_id, t.title AS saved_title, t.kind AS saved_kind, t.ordinal AS saved_ordinal,
                  t.source_id AS saved_source, t.provider AS saved_provider,
                  t.source_field AS saved_field, t.license_id AS saved_license, t.retrieved_at AS saved_at"""


def _where(filters: Filters, library: bool) -> tuple[str, str, str, dict]:
    args = {}
    where = []
    joins = LIST_JOINED if library else JOINED
    rank = ""
    if filters.kind:
        where.append(("t" if library else "e") + ".kind=:kind")
        args["kind"] = filters.kind
    if filters.year:
        where.append("substr(e.premiere,1,4)=:year")
        args["year"] = filters.year
    if filters.quarter:
        where.append("((CAST(substr(e.premiere,6,2) AS INTEGER)+2)/3)=:quarter")
        args["quarter"] = int(filters.quarter)
    if library and filters.state:
        where.append("t.state=:state")
        args["state"] = filters.state
    if filters.q:
        text = filters.q
        # A suffix can be part of an actual title. An exact alias still wins even when
        # the source uses a different season number or represents the sequel as a work.
        season = SEASON_TERM.fullmatch(text)
        if season and title_key(season[1]):
            text = season[1]
            args["ordinal"] = int(season[2])
        key = title_key(text)
        if not key:
            where.append("instr(e.title,:raw)>0")
            args["raw"] = text
        else:
            args["key"] = key
            args["full_title"] = title_key(filters.q)
            args["qid"] = text.upper()
            joins += """ LEFT JOIN (
                SELECT entity_id,min(CASE WHEN key=:full_title THEN 0 WHEN key=:key THEN 1
                    WHEN instr(key,:key)=1 THEN 2 ELSE 3 END) AS score
                FROM title_index WHERE instr(key,:key)>0 GROUP BY entity_id
                ) hits ON hits.entity_id=e.id"""
            match = "hits.score IS NOT NULL OR e.source_id=:qid"
            if "ordinal" in args:
                match = f"hits.score=0 OR (({match} OR p.source_id=:qid) AND e.ordinal=:ordinal)"
            if library:
                match += " OR (e.id IS NULL AND instr(title_key(t.title),:full_title)>0)"
            where.append(f"({match})")
            if not filters.sort:
                rank = """CASE WHEN e.source_id=:qid THEN -1 ELSE coalesce(hits.score,4) END,
                          CASE WHEN e.sort_title=:full_title THEN 0 WHEN e.parent IS NULL THEN 1 ELSE 2 END,
                          coalesce(e.ordinal,0),"""
    return joins, " WHERE " + " AND ".join(where) if where else "", rank, args


def browse(db: sqlite3.Connection, filters: Filters, *, library: bool = False) -> Results:
    if library:
        db.create_function("title_key", 1, title_key, deterministic=True)
    joins, where, rank, args = _where(filters, library)
    columns = COLUMNS + (LIST_COLUMNS if library else "")
    total = db.execute(f"SELECT count(*) {joins}{where}", args).fetchone()[0]
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(filters.page, pages)
    order = {
        "title": "e.sort_title",
        "oldest": "e.premiere IS NULL,e.premiere",
        "recent": "e.premiere DESC",
        "seasons": "children DESC,e.premiere DESC",
    }
    if filters.sort:
        ordering = order[filters.sort]
    elif library:
        ordering = "t.updated_at DESC"
    elif not filters.q and filters.kind in {"", "tv"}:
        ordering = order["seasons"]
    else:
        ordering = "e.premiere DESC"
    args |= {"limit": PAGE_SIZE, "offset": (page - 1) * PAGE_SIZE}
    rows = db.execute(
        f"""SELECT {columns} {joins}{where}
             ORDER BY {rank}{ordering},e.sort_title,coalesce(e.id,t.id)
             LIMIT :limit OFFSET :offset""",
        args,
    ).fetchall()
    return Results(rows, total, page, pages)


def shortcuts(db: sqlite3.Connection, rows: list[sqlite3.Row]) -> dict:
    """Only use actual ordinal claims, even in the first few buttons of a long series."""
    ids = [r["id"] for r in rows if r["children"]]
    if not ids:
        return {}
    placeholders = ",".join("?" for _ in ids)
    groups = {eid: [] for eid in ids}
    for season in db.execute(
        f"""SELECT e.id,e.parent,e.ordinal,t.state FROM entry e
            LEFT JOIN tracking t ON {SAME_SCOPE} WHERE e.parent IN ({placeholders})
            ORDER BY e.parent, e.ordinal""",
        ids,
    ):
        groups[season["parent"]].append(season)
    return groups


def years(db: sqlite3.Connection) -> list[str]:
    return [
        row[0]
        for row in db.execute(
            "SELECT DISTINCT substr(premiere,1,4) AS year FROM entry WHERE premiere IS NOT NULL ORDER BY year DESC"
        )
    ]


def get_entry(db: sqlite3.Connection, eid: str) -> sqlite3.Row | None:
    return db.execute(f"SELECT {COLUMNS} {JOINED} WHERE e.id=?", (eid,)).fetchone()


def _related(db: sqlite3.Connection, item: sqlite3.Row) -> list[sqlite3.Row]:
    """Only named relationships. An external id never creates a related item."""
    return db.execute(
        """
      WITH linked AS (
        SELECT target.id AS other,f.qualifier AS relation FROM fact f
        JOIN entry target ON target.source_id=f.value
        WHERE f.entity_id=:eid AND f.name='relation' AND f.qualifier IN ('follows','followed_by')
        UNION
        SELECT entity_id, CASE qualifier WHEN 'follows' THEN 'followed_by' ELSE 'follows' END FROM fact
        WHERE name='relation' AND value=:source AND qualifier IN ('follows','followed_by')
      )
      SELECT e.id,e.title,e.title_lang,e.premiere,e.kind,e.ordinal,linked.relation
      FROM linked JOIN entry e ON e.id=linked.other WHERE e.id<>:eid
      ORDER BY e.premiere IS NULL,e.premiere,e.title,e.id""",
        {"eid": item["id"], "source": item["source_id"]},
    ).fetchall()


def _franchises(db: sqlite3.Connection, eid: str, parent: str | None) -> list[dict]:
    # State which claim established membership: it can belong to the series, not the season.
    groups = db.execute(
        """SELECT entity_id,qualifier,value,lang,source_field FROM fact
        WHERE name='franchise_title' AND entity_id IN (?,?)
        ORDER BY (entity_id=?) DESC, CASE lang WHEN 'es' THEN 1 WHEN 'en' THEN 2
            WHEN 'mul' THEN 3 ELSE 4 END, value""",
        (eid, parent, eid),
    )
    found = {}
    for g in groups:
        qid = g["qualifier"]
        if qid in found:
            continue
        members = db.execute(
            """SELECT DISTINCT e.id,e.title,e.title_lang,e.kind,e.ordinal,e.premiere
              FROM fact f JOIN entry e ON e.id=f.entity_id WHERE f.name='relation'
              AND f.qualifier='franchise' AND f.value=? AND e.id<>?
              AND e.id<>coalesce(?, '') AND e.parent IS NULL
              ORDER BY e.premiere IS NULL,e.premiere,e.title,e.id""",
            (qid, eid, parent),
        ).fetchall()
        found[qid] = {
            "label": g["value"],
            "lang": g["lang"],
            "qid": qid,
            "members": members,
            "via_parent": g["entity_id"] != eid,
        }
    return list(found.values())


def detail(db: sqlite3.Connection, item: sqlite3.Row) -> dict:
    eid, family = item["id"], item["parent"] or item["id"]
    seasons = db.execute(
        f"SELECT {COLUMNS} {JOINED} WHERE e.parent=? ORDER BY e.ordinal", (family,)
    ).fetchall()
    facts = db.execute(
        """SELECT f.*,o.retrieved_at,m.url,l.name AS license_name,l.url AS license_url
        FROM fact f JOIN origin o USING(source_id,provider) JOIN member m USING(entity_id,provider,source_id)
        JOIN license l USING(license_id) WHERE f.entity_id=?
        ORDER BY f.name,CASE f.lang WHEN 'es' THEN 1 WHEN 'en' THEN 2 WHEN 'ja' THEN 3 ELSE 4 END,
        f.value,f.source_field""",
        (eid,),
    ).fetchall()
    cautions = {
        r[0]
        for r in db.execute(
            """SELECT reason FROM caution WHERE id=?
        OR (id=? AND reason IN ('ordinal_over_total','same_title_date','season_before_start',
                                'season_after_end','season_episode_sum'))""",
            (eid, family),
        )
    }
    duplicates = []
    if "same_title_date" in cautions:
        duplicates = db.execute(
            """SELECT e.id,e.title,e.title_lang,e.source_id,e.episodes,e.premiere,e.kind,e.ordinal
           FROM entry e JOIN entry p USING(kind,premiere,sort_title)
           WHERE p.id IN (?,?) AND e.id<>p.id ORDER BY e.id""",
            (family, eid),
        ).fetchall()
    return {
        "item": item,
        "seasons": seasons,
        "facts": facts,
        "cautions": cautions,
        "duplicates": duplicates,
        "related": _related(db, item),
        "franchises": _franchises(db, eid, item["parent"]),
    }
