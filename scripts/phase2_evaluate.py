"""Repeat the measurements of phase 2 over the local copy: python scripts/phase2_evaluate.py > results/phase2/evaluation.json

Season placement: hide one stated number (or the number and the series) and ask the rule for it. The stated value is the truth.
Search: seeded typing errors over visible titles. Only counts are printed for the reserve half: nobody should read its cases.
"""

from __future__ import annotations

import json
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from dataclasses import replace
from functools import cache

from anime_poc.evaluation import wilson
from anime_poc.normalize import title_key
from anime_poc.poc21 import split
from anime_poc.store import SourceStore
from anime_project import library, placement, projection, queries, release

SEED = 20270102
LETTERS = "abcdefghijklmnopqrstuvwxyz"


@cache
def load():
    slot = release.active(release.home())
    if slot is None:
        sys.exit("Falta el catálogo. Ejecuta python -m anime_project prepare.")
    records = SourceStore(slot / "sources", "wikidata").load()
    dev = {s for s, r in records.items() if split.side(split.family_key(r, records)) == split.DEVELOPMENT}
    return slot, records, dev


def place_case(half: str, hide: str) -> dict:
    _, records, dev = load()
    excluded = {s: why for s, r in records.items() if (why := projection._exclude(r))}
    placed, _ = placement.place(records, excluded)
    truth = {
        s: x
        for s, x in placed.items()
        if not x.order_field and not x.series_field and (s in dev) == (half == "dev")
    }
    works = placement._Places(records, excluded)._works()
    family = defaultdict(set)
    for s, r in records.items():
        for parent in placement.related(r, "part_of_series"):
            family[parent].add(s)

    class Local(
        placement._Places
    ):  # the whole index of works, so that the title lookup is as hard as the real one
        def _works(self):
            return works

    def keeps(a) -> bool:
        series = a.name == "relation" and a.qualifier == "part_of_series"
        return a.name != "season_number" and not (hide == "both" and series)

    result = Counter()
    for s, slot in sorted(truth.items()):
        reading = placement.read_titles(records[s])
        near = family[slot.parent] | {slot.parent, s} | {w for b in reading.bases for w in works.get(b, ())}
        rows = {x: records[x] for x in near}
        rows[s] = replace(records[s], attributes=[a for a in records[s].attributes if keeps(a)])
        found = Local(rows, {x: why for x, why in excluded.items() if x in rows}).run()[0].get(s)
        same = found and (found.parent, found.ordinal) == (slot.parent, slot.ordinal)
        result["silent" if found is None else "right" if same else "wrong"] += 1
    answered = result["right"] + result["wrong"]
    low, high = wilson(result["right"], answered)
    return {
        "measure": "placement", "half": half, "hidden": hide, "cases": len(truth), **{k: result[k] for k in ("right", "wrong", "silent")},
        "precision": round(result["right"] / answered, 4), "low": round(low, 4), "high": round(high, 4),
        "answered": round(answered / len(truth), 4),
    }  # fmt: skip


def misspell(rng: random.Random, text: str) -> str:
    i, kind = rng.randrange(1, len(text) - 1), rng.randrange(4)
    if kind == 0:
        return text[:i] + text[i + 1] + text[i] + text[i + 2 :]
    return text[:i] + ("" if kind == 1 else rng.choice(LETTERS)) + text[i + (kind != 2) :]


def search_case(half: str, errors: int) -> dict:
    slot, records, dev = load()
    rng = random.Random(SEED + errors)
    with closing(sqlite3.connect(":memory:", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(library.SCHEMA)
        db.execute(
            "ATTACH DATABASE ? AS catalogue", ((slot / "catalog.sqlite").resolve().as_uri() + "?mode=ro",)
        )
        rows = db.execute(
            """SELECT e.id,e.source_id,f.value FROM entry e JOIN fact f ON f.entity_id=e.id WHERE e.kind<>'season'
               AND f.source_field IN ('label@es','label@en','label@mul') ORDER BY e.id,f.value,f.source_field"""
        ).fetchall()
        pool = [
            r for r in rows if (r["source_id"] in dev) == (half == "dev") and len(title_key(r["value"])) >= 5
        ]
        first = empty = 0
        sample = rng.sample(pool, 150)
        for r in sample:
            text = r["value"]
            for _ in range(errors):
                text = misspell(rng, text)
            hits = queries.browse(db, queries.Filters(q=text))
            first += any(h["id"] == r["id"] for h in hits.rows)
            empty += not hits.total
    return {"measure": "misspelled_search", "half": half, "errors": errors, "cases": len(sample), "first_page": first,
            "without_results": empty}  # fmt: skip


def main() -> None:
    jobs = [(place_case, h, x) for h in ("dev", "reserve") for x in ("number", "both")]
    jobs += [(search_case, h, n) for h in ("dev", "reserve") for n in (1, 2)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = [f.result() for f in [pool.submit(*job) for job in jobs]]
    print(json.dumps({"seed": SEED, "results": results}, indent=1))


if __name__ == "__main__":
    main()
