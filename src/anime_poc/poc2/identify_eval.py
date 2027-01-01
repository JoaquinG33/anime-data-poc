"""X4: blind validation sheet and score of the two identification rules on the same rows."""

from __future__ import annotations

import random
from collections import Counter

from ..evaluation import ratio_row
from . import identify as idf
from . import season_coverage as sc
from .references import Listing

SEED, FROM_SERIES, FROM_UNKNOWN = 20270104, 120, 30
RELATIONS = {"same", "spans", "work", "wrong", "?"}  # as in REVIEW_GUIDE.md
RIGHT = {idf.OWN: {"same"}, idf.SPANS: {"spans"}, idf.SERIES: {"same", "spans", "work"}}


def draw(table: list[dict], used: set[str]) -> list[dict]:
    """Seasons since 2020 that nobody has labelled, taken at random from the two weak classes of the first rule."""
    out = []
    for kind, size in ((sc.SERIES, FROM_SERIES), (sc.UNKNOWN, FROM_UNKNOWN)):
        pool = sorted((r for r in table if r["class"] == kind and int(r["year"]) >= 2020 and r["tid"] not in used),
                      key=lambda r: int(r["tid"]))
        out += random.Random(SEED).sample(pool, min(size, len(pool)))
    return out


def draw_rest(table: list[dict], used: set[str]) -> list[dict]:
    """Second round: every season of the weak class that neither the first labels nor the first round have used."""
    used = used | {r["tid"] for r in draw(table, used)}
    return sorted((r for r in table if r["class"] == sc.SERIES and int(r["year"]) >= 2020 and r["tid"] not in used),
                  key=lambda r: int(r["tid"]))


def sheet(rows: list[dict], answers: dict[str, idf.Answer]) -> list[tuple[str, str]]:
    """(listing, candidate) pairs in random order: nothing tells which rule proposed each one."""
    pairs = set()
    for r in rows:
        pairs |= {(r["tid"], r["source_id"])} if r["source_id"] else set()
        if known := answers[r["tid"]].known:
            pairs.add((r["tid"], known.id))
    out = sorted(pairs)
    random.Random(SEED).shuffle(out)
    return out


def score(rows: list[dict], answers: dict[str, idf.Answer], labels: dict[tuple[str, str], str]) -> list[dict]:
    """Precision of what each rule asserts, and how much it leaves without asserting."""
    out = []
    series = [r for r in rows if r["class"] == sc.SERIES]
    first = [("work", labels[r["tid"], r["source_id"]]) for r in series]
    second = [(answers[r["tid"]].kind, labels.get((r["tid"], k.id), "") if (k := answers[r["tid"]].known) else "")
              for r in series]
    for rule, given in (("first", first), ("second", second)):
        said = [(kind, truth) for kind, truth in given if kind in idf.ASSERTED]
        judged = [(kind, truth) for kind, truth in said if truth != "?"]
        right_work = sum(truth != "wrong" for _, truth in judged)
        exact = sum(truth in RIGHT[kind] for kind, truth in judged)
        out += [{"rule": rule, **ratio_row("asserted", len(said), len(given))},
                {"rule": rule, **ratio_row("asserted_work_is_right", right_work, len(judged))},
                {"rule": rule, **ratio_row("asserted_answer_is_right", exact, len(judged))},
                {"rule": rule, **ratio_row("asserted_but_undecidable", len(said) - len(judged), len(said))}]
    held = Counter(truth for kind, truth in second if kind not in idf.ASSERTED)
    out.append({"rule": "second", **ratio_row("right_among_not_asserted", held["work"] + held["same"] + held["spans"],
                                              sum(held.values()))})
    return out


