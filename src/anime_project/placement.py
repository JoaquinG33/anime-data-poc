"""Where does each season go? One series and one number, or the record stays out of the navigation.

The source usually states both. When it does not, or when it gives one number to several records, the title may settle it:
'Segunda temporada de X' is not the first season, whatever its qualifier says. What is read from a title is marked as
derived and the viewer is told. The rule was measured by hiding stated numbers: docs/phase2/ALGORITHM_EVALUATION.md.

Nothing is merged and a stated, undisputed number is never changed. Pure functions: the order of the records is irrelevant.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass

from anime_poc.models import FRANCHISE, SEASON, TITLE_ATTRIBUTES, WORK, SourceRecord
from anime_poc.normalize import date_gap_days, title_key
from anime_poc.poc21 import names

Records = dict[str, SourceRecord]
SERIES = frozenset({"tv", "ona", "ova"})  # formats that come in seasons
ORDINAL = re.compile(r"[1-9][0-9]{0,5}")
WEEK = 7  # days between late-night schedules, streaming and time zones
SHORT = 4  # shorter names are not enough to look for a series


@dataclass(frozen=True, slots=True)
class Slot:
    parent: str
    ordinal: int
    order_field: str = ""  # title that gave the number, when the source did not state a usable one
    series_field: str = ""  # title that gave the series
    twins: tuple[str, ...] = ()  # other records of the same season, kept out


@dataclass(frozen=True, slots=True)
class Reading:
    """What the titles of one record say. ``number`` only when all of them agree and none names a part."""

    number: int | None
    field: str
    bases: frozenset[str]


def titles(r: SourceRecord) -> list:
    return [a for a in r.attributes if a.name in TITLE_ATTRIBUTES and a.value.strip()]


def related(r: SourceRecord, kind: str) -> set[str]:
    return {a.value for a in r.attributes if a.name == "relation" and a.qualifier == kind}


def read_titles(r: SourceRecord) -> Reading:
    numbers, bases, part = {}, set(), False
    for a in sorted(titles(r), key=lambda a: (a.source_field, a.value)):
        name = names.parse(a.value)
        bases.add(name.base)
        part = part or name.half is not None
        if name.season:
            numbers.setdefault(name.season, a.source_field)
    number = next(iter(numbers)) if len(numbers) == 1 and not part else None
    return Reading(number, numbers.get(number, ""), frozenset(bases - {""}))


def premiere(r: SourceRecord) -> str:
    a = r.first("start_date")
    return a.value if a else ""


def earlier(a: str, b: str) -> bool | None:
    """Compare only the precision that both dates share. None: it cannot be told."""
    size = min(len(a), len(b))
    return None if a[:size] == b[:size] else a[:size] < b[:size]


def _fits(number: int, sid: str, others: dict[str, int], records: Records) -> bool:
    """No dated sibling and no stated 'previous' or 'next' may contradict the number."""
    day, me = premiere(records[sid]), records[sid]
    for other, n in others.items():
        r = records[other]
        low, high = (premiere(r), day) if n < number else (day, premiere(r))
        if n == number or earlier(low, high) is False:
            return False
        after = other in related(me, "follows") or sid in related(r, "followed_by")
        before = other in related(me, "followed_by") or sid in related(r, "follows")
        if after and n != number - 1 or before and n != number + 1:
            return False
    return True


def _same_season(ids: list[str], number: int, readings: dict[str, Reading], records: Records) -> bool:
    """Several records for one place: the same name or the same number in the title, and no date against."""
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            x, y = readings[a], readings[b]
            if not (x.bases & y.bases or x.number == y.number == number):
                return False
            if (p := premiere(records[a])) and (q := premiere(records[b])) and date_gap_days(p, q) > WEEK:
                return False
    return True


def _oldest(ids: Iterable[str]) -> str:
    """Wikidata keeps the oldest item when it joins two, so the choice survives the repair of the duplicate."""
    return min(ids, key=lambda q: (len(q), q))


class _Places:
    def __init__(self, records: Records, excluded: dict[str, str]) -> None:
        self.records, self.out = records, dict(excluded)
        self.seasons = [sid for sid in sorted(records) if records[sid].level == SEASON]
        self.readings = {sid: read_titles(records[sid]) for sid in self.seasons}
        self.placed: dict[str, Slot] = {}
        self.parent: dict[str, str] = {}
        self.series_field: dict[str, str] = {}
        self.stated: dict[str, int] = {}
        # Even a hidden or ambiguous record can make the place of its sibling unsafe.
        self.positions: dict[tuple[str, int], set[str]] = defaultdict(set)
        self.children: dict[str, set[str]] = defaultdict(set)

    def run(self) -> tuple[dict[str, Slot], dict[str, str]]:
        for sid in self.seasons:
            for a in self.records[sid].attributes:
                if a.name == "season_number" and re.fullmatch("[0-9]{1,6}", a.value):
                    self.positions[a.qualifier, int(a.value)].add(sid)
        works = self._works()
        for sid in self.seasons:
            if sid not in self.out:
                self._find_series(sid, works)
        undecided = [sid for sid in self.seasons if sid not in self.out and not self._place_stated(sid)]
        for sid in undecided:
            self.children[self.parent[sid]].add(sid)
        for parent in sorted({self.parent[sid] for sid in undecided}):
            self._settle(parent, sorted(self.children[parent]))
        return self.placed, self.out

    def _works(self) -> dict[str, set[str]]:
        works: dict[str, set[str]] = defaultdict(set)
        for sid, r in self.records.items():
            if r.level == WORK and r.format in SERIES and sid not in self.out:
                for a in titles(r):
                    works[title_key(a.value)].add(sid)
        return works

    def _find_series(self, sid: str, works: dict[str, set[str]]) -> None:
        r = self.records[sid]
        stated = related(r, "part_of_series")
        series = {p for p in stated if p in self.records and self.records[p].level == WORK
                  and self.records[p].format in SERIES and p not in self.out}  # fmt: skip
        # A parent outside the scope (the franchise, the manga) does not compete with the series.
        competing = {p for p in stated - series if p in self.records and self.records[p].level != FRANCHISE}
        if len(series) == 1 and not competing:
            self.parent[sid] = next(iter(series))
        elif stated:
            self.out[sid] = "multiple_parents" if len(series | competing) > 1 else "unavailable_parent"
        elif not (found := self._series_from_title(sid, works)):
            self.out[sid] = "missing_parent"
        else:
            self.parent[sid], self.series_field[sid] = found, self.readings[sid].field

    def _series_from_title(self, sid: str, works: dict[str, set[str]]) -> str | None:
        """'X, season 3' belongs to X when exactly one series has that name and it does not start later."""
        reading = self.readings[sid]
        if reading.number is None:
            return None
        bases = {names.parse(a.value).base for a in titles(self.records[sid]) if names.parse(a.value).season}
        found = [works[b] for b in bases if len(b) >= SHORT and works.get(b)]
        common = set.intersection(*found) if found else set()
        if len(common) != 1:
            return None
        (series,) = common
        return None if earlier(premiere(self.records[sid]), premiere(self.records[series])) else series

    def _place_stated(self, sid: str) -> bool:
        raw = {a.value for a in self.records[sid].attributes
               if a.name == "season_number" and a.qualifier == self.parent[sid]}  # fmt: skip
        elsewhere = any(a.name == "season_number" and a.qualifier != self.parent[sid] and a.qualifier in self.records
                        for a in self.records[sid].attributes)  # fmt: skip
        if elsewhere or len(raw) > 1 or raw and not ORDINAL.fullmatch(next(iter(raw))):
            self.out[sid] = "uncertain_ordinal"
            return True
        if not raw:
            return False
        number = self.stated[sid] = int(next(iter(raw)))
        if len(self.positions[self.parent[sid], number]) > 1:
            return False
        self.placed[sid] = Slot(self.parent[sid], number)
        self.children[self.parent[sid]].add(sid)
        return True

    def _settle(self, parent: str, family: list[str]) -> None:
        """Records of one series without a usable number. Titles decide, and only where nothing contradicts them."""
        claim = {}
        for sid in family:
            if sid in self.placed:
                claim[sid] = self.placed[sid].ordinal
            else:  # a number shared with others is only worth what the title says
                claim[sid] = self.readings[sid].number or self.stated.get(sid)
        by_number: dict[int, list[str]] = defaultdict(list)
        for sid, number in claim.items():
            if number is not None:
                by_number[number].append(sid)
        chosen: dict[str, Slot] = {}
        for number, ids in sorted(by_number.items()):
            # Somebody that is hidden for another reason also says to be here.
            foreign = {x for x in self.positions[parent, number] if x not in family}
            if any(sid in self.placed for sid in ids) or foreign:
                continue
            if not any(self.readings[sid].number == number for sid in ids):
                continue
            if len(ids) > 1 and not _same_season(ids, number, self.readings, self.records):
                continue
            sid = _oldest(ids)
            others = {x: n for x, n in claim.items() if n is not None and x not in ids}
            if not _fits(number, sid, others, self.records):
                continue
            read = self.stated.get(sid) != number
            chosen[sid] = Slot(parent, number, self.readings[sid].field if read else "",
                               self.series_field.get(sid, ""), tuple(x for x in sorted(ids) if x != sid))  # fmt: skip
        self.placed |= chosen
        twins = {x for slot in chosen.values() for x in slot.twins}
        for sid in family:
            if sid in twins:
                self.out[sid] = "duplicate_season"
            elif sid not in self.placed:
                self.out[sid] = "duplicate_ordinal" if sid in self.stated else "uncertain_ordinal"


def place(records: Records, excluded: dict[str, str]) -> tuple[dict[str, Slot], dict[str, str]]:
    """Places and reasons to stay out. ``excluded``: records that are already out for reasons of their own."""
    return _Places(records, excluded).run()
