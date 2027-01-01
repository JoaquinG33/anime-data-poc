"""Closing of the second PoC with only one of the two planned audits.

The owner gave up the second reviewer after the criteria were frozen (docs/poc2/AUDIT_CLOSING.md). ``blind_audit`` and
``review`` stay as they were: this module calls them and never replaces the frozen verdict, which needs two audits.
The resolutions are written by hand in ``private/resolutions.csv``. They are not a human validation.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from pathlib import Path

from ..config import REPO_ROOT
from ..evaluation import wilson
from ..report import read_csv
from . import blind_audit, review

QUESTIONS = ("proposal", "coverage")
FROZEN = REPO_ROOT / "results" / "poc2" / "ai_audit_sha256.txt"
SUPPORTED = {"auditor", "original", "neither", "open"}  # what the evidence supports, row by row
OPEN = "open"


def load(root: Path, who: str, classes: dict[str, str], published: str) -> tuple[list[dict], list[dict], dict]:
    """Original answers, audit and declaration. Same demands as the frozen comparison, for one reviewer."""
    path = root / "private" / "original_answers.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() not in published:
        raise SystemExit("the original answers are not the ones that were frozen")
    rows, declaration = blind_audit.load_answers(root / "returned" / who)
    if faults := blind_audit.invalid(rows, declaration, classes):
        raise SystemExit("the audit is not valid; nothing has been compared:\n" + "\n".join(faults))
    return read_csv(path), rows, declaration


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Agreement beyond chance (Cohen). None when both reviewers always give the same single answer."""
    n = len(pairs)
    first, second = (Counter(p[i] for p in pairs) for i in (0, 1))
    chance = sum(first[k] * second[k] for k in first) / n ** 2
    return round((sum(a == b for a, b in pairs) / n - chance) / (1 - chance), 4) if chance < 1 else None


def agreement_by(original: list[dict], audit: list[dict], groups: dict[str, dict[str, str]]) -> list[dict]:
    """``groups``: name of the split -> tid -> group. Rows without a proposal are left out of that question."""
    first = {r["tid"]: r for r in original}
    out = []
    for split, group_of in groups.items():
        for question in QUESTIONS:
            pairs: dict[str, list[tuple[str, str]]] = {}
            for r in audit:
                if question == "proposal" and first[r["tid"]]["proposal"] == review.NO_PROPOSAL:
                    continue
                pairs.setdefault(group_of[r["tid"]], []).append((first[r["tid"]][question], r[question]))
            for group, got in sorted(pairs.items()):
                same = sum(a == b for a, b in got)
                low, high = wilson(same, len(got))
                out.append({"split": split, "group": group, "question": question, "same": same, "rows": len(got),
                            "value": round(same / len(got), 4), "ci95_low": round(low, 4), "ci95_high": round(high, 4),
                            "kappa": kappa(got)})
    return out


def disagreements(original: list[dict], audit: list[dict]) -> set[str]:
    first = {r["tid"]: r for r in original}
    return {r["tid"] for r in audit if any(r[q] != first[r["tid"]][q] for q in QUESTIONS)}


def check_resolutions(resolutions: list[dict], different: set[str]) -> list[str]:
    """Every disagreement needs exactly one resolution. Other rows only enter as a fault of both reviewers."""
    out, seen = [], Counter(r["tid"] for r in resolutions)
    out += [f"{t}: resolved {n} times" for t, n in seen.items() if n > 1]
    out += [f"{t}: not resolved" for t in sorted(different - set(seen))]
    for r in resolutions:
        if r["supported"] not in SUPPORTED or not r["cause"] or not r["impact"] or not r["reason"]:
            out.append(f"{r['tid']}: incomplete resolution")
        if (r["tid"] not in different) != (r["supported"] == "neither"):
            out.append(f"{r['tid']}: 'neither' is for the faults that both reviewers share, and only for them")
        if (r["supported"] == OPEN) != (review.UNSURE in (r["proposal"], r["coverage"])):
            out.append(f"{r['tid']}: an open row, and only an open row, is unsure")
    return out


def scenarios(original: list[dict], audit: list[dict], resolutions: list[dict]) -> dict[str, list[dict]]:
    """The published labels, the audit, and the resolved labels with the open rows read in three ways."""
    keep = ("tid", "proposal", "coverage", "other_record")
    cut = lambda rows: {r["tid"]: {k: r[k] for k in keep} for r in rows}  # noqa: E731
    first, second = cut(original), cut(audit)
    solved = {r["tid"]: {k: r[k] for k in keep} for r in resolutions}
    still_open = {r["tid"] for r in resolutions if r["supported"] == OPEN}
    out = {"original": first, "auditor": second, "resolved": {**first, **solved}}
    for name, side in (("resolved_open_as_original", first), ("resolved_open_as_auditor", second)):
        out[name] = {**out["resolved"], **{t: side[t] for t in still_open}}
    return {name: list(rows.values()) for name, rows in out.items()}


def seen_from_our_data(rows: list[dict], known: set[str]) -> list[dict]:
    """Same answers, for the measure ``work_known``. A right proposal is a record that we do hold, so the work is known
    even if the reviewer also wrote down a record of Wikidata that is outside the classes we read."""
    out = []
    for r in rows:
        inside = r["other_record"].rsplit("/", 1)[-1].strip() in known
        if r["other_record"] and not inside and r["proposal"] in (review.SAME, review.SPANS, review.WORK_ONLY):
            r = {**r, "other_record": "", "coverage": review.WORK_ONLY if r["coverage"] == review.OWN_RECORD else r["coverage"]}
        out.append(r)
    return out


def hidden_records(rows: list[dict], classes: dict[str, str], known: set[str]) -> dict[str, int]:
    """Seasons that the first rule called missing although the source has a record of them, in our data or outside."""
    out = Counter({"in_our_data": 0, "outside_our_classes": 0})
    for r in rows:
        if classes[r["tid"]] != "A_season" and r["coverage"] == review.OWN_RECORD:
            record = r["other_record"].rsplit("/", 1)[-1].strip()
            out["in_our_data" if not record or record in known else "outside_our_classes"] += 1
    return dict(out)
