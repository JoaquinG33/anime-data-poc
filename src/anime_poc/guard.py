"""Is a new copy of a source safe to store? Shared by the first load and by every update.

A source can be wrong for a day. Losing records is the visible failure; the quiet ones keep the number of records and
spoil the content: a renamed field, damaged text, ids given to other works, everything twice. Those are found by
comparing with what is already stored. A few bad records are kept apart and the rest goes on; many bad records
stop the update, because then the fault is probably in the source or in the adapter.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from .models import TITLE_ATTRIBUTES, SourceRecord
from .normalize import title_key

MAX_LOSS = 0.02  # share of the stored records that may disappear
MAX_GROWTH = 0.10  # share of new records in one update
MAX_FIELD_LOSS = 0.05  # share of the records holding an attribute that may lose it at once
MAX_SUSPECT = 0.01  # share of damaged or replaced records
MAX_RETITLED = 0.05  # share of records without any title in common with the stored version
FEW = 5  # small stores: fewer cases than this never stop an update
_BYTE = "[\x80-\xbf\u20ac\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u017d\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u017e\u0178]"
# Lost characters, control characters, or Japanese in UTF-8 read as Latin: each letter becomes three signs.
_DAMAGED = re.compile(f"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f]|(?:[\xe3-\xe9]{_BYTE}{{2}}){{2}}")

Items = dict[str, SourceRecord]


class UnsafeUpdate(RuntimeError):
    """The new data differ too much to be applied without a person looking at them."""


@dataclass(slots=True)
class Report:
    refused: list[str] = field(default_factory=list)  # reasons to stop everything
    quarantine: dict[str, str] = field(default_factory=dict)  # record -> reason; its stored version stays


def damaged(r: SourceRecord) -> bool:
    return any(_DAMAGED.search(a.value) for a in r.attributes)


def retitled(old: SourceRecord, new: SourceRecord) -> bool:
    def titles(r: SourceRecord) -> set[str]:
        return {title_key(v) for n in TITLE_ATTRIBUTES for v in r.values(n)} - {""}

    before, after = titles(old), titles(new)
    return bool(before and after) and not before & after


def became_another_work(old: SourceRecord, new: SourceRecord) -> bool:
    """No title in common and another year: the id now names something else."""
    def year(r: SourceRecord) -> str:
        return start.value[:4] if (start := r.first("start_date")) else ""

    return retitled(old, new) and year(old) != year(new)


def inspect(old: Items, new: Items, *, complete: bool = True, removed: int | None = None) -> Report:
    """``removed``: records that will disappear, when the caller knows it better than the difference of ids."""
    report = Report()
    for sid, r in new.items():
        if damaged(r) and not (sid in old and damaged(old[sid])):
            report.quarantine[sid] = "damaged text"
        elif sid in old and became_another_work(old[sid], r):
            report.quarantine[sid] = "the id names another work"
    if not old:
        if report.quarantine and len(report.quarantine) > max(FEW, MAX_SUSPECT * len(new)):
            report.refused.append(f"{len(report.quarantine)} of {len(new)} records are damaged")
        return report
    lost = removed if removed is not None else len(old.keys() - new.keys()) if complete else 0
    grown, common = len(new.keys() - old.keys()), old.keys() & new.keys()

    def too_many(n: int, share: float, total: int, what: str) -> None:
        if n > max(share * total, FEW):
            report.refused.append(f"{n} of {total} {what}")

    too_many(lost, MAX_LOSS, len(old), "records would disappear")
    too_many(grown, MAX_GROWTH, len(old), "records would be added at once (counted against the stored ones)")
    for reason, n in Counter(report.quarantine.values()).items():
        too_many(n, MAX_SUSPECT, len(new), f"records are suspect: {reason}")
    too_many(sum(retitled(old[sid], new[sid]) for sid in common), MAX_RETITLED, len(common), "records change every title")
    held, dropped = Counter(), Counter()
    for sid in common:
        after = {a.name for a in new[sid].attributes}
        for name in {a.name for a in old[sid].attributes}:
            held[name] += 1
            dropped[name] += name not in after
    for name, n in sorted(dropped.items()):
        too_many(n, MAX_FIELD_LOSS, held[name], f"records would lose their {name}")
    return report
