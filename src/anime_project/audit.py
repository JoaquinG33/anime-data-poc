"""Internal catalogue checks. These counts do not measure coverage or matching accuracy."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from anime_poc.guard import MAX_LOSS, UnsafeUpdate
from anime_poc.normalize import title_key

from .projection import SCHEMA_VERSION
from .source import PROVIDER

MINIMUMS = {"tv_2020_2026": 1000, "seasons": 1000, "seasons_2020_2026": 250}

# Every denormalized value still has an underlying claim in the same release.
MISSING_CLAIM = """SELECT count(*) FROM entry e WHERE e.{column} IS NOT NULL AND NOT EXISTS (
 SELECT 1 FROM fact f WHERE f.entity_id=e.id AND {condition} AND f.value=CAST(e.{column} AS TEXT))"""


def read_only(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def edition_info(db: sqlite3.Connection) -> sqlite3.Row:
    """Validate the single edition record before serving a form or trusting its token."""
    entries = db.execute("SELECT * FROM edition LIMIT 2").fetchall()
    try:
        (entry,) = entries
        if len(entry["fingerprint"]) != 64:
            raise ValueError
        int(entry["fingerprint"], 16)
        datetime.fromisoformat(entry["built_at"])
        datetime.fromisoformat(entry["retrieved_at"])
    except (ValueError, TypeError, IndexError) as exc:
        raise UnsafeUpdate("El catálogo tiene metadatos dañados. Comprueba la copia anterior.") from exc
    if entry["version"] != SCHEMA_VERSION:
        raise UnsafeUpdate("Esta copia es de otra versión del programa. Ejecuta prepare --offline.")
    return entry


def _count(db: sqlite3.Connection, sql: str, args: tuple = ()) -> int:
    return db.execute(sql, args).fetchone()[0]


def violations(db: sqlite3.Connection) -> dict[str, int]:
    db.create_function("title_key", 1, title_key, deterministic=True)
    problems = {
        "integrity": int(db.execute("PRAGMA quick_check").fetchone()[0] != "ok"),
        "foreign_keys": len(db.execute("PRAGMA foreign_key_check").fetchall()),
        "membership": _count(
            db,
            """SELECT count(*) FROM entry e LEFT JOIN member m
          ON m.entity_id=e.id AND m.source_id=e.source_id WHERE m.source_id IS NULL OR m.provider<>?""",
            (PROVIDER.name,),
        ),
        "without_license": _count(
            db,
            """SELECT count(*) FROM fact f LEFT JOIN license l USING(license_id)
            WHERE l.license_id IS NULL OR coalesce(l.url,'')=''""",
        ),
        "overlap": _count(db, "SELECT count(*) FROM entry JOIN review USING(source_id)"),
        "unaccounted": abs(
            _count(
                db,
                """SELECT source_count - (SELECT count(*) FROM entry)
                                          - (SELECT count(*) FROM review) FROM edition""",
            )
        ),
        "untraceable": _count(
            db,
            """SELECT count(*) FROM fact f
          LEFT JOIN origin o ON o.source_id=f.source_id AND o.provider=f.provider
          LEFT JOIN member m ON m.entity_id=f.entity_id AND m.source_id=f.source_id AND m.provider=f.provider
          WHERE o.source_id IS NULL OR m.entity_id IS NULL OR trim(o.retrieved_at)=''
          OR f.provider<>? OR f.license_id<>? OR trim(f.source_field)='' OR trim(f.value)=''
          OR instr(f.value, '�')>0 OR f.derived NOT IN (0,1)""",
            (PROVIDER.name, PROVIDER.license_id),
        ),
        "missing_format": _count(
            db,
            """SELECT count(*) FROM entry e WHERE NOT EXISTS
          (SELECT 1 FROM fact WHERE entity_id=e.id AND name='format'
           AND value=CASE WHEN e.kind='season' THEN 'tv' ELSE e.kind END)""",
        ),
        "invalid_positions": _count(
            db,
            """SELECT count(*) FROM entry e JOIN entry p ON p.id=e.parent
          WHERE p.kind NOT IN ('tv','ona','ova') OR NOT EXISTS (SELECT 1 FROM fact WHERE entity_id=e.id AND name='relation'
          AND qualifier='part_of_series' AND value=p.source_id) OR NOT EXISTS (
          SELECT 1 FROM fact WHERE entity_id=e.id AND name='season_number' AND qualifier=p.source_id
          AND value=CAST(e.ordinal AS TEXT))""",
        ),
        "bad_precision": _count(
            db,
            """SELECT count(*) FROM fact WHERE name IN ('start_date','end_date')
          AND coalesce(qualifier,'')<>CASE length(value) WHEN 4 THEN 'year' WHEN 7 THEN 'month'
          WHEN 10 THEN 'day' ELSE 'invalid' END""",
        ),
        "disputed_limit": _count(
            db,
            """SELECT count(*) FROM entry e JOIN caution c USING(id)
          WHERE (reason='episode_count' AND e.episodes IS NOT NULL)
          OR (reason='season_count' AND e.declared_seasons IS NOT NULL)""",
        ),
        # A number or a series that the source does not state must say so on the entry.
        "silent_inference": _count(
            db,
            """SELECT count(*) FROM entry e JOIN entry p ON p.id=e.parent WHERE
          (NOT EXISTS (SELECT 1 FROM fact WHERE entity_id=e.id AND name='season_number' AND qualifier=p.source_id
            AND value=CAST(e.ordinal AS TEXT) AND derived=0)
           AND NOT EXISTS (SELECT 1 FROM caution WHERE id=e.id AND reason='ordinal_from_title'))
          OR (NOT EXISTS (SELECT 1 FROM fact WHERE entity_id=e.id AND name='relation'
            AND qualifier='part_of_series' AND value=p.source_id AND derived=0)
           AND NOT EXISTS (SELECT 1 FROM caution WHERE id=e.id AND reason='series_from_title'))""",
        ),
        "merged": _count(db, "SELECT count(*) FROM link"),
        "missing_alias": _count(
            db,
            """SELECT count(*) FROM fact f
          WHERE f.name LIKE 'title_%' AND title_key(f.value)<>'' AND NOT EXISTS (
          SELECT 1 FROM title_index t WHERE t.entity_id=f.entity_id AND t.key=title_key(f.value))""",
        ),
        "missing_parent_alias": _count(
            db,
            """SELECT count(*) FROM entry e
          JOIN title_index t ON t.entity_id=e.parent WHERE NOT EXISTS (
          SELECT 1 FROM title_index a WHERE a.entity_id=e.id AND a.key=t.key)""",
        ),
    }
    for col, condition in {
        "title": "f.name LIKE 'title_%'",
        "japanese": "f.name='title_ja'",
        "premiere": "f.name='start_date'",
        "ending": "f.name='end_date'",
        "episodes": "f.name='episode_count'",
        "declared_seasons": "f.name='season_count'",
        "studio": "f.name='studio'",
        "genre": "f.name='genre'",
    }.items():
        problems["missing_" + col] = _count(db, MISSING_CLAIM.format(column=col, condition=condition))
    return {k: v for k, v in problems.items() if v}


def inspect(path: Path) -> dict:
    with closing(read_only(path)) as db:
        edition = dict(edition_info(db))
        counts = dict(
            db.execute("""SELECT count(*) AS visible,
          (SELECT count(*) FROM fact WHERE name LIKE 'title_%') AS title_claims,
          (SELECT count(*) FROM fact) AS claims,
          count(*) FILTER (WHERE kind='tv') AS tv,
          count(*) FILTER (WHERE kind='tv' AND substr(premiere,1,4) BETWEEN '2020' AND '2026') AS tv_2020_2026,
          count(*) FILTER (WHERE kind='season') AS seasons,
          count(*) FILTER (WHERE kind='season' AND substr(premiere,1,4) BETWEEN '2020' AND '2026')
            AS seasons_2020_2026,
          count(DISTINCT parent) AS series_with_seasons,
          count(*) FILTER (WHERE length(premiere)=10) AS exact_premieres,
          count(premiere) AS dated, count(episodes) AS with_episode_count
          FROM entry""").fetchone()
        )
        completeness = [
            dict(row)
            for row in db.execute("""
          WITH fields AS (SELECT entity_id, max(name='title_ja') AS japanese,
          max(source_field='label@es') AS spanish, max(name='start_date' AND qualifier='day') AS exact_day
          FROM fact GROUP BY entity_id)
          SELECT kind, count(*) AS total, sum(fields.japanese) AS japanese, sum(spanish) AS spanish,
                 sum(exact_day) AS exact_day, sum(fields.japanese AND exact_day) AS japanese_and_day,
                 count(episodes) AS with_episodes FROM entry JOIN fields ON entity_id=id
                 GROUP BY kind ORDER BY kind""")
        ]
        # Pairs that share any title, the format and the exact date: a review signal, never permission to merge.
        duplicates = _count(
            db,
            """SELECT count(*) FROM twin t JOIN entry other ON other.source_id=t.source_id
          JOIN entry e ON e.id=t.id WHERE e.id<other.id""",
        )
        hidden = dict(db.execute("SELECT reason,count(*) FROM review GROUP BY reason ORDER BY reason"))
        cautions = dict(db.execute("SELECT reason,count(*) FROM caution GROUP BY reason ORDER BY reason"))
        errors = violations(db)
        below = {name: target for name, target in MINIMUMS.items() if counts[name] < target}
        return {
            **edition,
            **counts,
            "completeness": completeness,
            "excluded": hidden,
            "duplicate_candidates": duplicates,
            "cautions": cautions,
            "violations": errors,
            "below_minimum": below,
            "passes_local_checks": not errors and not below,
        }


def guard_loss(previous: Path, current: Path) -> None:
    """Check identity loss and detect incomplete batches even if the item ids survive."""
    with closing(read_only(previous)) as before, closing(read_only(current)) as after:
        for label, sql, field in (
            ("fuente", "SELECT source_id FROM entry UNION SELECT source_id FROM review", False),
            ("fichas", "SELECT id FROM entry", False),
            ("temporadas", "SELECT id FROM entry WHERE kind='season'", False),
            # The viewer's progress belongs to a place, not only to an id.
            (
                "lugares de temporada",
                "SELECT id||' '||parent||' '||ordinal FROM entry WHERE kind='season'",
                True,
            ),
            ("estrenos", "SELECT id FROM entry WHERE premiere IS NOT NULL", True),
            ("recuentos de episodios", "SELECT id FROM entry WHERE episodes IS NOT NULL", True),
            ("títulos japoneses", "SELECT entity_id FROM fact WHERE name='title_ja'", True),
            ("títulos en español", "SELECT entity_id FROM fact WHERE source_field='label@es'", True),
        ):
            old = {r[0] for r in before.execute(sql)}
            # For optional fields a single correction in a tiny group is not a mass loss.
            if field and len(old) * MAX_LOSS < 1:
                continue
            missing = old.difference(r[0] for r in after.execute(sql))
            if len(missing) > MAX_LOSS * len(old):
                raise UnsafeUpdate(
                    f"{label}: desaparecerían {len(missing)} de {len(old)}. "
                    "Se conserva la copia activa. Revisa el origen antes de volver a intentar."
                )
