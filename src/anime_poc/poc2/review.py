"""Second version of the season review: what the system proposed and what the sources hold are two questions.

The first sheet had one verdict, and its class A mixed "the proposed record is right" with "the reviewer
found another record that is". The first is a success of the system; the second is an error of the system
and a success of the source. Here every row gets both answers, and the time of each task.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Iterable
from statistics import mean, median

from ..evaluation import wilson
from .season_coverage import OWN, SERIES, UNKNOWN

CLASSES = (OWN, SERIES, UNKNOWN)
UNSURE = "?"
# Answer about the proposal of the system.
SAME, SPANS, WORK_ONLY, WRONG, NO_PROPOSAL = "same", "spans", "work", "wrong", "none"
PROPOSAL = {SAME, SPANS, WORK_ONLY, WRONG, NO_PROPOSAL, UNSURE}
# Answer about the sources, whoever found the record.
OWN_RECORD, NOTHING = "own", "none"
COVERAGE = {OWN_RECORD, SPANS, WORK_ONLY, NOTHING, UNSURE}
ANSWERS = ("proposal", "coverage", "other_record", "minutes_proposal", "minutes_search", "notes")


def number(text: str | None) -> float | None:
    text = (text or "").strip().replace(",", ".")
    return float(text) if text else None


def problems(rows: Iterable[dict], classes: dict[str, str]) -> list[str]:
    """What the reviewer has to fix before the sheet can be measured. Empty rows are simply pending."""
    out = []
    for r in rows:
        tid, proposal, coverage = r["tid"], r["proposal"].strip(), r["coverage"].strip()
        if not proposal and not coverage:
            continue
        if tid not in classes:
            out.append(f"{tid}: not in the sample")
            continue
        if proposal not in PROPOSAL or coverage not in COVERAGE:
            out.append(f"{tid}: unknown answer {proposal!r} / {coverage!r}")
        if (classes[tid] == UNKNOWN) != (proposal == NO_PROPOSAL):
            out.append(f"{tid}: 'none' is for the rows without a proposal, and only for them")
        if proposal == SAME and coverage != OWN_RECORD:
            out.append(f"{tid}: a right proposal is an own record: coverage must be 'own'")
        if coverage == OWN_RECORD and proposal != SAME and not r.get("other_record", "").strip():
            out.append(f"{tid}: write in other_record the record that was found")
        for column in ("minutes_proposal", "minutes_search"):
            try:
                if (number(r.get(column)) or 0) < 0:
                    raise ValueError
            except ValueError:
                out.append(f"{tid}: {column} is not a number of minutes")
    return out


def answered(rows: Iterable[dict]) -> list[dict]:
    return [r for r in rows if r["proposal"].strip() and r["coverage"].strip()]


def _bounded(metric: str, right: int, wrong: int, unsure: int) -> dict:
    """Unsure rows never vanish: the last two columns count all of them as errors, then as successes."""
    judged, total = right + wrong, right + wrong + unsure
    low, high = wilson(right, judged)
    return {"metric": metric, "ok": right, "judged": judged, "unsure": unsure,
            "value": round(right / judged, 4) if judged else None, "ci95_low": round(low, 4), "ci95_high": round(high, 4),
            "if_unsure_wrong": round(right / total, 4) if total else None,
            "if_unsure_right": round((right + unsure) / total, 4) if total else None}


def identification(rows: list[dict], classes: dict[str, str]) -> list[dict]:
    """Only what the system asserts. A row without a proposal asserts nothing and has no precision."""
    def judge(kind: str, good: set[str]) -> tuple[int, int, int]:
        got = [r["proposal"] for r in rows if classes[r["tid"]] == kind]
        right, unsure = sum(p in good for p in got), sum(p == UNSURE for p in got)
        return right, len(got) - right - unsure, unsure

    return [_bounded("season_claims_correct", *judge(OWN, {SAME})),
            _bounded("work_claims_correct", *judge(SERIES, {SAME, SPANS, WORK_ONLY}))]


def errors(rows: list[dict], classes: dict[str, str]) -> list[dict]:
    """Every failure of the system under one name. ``ambiguous`` is not an error: nobody could decide."""
    def name(r: dict) -> str:
        kind, proposal, coverage = classes[r["tid"]], r["proposal"], r["coverage"]
        if UNSURE in (proposal, coverage):
            return "ambiguous"
        if kind == OWN:
            return "correct" if proposal == SAME else "false_season"
        if proposal == WRONG:
            return "wrong_work"
        if coverage == OWN_RECORD:
            return "season_record_not_found"
        if kind == UNKNOWN and coverage in (SPANS, WORK_ONLY):
            return "work_not_found"
        return "correct"

    counts = Counter((classes[r["tid"]], name(r)) for r in rows)
    return [{"class": k, "result": what, "rows": n} for (k, what), n in sorted(counts.items())]


def effective_coverage(rows: list[dict], classes: dict[str, str], population: Counter,
                       inside: Callable[[dict], bool] = lambda r: True) -> list[dict]:
    """Share of the recent seasons that the sources hold, weighting each class by its size.

    ``inside``: is the record that the reviewer found among those we ingest? A record outside our
    classes exists in the source, but the catalogue does not have it.
    """
    total = sum(population.values())
    levels = (("own_record", {OWN_RECORD}, True), ("own_record_or_spanning_record", {OWN_RECORD, SPANS}, True),
              ("work_known", {OWN_RECORD, SPANS, WORK_ONLY}, True),
              ("own_record_anywhere_in_source", {OWN_RECORD}, False))
    out = []
    for name, good, only_inside in levels:
        share = low = high = pessimist = optimist = 0.0
        for kind in CLASSES:
            sample = [r for r in rows if classes[r["tid"]] == kind]
            if not sample:
                return []
            yes = sum(r["coverage"] in good and (not only_inside or inside(r)) for r in sample)
            unsure = sum(r["coverage"] == UNSURE for r in sample)
            judged, weight = len(sample) - unsure, population[kind] / total
            a, b = wilson(yes, judged)
            share += weight * (yes / judged if judged else 0)
            low, high = low + weight * a, high + weight * b
            pessimist, optimist = pessimist + weight * yes / len(sample), optimist + weight * (yes + unsure) / len(sample)
        out.append({"metric": name, "value": round(share, 4), "ci95_low": round(low, 4), "ci95_high": round(high, 4),
                    "if_unsure_missing": round(pessimist, 4), "if_unsure_present": round(optimist, 4)})
    return out


def times(rows: list[dict], classes: dict[str, str]) -> list[dict]:
    """Minutes really spent. Rows without a time are counted apart, never taken as zero."""
    out = []
    for task in ("minutes_proposal", "minutes_search"):
        for kind in (*CLASSES, "all"):
            chosen = [r for r in rows if kind in ("all", classes[r["tid"]])]
            spent = sorted(m for r in chosen if (m := number(r.get(task))) is not None)
            if spent:
                out.append({"task": task, "class": kind, "rows": len(spent), "rows_without_time": len(chosen) - len(spent),
                            "median": median(spent), "mean": round(mean(spent), 2),
                            "p90": spent[min(len(spent) - 1, int(0.9 * len(spent)))], "total": round(sum(spent), 1)})
    return out


def agreement(first: list[dict], second: list[dict]) -> list[dict]:
    """Two reviewers on the same rows, one question at a time."""
    other = {r["tid"]: r for r in second}
    out = []
    for question in ("proposal", "coverage"):
        both = [(r[question], other[r["tid"]][question]) for r in first if r["tid"] in other]
        same = sum(a == b for a, b in both)
        low, high = wilson(same, len(both))
        out.append({"question": question, "same": same, "rows": len(both),
                    "value": round(same / len(both), 4) if both else None,
                    "ci95_low": round(low, 4), "ci95_high": round(high, 4),
                    "differences": "|".join(f"{a}>{b}:{n}" for (a, b), n in sorted(Counter(both).items()) if a != b)})
    return out
