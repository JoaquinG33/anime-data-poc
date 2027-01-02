"""Do the records of one series agree with each other? Shared by the index and by the recurrent audit.

A difference is not always an error. Late-night programmes change day, and many series records were written when the first
season ended and never updated. Those cases are explained as such (``NOTE``); the rest are left as unexplained (``WARNING``).
No rule decides which value is right and no value is changed.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise

from anime_poc.normalize import date_gap_days

from .placement import WEEK, earlier

NOTE, WARNING = "note", "warning"
LEVELS = {
    "season_before_start": WARNING,
    "season_after_end": WARNING,
    "series_end_outdated": NOTE,
    "season_episode_sum": WARNING,
    "series_episodes_outdated": NOTE,
    "ordinal_over_total": NOTE,
    "season_order": WARNING,
    "same_title_date": WARNING,
    "twin_season": NOTE,
    "ordinal_from_title": NOTE,
    "series_from_title": NOTE,
    "episode_count": WARNING,
    "season_count": WARNING,
}


@dataclass(frozen=True, slots=True, order=True)
class Caution:
    id: str
    reason: str
    detail: str = ""

    @property
    def level(self) -> str:
        return LEVELS[self.reason]


def clearly_later(a: str | None, b: str | None) -> bool:
    """``a`` is after ``b``. Exact days get a week of margin: a late-night schedule and a calendar differ by one."""
    if not (a and b and earlier(b, a)):
        return False
    return len(a) < 10 or len(b) < 10 or date_gap_days(a, b) > WEEK


def near(a: str | None, b: str | None) -> bool:
    return bool(a and b and date_gap_days(a, b) <= WEEK)


def _family(series: Mapping, seasons: list[Mapping]) -> Iterable[Caution]:
    sid = series["id"]
    last = seasons[-1]["ordinal"]
    if series["declared_seasons"] and last > series["declared_seasons"]:
        yield Caution(sid, "ordinal_over_total", f"{series['declared_seasons']}<{last}")
    if any(clearly_later(series["premiere"], s["premiere"]) for s in seasons):
        yield Caution(sid, "season_before_start")
    swapped = [
        f"{before['ordinal']}>{after['ordinal']}"
        for before, after in pairwise(seasons)
        if clearly_later(before["premiere"], after["premiere"])
    ]
    if swapped:  # one caution for each series and reason, however many pairs there are
        yield Caution(sid, "season_order", ",".join(swapped))
    end = series["ending"]
    if any(clearly_later(s[field], end) for s in seasons for field in ("premiere", "ending")):
        closed = [s["ordinal"] for s in seasons[:-1] if near(s["ending"], end)]
        yield Caution(
            sid, "series_end_outdated" if closed else "season_after_end", str(closed[-1]) if closed else ""
        )
    yield from _episodes(series, seasons)


def _episodes(series: Mapping, seasons: list[Mapping]) -> Iterable[Caution]:
    total = series["episodes"]
    if not total or sum(s["episodes"] or 0 for s in seasons) <= total:
        return
    added = 0
    for position, season in enumerate(seasons, 1):
        if season["ordinal"] != position or not season["episodes"]:
            break
        added += season["episodes"]
        if added == total:
            yield Caution(series["id"], "series_episodes_outdated", str(position))
            return
    yield Caution(series["id"], "season_episode_sum")


def families(entries: Iterable[Mapping]) -> dict[str, list[Mapping]]:
    found: dict[str, list[Mapping]] = defaultdict(list)
    for e in entries:
        if e["parent"]:
            found[e["parent"]].append(e)
    for seasons in found.values():
        seasons.sort(key=lambda s: s["ordinal"])
    return dict(sorted(found.items()))


def check(entries: Mapping[str, Mapping]) -> list[Caution]:
    return sorted(
        c for sid, seasons in families(entries.values()).items() for c in _family(entries[sid], seasons)
    )


def twins(entries: Mapping[str, Mapping], titles: Mapping[str, set[str]]) -> list[tuple[str, str]]:
    """Pairs of the same kind, with one title in common and the same exact premiere. A reason to look, not to merge."""
    groups: dict[tuple, set[str]] = defaultdict(set)
    for eid, e in entries.items():
        if e["premiere"] and len(e["premiere"]) == 10:
            for key in titles.get(eid, ()):
                groups[e["kind"], e["premiere"], key].add(eid)
    pairs = set()
    for ids in groups.values():
        ordered = sorted(ids)
        for i, a in enumerate(ordered):
            for b in ordered[i + 1 :]:
                if not (entries[a]["parent"] and entries[a]["parent"] == entries[b]["parent"]):
                    pairs.add((a, b))
    return sorted(pairs)
