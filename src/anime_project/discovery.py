"""Ways into the catalogue that do not start with a title. Only facts: no popularity, no trends, no recommendations.

Read-only and separate from the search, whose rules do not change.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import cached_property

from .queries import COLUMNS, JOINED

FIRST_YEAR = 1963  # the first one with regular television series
PAGE_SIZE = 24
ADULT = "Q172067"  # only kept away from what the page shows without being asked. Search and filters find it.

# Name, motif of its cards and the classes of the source that it gathers.
GENRES = {
    "aventura": ("Aventura", "peaks", ("Q15712918", "Q319221")),
    "ciencia-ficcion": ("Ciencia ficción", "orbit", ("Q5366020", "Q471839")),
    "comedia": ("Comedia", "dots", ("Q15286013", "Q157443", "Q9335576")),
    "accion": ("Acción", "rush", ("Q15637293", "Q188473")),
    "mecha": ("Mecha", "cockpit", ("Q4292083",)),
    "romance": ("Romance", "petals", ("Q15637310", "Q15712145", "Q1054574")),
    "vida-cotidiana": ("Vida cotidiana", "wires", ("Q15428604", "Q97358333", "Q5366097")),
    "misterio-y-terror": ("Misterio y terror", "moon",
                          ("Q15637305", "Q1200678", "Q12767035", "Q61942616", "Q101240755", "Q794912")),
}  # fmt: skip
LENGTHS = {
    "una-tarde": ("Para una tarde", "De 2 a 6 episodios", "e.episodes BETWEEN 2 AND 6"),
    "un-trimestre": ("Un trimestre", "De 10 a 13 episodios", "e.episodes BETWEEN 10 AND 13"),
    "medio-ano": ("Medio año", "De 22 a 26 episodios", "e.episodes BETWEEN 22 AND 26"),
    "maraton": ("Maratón", "100 episodios o más", "e.episodes>=100"),
}
NOT_ADULT = (
    f"NOT EXISTS (SELECT 1 FROM fact x WHERE x.entity_id=e.id AND x.name='genre' AND x.qualifier='{ADULT}')"
)
VIA = re.compile(r"(genre|length)/[a-z-]{1,30}|studio/Q[1-9][0-9]{0,11}|today")


@dataclass(frozen=True, slots=True)
class Season:
    """A quarter of the broadcasting calendar."""

    year: int
    quarter: int

    @classmethod
    def of(cls, day: date) -> Season:
        return cls(day.year, (day.month + 2) // 3)

    def move(self, steps: int) -> Season:
        index = self.year * 4 + self.quarter - 1 + steps
        return Season(index // 4, index % 4 + 1)

    @property
    def params(self) -> dict:
        return {"year": str(self.year), "quarter": str(self.quarter)}


@dataclass
class Skyline:
    """Premieres of each year and quarter: the relief of the landscape."""

    counts: dict[tuple[int, int], int]
    last: int
    totals: dict[int, int] = field(default_factory=dict)

    @cached_property
    def years(self) -> list[int]:
        return list(range(FIRST_YEAR, self.last + 1))

    @cached_property
    def decades(self) -> list[int]:
        return sorted({y // 10 * 10 for y in self.years})

    def season(self, season: Season) -> int:
        return self.counts.get((season.year, season.quarter), 0)


def skyline(db: sqlite3.Connection, today: date) -> Skyline:
    counts = {
        (int(year), quarter): n
        for year, quarter, n in db.execute(
            """SELECT substr(premiere,1,4),(CAST(substr(premiere,6,2) AS INTEGER)+2)/3,count(*) FROM entry
               WHERE premiere IS NOT NULL GROUP BY 1,2"""
        )
    }
    totals: dict[int, int] = {}
    for (year, _), n in counts.items():
        totals[year] = totals.get(year, 0) + n
    return Skyline(counts, today.year, totals)


def _entries(db: sqlite3.Connection, where: str, args: dict, order: str, limit: int, offset: int = 0) -> list:
    return db.execute(
        f"SELECT {COLUMNS} {JOINED} WHERE {where} ORDER BY {order},e.sort_title,e.id LIMIT :limit OFFSET :offset",
        {**args, "limit": limit, "offset": offset},
    ).fetchall()


def upcoming(db: sqlite3.Connection, today: date, limit: int = 7) -> list[sqlite3.Row]:
    """The next premieres with a known day. None if the copy is too old to know any."""
    return _entries(
        db,
        f"length(e.premiere)=10 AND e.premiere BETWEEN :today AND :end AND {NOT_ADULT}",
        {"today": today.isoformat(), "end": (today + timedelta(days=92)).isoformat()},
        "e.premiere",
        limit,
    )


SAME_DAY = (
    f"length(e.premiere)=10 AND substr(e.premiere,6)=:day AND substr(e.premiere,1,4)<:year AND {NOT_ADULT}"
)


def _same_day(today: date) -> dict:
    return {"day": f"{today:%m-%d}", "year": str(today.year)}


def anniversaries(db: sqlite3.Connection, today: date, limit: int = 6) -> list[sqlite3.Row]:
    """Works that started on a day like today. Round years first, because those are celebrated."""
    order = """(:year-CAST(substr(e.premiere,1,4) AS INTEGER))%10<>0,
               (:year-CAST(substr(e.premiere,1,4) AS INTEGER))%5<>0,e.premiere DESC"""
    found = _entries(db, SAME_DAY, _same_day(today), order, limit)
    return sorted(found, key=lambda r: r["premiere"], reverse=True)


def genres(db: sqlite3.Connection) -> list[dict]:
    found = []
    for key, (name, motif, classes) in GENRES.items():
        marks = ",".join("?" for _ in classes)
        n = db.execute(
            f"SELECT count(DISTINCT entity_id) FROM fact WHERE name='genre' AND qualifier IN ({marks})",
            classes,
        ).fetchone()[0]
        if n:
            found.append({"key": key, "name": name, "motif": motif, "count": n})
    return found


def studios(db: sqlite3.Connection, limit: int = 24) -> list[sqlite3.Row]:
    """Those with more works in this copy, in alphabetical order."""
    rows = db.execute(
        """SELECT f.qualifier AS qid,min(e.studio) AS name,count(DISTINCT e.id) AS count
           FROM fact f JOIN entry e ON e.id=f.entity_id AND e.studio=f.value
           WHERE f.name='studio' AND f.qualifier GLOB 'Q[1-9]*'
           GROUP BY f.qualifier ORDER BY count DESC,name LIMIT ?""",
        (limit,),
    ).fetchall()
    return sorted(rows, key=lambda r: r["name"].casefold())


def lengths(db: sqlite3.Connection) -> list[dict]:
    found = []
    for key, (name, text, condition) in LENGTHS.items():
        n = db.execute(f"SELECT count(*) FROM entry e WHERE {condition}").fetchone()[0]
        if n:
            found.append({"key": key, "name": name, "text": text, "count": n})
    return found


@dataclass(slots=True)
class Collection:
    title: str
    text: str
    motif: str
    rows: list[sqlite3.Row]
    total: int
    page: int
    pages: int


def collection(db: sqlite3.Connection, via: str, page: int, today: date) -> Collection | None:
    """A whole collection, last premiere first. ``None`` if it does not exist."""
    group, _, key = via.partition("/")
    of_fact = "EXISTS (SELECT 1 FROM fact f WHERE f.entity_id=e.id AND f.name='{}' AND f.qualifier IN ({}))"
    order, motif, text, args = "e.premiere IS NULL,e.premiere DESC", "waves", "", {}
    if group == "genre" and key in GENRES:
        title, motif, classes = GENRES[key]
        marks = ",".join(f":q{i}" for i in range(len(classes)))
        where, args = of_fact.format("genre", marks), {f"q{i}": q for i, q in enumerate(classes)}
        text = "Según el género que declara la fuente."
    elif group == "length" and key in LENGTHS:
        title, text, where = LENGTHS[key]
        text, motif = f"{text}, según el total que declara la fuente.", "cuts"
    elif group == "studio":
        name = db.execute(
            """SELECT value FROM fact WHERE name='studio' AND qualifier=?
               ORDER BY CASE lang WHEN 'es' THEN 1 WHEN 'en' THEN 2 WHEN 'mul' THEN 3 ELSE 4 END,value LIMIT 1""",
            (key,),
        ).fetchone()
        if name is None:
            return None
        title, motif = name[0], "blocks"
        where, args = of_fact.format("studio", ":studio"), {"studio": key}
        text = "Obras en las que consta este estudio."
    elif via == "today":
        title, motif = "Un día como hoy", "cumulus"
        where, args = SAME_DAY, _same_day(today)
        text = "Estrenos de este mismo día en otros años."
    else:
        return None
    total = db.execute(f"SELECT count(*) FROM entry e WHERE {where}", args).fetchone()[0]
    pages = max(1, -(-total // PAGE_SIZE))
    page = min(page, pages)
    rows = _entries(db, where, args, order, PAGE_SIZE, (page - 1) * PAGE_SIZE)
    return Collection(title, text, motif, rows, total, page, pages)
