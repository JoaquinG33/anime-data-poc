"""Bounded, read-only views of the catalogue and the local viewing log."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import asdict, dataclass

from rapidfuzz import fuzz, process

from anime_poc.normalize import fold, title_key

from .library import SAME_SCOPE, STATES
from .projection import sound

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
LIST_SORTS = {"activity": "Actividad reciente"}
PAGE_SIZE = 20
MAX_QUERY = 300
SIMILAR = 78  # RapidFuzz ratio. Measured with seeded typing errors: docs/phase2/ALGORITHM_EVALUATION.md
MAX_SIMILAR = 30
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
            ("sort", SORTS | (LIST_SORTS if library else {})),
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
    match: str = ""  # how a title was found when nobody has the text as written: 'words' or 'similar'
    missing_season: int | None = None  # the season that was asked for and is not in the results
    season_exists: bool = False  # the catalogue has it, but not inside these filters or this list


# Aliases of the parent are indexed for every season. Only the season's own facts supply totals and dates.
COLUMNS = """
    e.id, e.source_id, e.title, e.title_lang, e.japanese, e.kind, e.parent, e.ordinal,
    e.premiere, e.ending, e.episodes, e.declared_seasons, e.studio, e.genre,
    p.title AS series, p.title_lang AS series_lang, p.japanese AS series_japanese, p.genre AS series_genre,
    t.state, t.seen, t.revision, t.updated_at, t.score, t.started, t.finished, t.rewatches,
    (SELECT count(*) FROM entry child WHERE child.parent=e.id) AS children,
    EXISTS(SELECT 1 FROM caution WHERE id=e.id AND level='warning') AS caution,
    EXISTS(SELECT 1 FROM tracking WHERE id=e.id) AS has_record
"""
JOINED = f"FROM entry e LEFT JOIN tracking t ON {SAME_SCOPE} LEFT JOIN entry p ON p.id=e.parent"
LIST_JOINED = f"FROM tracking t LEFT JOIN entry e ON {SAME_SCOPE} LEFT JOIN entry p ON p.id=e.parent"
LIST_COLUMNS = """, t.id AS saved_id, t.title AS saved_title, t.kind AS saved_kind, t.ordinal AS saved_ordinal,
                  t.source_id AS saved_source, t.provider AS saved_provider,
                  t.source_field AS saved_field, t.license_id AS saved_license, t.retrieved_at AS saved_at"""


# Ways to look for a title, from the exact text to a resemblance: (score, lower is better; where to look).
WAYS = {
    "": (
        (
            """CASE WHEN key=:full_title THEN 0 WHEN key=:key THEN 1 WHEN instr(key,:key)=1 THEN 2 ELSE 3 END""",
            "title_index WHERE instr(key,:key)>0",
        ),
        (
            "CASE WHEN key=:sound THEN 4 WHEN instr(key,:sound)=1 THEN 5 ELSE 6 END",
            "sound_index WHERE :sound<>'' AND instr(key,:sound)>0",
        ),
    ),
    "words": (
        (
            "7+length(t.key)",
            "title_index t WHERE NOT EXISTS (SELECT 1 FROM json_each(:words) w WHERE instr(t.key,w.value)=0)",
        ),
    ),
    "similar": (
        (
            "json_extract(near.value,'$[1]')",
            "title_index t JOIN json_each(:similar) near ON t.key=json_extract(near.value,'$[0]')",
        ),
    ),
}


def _hits(mode: str) -> str:
    parts = " UNION ALL ".join(
        f"SELECT entity_id,{score} AS score FROM {where}" for score, where in WAYS[mode]
    )
    return f"SELECT entity_id,min(score) AS score FROM ({parts}) GROUP BY entity_id"


def _similar(db: sqlite3.Connection, key: str) -> list:
    """Typing errors. Only full titles of a similar length, so a short text does not resemble everything."""
    if len(key) < 5:
        return []
    keys = [r[0] for r in db.execute("SELECT DISTINCT key FROM title_index")]
    found = process.extract(key, keys, scorer=fuzz.ratio, score_cutoff=SIMILAR, limit=MAX_SIMILAR)
    return [[text, 100 - score] for text, score, _ in sorted(found, key=lambda m: (-m[1], m[0]))]


def _search(db: sqlite3.Connection, filters: Filters) -> tuple[str, dict]:
    """Choose the way once, for the whole catalogue: a filter without results must not loosen the search."""
    text, args = filters.q, {}
    # A suffix can be part of an actual title. An exact alias still wins even when
    # the source uses a different season number or represents the sequel as a work.
    season = SEASON_TERM.fullmatch(text)
    if season and title_key(season[1]):
        text = season[1]
        args["ordinal"] = int(season[2])
    args |= {
        "key": title_key(text),
        "full_title": title_key(filters.q),
        "qid": text.upper(),
        "sound": sound(text),
    }
    words = sorted({w for w in map(title_key, re.findall(r"\w+", fold(text))) if w})
    args |= {"words": json.dumps(words), "similar": "[]"}
    if db.execute("SELECT 1 FROM entry WHERE source_id=:qid", args).fetchone():
        return "", args
    for mode, parts in WAYS.items():
        if mode == "words" and len(words) < 2:
            continue
        if mode == "similar":
            args["similar"] = json.dumps(_similar(db, args["key"]))
        if any(db.execute(f"SELECT 1 FROM {where} LIMIT 1", args).fetchone() for _, where in parts):
            return mode, args
    return "", args


def _where(
    db: sqlite3.Connection, filters: Filters, library: bool, any_season: bool = False
) -> tuple[str, str, str, dict, str]:
    args = {}
    where = []
    joins = LIST_JOINED if library else JOINED
    rank = mode = ""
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
        if not title_key(filters.q):
            where.append("instr(e.title,:raw)>0")
            args["raw"] = filters.q
        else:
            mode, found = _search(db, filters)
            args |= found
            if any_season:
                args.pop("ordinal", None)
            joins += f" LEFT JOIN ({_hits(mode)}) hits ON hits.entity_id=e.id"
            match = "hits.score IS NOT NULL OR e.source_id=:qid"
            if "ordinal" in args:
                match = f"hits.score=0 OR (({match} OR p.source_id=:qid) AND e.ordinal=:ordinal)"
            if library:
                match += " OR (e.id IS NULL AND instr(title_key(t.title),:full_title)>0)"
            where.append(f"({match})")
            if not filters.sort:
                rank = """CASE WHEN e.source_id=:qid THEN -1 ELSE coalesce(hits.score,99) END,
                          CASE WHEN e.sort_title=:full_title THEN 0 WHEN e.parent IS NULL THEN 1 ELSE 2 END,
                          coalesce(e.ordinal,0),"""
    return joins, " WHERE " + " AND ".join(where) if where else "", rank, args, mode


def browse(db: sqlite3.Connection, filters: Filters, *, library: bool = False) -> Results:
    if library:
        db.create_function("title_key", 1, title_key, deterministic=True)
    joins, where, rank, args, mode = _where(db, filters, library)
    columns = COLUMNS + (LIST_COLUMNS if library else "")
    total = db.execute(f"SELECT count(*) {joins}{where}", args).fetchone()[0]
    missing, exists = None, False
    if not total and "ordinal" in args:
        # Say where the season is, or that it is not identified, and show the series instead of an empty page.
        missing = args["ordinal"]
        everywhere, condition, _, values, _ = _where(db, Filters(q=filters.q), False)
        exists = bool(db.execute(f"SELECT count(*) {everywhere}{condition}", values).fetchone()[0])
        joins, where, rank, args, mode = _where(db, filters, library, any_season=True)
        total = db.execute(f"SELECT count(*) {joins}{where}", args).fetchone()[0]
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = min(filters.page, pages)
    order = {
        "title": "e.sort_title",
        "oldest": "e.premiere IS NULL,e.premiere",
        "recent": "e.premiere DESC",
        "seasons": "children DESC,e.premiere DESC",
        "activity": "t.updated_at DESC",
    }
    if filters.sort:
        ordering = order[filters.sort]
    elif library and not filters.q:
        # What is being watched goes first. Inside each state, the last change.
        ranks = " ".join(f"WHEN '{state}' THEN {n}" for n, state in enumerate(STATES))
        ordering = f"CASE t.state {ranks} END,t.updated_at DESC"
    elif library:
        ordering = order["activity"]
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
    return Results(rows, total, page, pages, mode if total else "", missing if total else None, exists)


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


def resume(db: sqlite3.Connection, limit: int = 3) -> list[sqlite3.Row]:
    """What the viewer was watching, last first. Detached records are only in the list, with their explanation."""
    return db.execute(
        f"SELECT {COLUMNS} {JOINED} WHERE t.state='watching' ORDER BY t.updated_at DESC,e.id LIMIT ?",
        (limit,),
    ).fetchall()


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
      SELECT e.id,e.title,e.title_lang,e.premiere,e.kind,e.ordinal,linked.relation,
             e.japanese,e.genre,e.parent,p.title AS series,p.japanese AS series_japanese,p.genre AS series_genre
      FROM linked JOIN entry e ON e.id=linked.other LEFT JOIN entry p ON p.id=e.parent WHERE e.id<>:eid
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
            """SELECT DISTINCT e.id,e.title,e.title_lang,e.kind,e.ordinal,e.premiere,e.japanese,e.genre,e.parent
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
    # A season also shows what is doubtful in its series, except the totals, which are not its own.
    cautions = db.execute(
        """SELECT DISTINCT reason,level FROM caution WHERE id=:eid OR (id=:family AND level='warning'
           AND reason NOT IN ('episode_count','season_count')) ORDER BY level DESC,reason""",
        {"eid": eid, "family": family},
    ).fetchall()
    twins = db.execute(
        """SELECT DISTINCT e.id,t.source_id,e.title,e.title_lang,e.episodes,e.premiere,e.kind,e.ordinal
           FROM twin t LEFT JOIN entry e ON e.source_id=t.source_id WHERE t.id IN (:eid,:family)
           ORDER BY e.id IS NULL,t.source_id""",
        {"eid": eid, "family": family},
    ).fetchall()
    return {
        "item": item,
        "seasons": seasons,
        "facts": facts,
        "cautions": cautions,
        "twins": twins,
        "related": _related(db, item),
        "franchises": _franchises(db, eid, item["parent"]),
    }
