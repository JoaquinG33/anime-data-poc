"""Metrics of PoC 2.1. Written and frozen before the rule: docs/poc2_1/PROTOCOL.md.

Two sides that are never mixed: what is true (a record of the season exists in our data, exists only outside it, does not
exist, or nobody can tell) and what the system said (link, absent or doubt). The old metric accepted 'the season is missing'
whenever the work was right; here an existing record that is called absent has its own name and its own limit.

The samples are drawn by answer of the system, some answers much more often than others. A share over the whole
frame is therefore never the share of the sample: every stratum weighs what it weighs in the frame.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from math import sqrt

from ..evaluation import wilson

# Answers of the system.
LINK, SPANS, SEASON_ABSENT, WORK_ABSENT, DOUBT = "link", "spans", "season_absent", "work_absent", "doubt"
ANSWERS = (LINK, SPANS, SEASON_ABSENT, WORK_ABSENT, DOUBT)
ABSENT = (SEASON_ABSENT, WORK_ABSENT)
# What is true of a season.
SAME, COVERS, NONE, UNDECIDABLE = "same", "spans", "none", "?"
# Outcomes. The four that the owner asked to tell apart come first.
TRULY_ABSENT, HIDDEN, WRONG, AMBIGUOUS = "truly_absent", "exists_but_not_identified", "wrong_identification", "ambiguous"
RIGHT, OUTSIDE, UNKNOWN = "right_identification", "exists_only_outside_our_data", "undecidable"


@dataclass(frozen=True, slots=True)
class Case:
    """One audited season of the forward frame."""

    stratum: str
    answer: str
    record: str = ""  # the record that the system linked
    candidates: frozenset[str] = frozenset()  # what a person would see in the review queue
    truth: str = NONE
    true_record: str = ""
    inside: bool = True  # is the true record among those that we read?


def outcome(c: Case) -> str:
    if c.truth == UNDECIDABLE:
        return UNKNOWN
    exists = c.truth in (SAME, COVERS)
    if c.answer in (LINK, SPANS):
        return RIGHT if exists and c.record == c.true_record and (c.answer == LINK) == (c.truth == SAME) else WRONG
    if c.answer == DOUBT:
        return AMBIGUOUS
    if not exists:
        return TRULY_ABSENT
    return HIDDEN if c.inside else OUTSIDE


def doubt_helps(c: Case) -> bool | None:
    """Would the reviewer find the record in the list? None when there is no record in our data to be found."""
    if c.answer != DOUBT or c.truth not in (SAME, COVERS) or not c.inside:
        return None
    return c.true_record in c.candidates


def weighted_share(strata: dict[str, tuple[int, int]], sizes: dict[str, int]) -> tuple[float, float, float]:
    """Share over the frame and its 95 % interval (MOVER: the Wilson limits of the strata, combined in quadrature).

    ``strata``: name -> (good, judged). ``sizes``: name -> size in the frame. An empty stratum that exists in the frame
    is an error of the design and not a zero.
    """
    total = sum(sizes[s] for s in sizes if sizes[s])
    if not total or any(not strata.get(s, (0, 0))[1] for s in sizes if sizes[s]):
        raise ValueError("a stratum of the frame has no judged case")
    share = low = high = 0.0
    for name, size in sizes.items():
        if size:
            good, judged = strata[name]
            w, p, (a, b) = size / total, good / judged, wilson(good, judged)
            share += w * p
            low += (w * (p - a)) ** 2
            high += (w * (b - p)) ** 2
    return share, max(0.0, share - sqrt(low)), min(1.0, share + sqrt(high))


@dataclass(frozen=True, slots=True)
class Gate:
    metric: str
    value: float | None
    low: float | None
    high: float | None
    cases: int
    limit: str
    met: bool | None  # None: it cannot be judged


def _count(cases: Iterable[Case], good: set[str], as_wrong: bool) -> dict[str, tuple[int, int]]:
    """``as_wrong``: undecidable cases count as failures; otherwise as successes. The verdict must hold both ways."""
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for c in cases:
        k = counts[c.stratum]
        k[1] += 1
        k[0] += outcome(c) in good or (outcome(c) == UNKNOWN and not as_wrong)
    return {s: (g, n) for s, (g, n) in counts.items()}


LIMITS = {"M1": (0.98, 0.95), "M1_hard": 4 / 125, "M2": (0.95, 0.90), "M2_known_work": 3 / 70,
          "M3": (0.015, 0.05), "M4": 0.90, "M5_rate": 0.15, "M5_list": 0.95}


def forward_gates(cases: list[Case], frame: dict[str, dict[str, int]], *, as_wrong: bool = True) -> list[Gate]:
    """``frame``: answer group (links, absences, doubts) -> stratum -> number of seasons in the whole frame."""
    out = []
    for name, group, good, hard in (("M1", "links", {RIGHT}, "links_hard"),
                                    ("M2", "absences", {TRULY_ABSENT, OUTSIDE}, "absences_known_work")):
        part = [c for c in cases if c.stratum in frame[group]]
        counts = _count(part, good, as_wrong)
        share, low, high = weighted_share(counts, frame[group])
        least, floor = LIMITS[name]
        out.append(Gate(name, share, low, high, len(part), f">={least} and lower limit >={floor}", share >= least and low >= floor))
        g, n = counts.get(hard, (0, 0))
        key = "M1_hard" if name == "M1" else "M2_known_work"
        lo, hi = wilson(g, n)
        out.append(Gate(key, g / n if n else None, lo, hi, n, f"errors <={LIMITS[key]:.4f}", (n - g) / n <= LIMITS[key] if n else None))
    # A count over the whole frame: it needs no labels and the sample cannot distort it.
    doubts, everything = sum(frame["doubts"].values()), sum(sum(g.values()) for g in frame.values())
    out.append(Gate("M5_rate", doubts / everything, None, None, everything, f"<={LIMITS['M5_rate']}", doubts / everything <= LIMITS["M5_rate"]))
    helps = [h for c in cases if (h := doubt_helps(c)) is not None]
    lo, hi = wilson(sum(helps), len(helps))
    out.append(Gate("M5_list", sum(helps) / len(helps) if helps else None, lo, hi, len(helps), f">={LIMITS['M5_list']}",
                    sum(helps) / len(helps) >= LIMITS["M5_list"] if helps else None))
    return out


# Outcomes of the reverse frame: a season record of Wikidata whose twin exists in Annict.
LINKED, LINKED_ELSEWHERE, FLAGGED, SILENT, NO_TWIN = "linked", "linked_to_another", "flagged", "silent", "no_twin"


def reverse_gates(outcomes: list[str], *, as_wrong: bool = True) -> list[Gate]:
    """``outcomes``: one per audited record. Undecidable ones are silent in the worst reading and linked in the best."""
    known = [(SILENT if as_wrong else LINKED) if o == UNKNOWN else o for o in outcomes if o != NO_TWIN]
    n, k = len(known), Counter(known)
    if not n:
        return [Gate("M3", None, None, None, 0, "", None), Gate("M4", None, None, None, 0, "", None)]
    most, ceiling = LIMITS["M3"]
    lo, hi = wilson(k[SILENT], n)
    a, b = wilson(k[LINKED], n)
    return [Gate("M3", k[SILENT] / n, lo, hi, n, f"<={most} and upper limit <={ceiling}", k[SILENT] / n <= most and hi <= ceiling),
            Gate("M4", k[LINKED] / n, a, b, n, f">={LIMITS['M4']}", k[LINKED] / n >= LIMITS["M4"])]


APPROVED, REJECTED, INCONCLUSIVE = "approved", "not_approved", "inconclusive"


def verdict(worst: list[Gate], best: list[Gate], others: dict[str, bool]) -> str:
    """Every gate, never an average. A verdict that hangs on what nobody could decide is not a verdict."""
    if not all(others.values()) or any(g.met is False for g in best):
        return REJECTED
    if any(g.met is None for g in (*worst, *best)) or any(g.met is False for g in worst):
        return INCONCLUSIVE
    return APPROVED


def naive_share(cases: list[Case], good: set[str]) -> float:
    """What the sample alone would say. Published next to the weighted value so that the difference can be seen."""
    return sum(outcome(c) in good for c in cases) / len(cases)
