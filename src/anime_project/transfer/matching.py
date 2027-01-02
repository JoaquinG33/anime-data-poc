"""Which entry is each work of the file? Two independent signs and no contradiction, or it stays pending.

Signs: the identifier that Wikidata gives for that site, an identical title and the number of episodes. The identifier alone is not
enough: in the source it may belong to another work or to a record that groups several seasons. And when the entry has another
identifier of the same site, equal titles and episodes are not enough either: remakes share both. Season numbers are read with
the engine of PoC 2.1 (``names.parse``); nothing of the catalogue is changed.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from rapidfuzz import fuzz

from anime_poc.normalize import title_key
from anime_poc.poc21 import names

from ..placement import SHORT
from ..projection import sound
from .formats import Item, OwnList

ALIKE = 90  # only to support an identifier, never to find a work
# format in the file -> formats of ours that do not contradict it
COMPATIBLE = {
    "tv": {"tv", "season", "ona"},
    "ona": {"ona", "tv", "season", "short"},
    "ova": {"ova", "season", "special", "short"},
    "movie": {"movie", "short", "special"},
    "special": {"special", "ova", "ona", "tv", "movie", "short"},
}


@dataclass(frozen=True, slots=True)
class Match:
    entry_id: str | None
    reason: str  # how it was found, or why it was not
    candidates: tuple[str, ...] = ()


class Matcher:
    def __init__(self, db: sqlite3.Connection, source: str) -> None:
        self.source = source
        self.entries = {r["id"]: r for r in db.execute("SELECT * FROM entry ORDER BY id")}
        self.by_source = {r["source_id"]: r["id"] for r in self.entries.values()}
        self.children: dict[str, dict[int, str]] = defaultdict(dict)
        for r in self.entries.values():
            if r["parent"]:
                self.children[r["parent"]][r["ordinal"]] = r["id"]
        self.external: dict[str, set[str]] = defaultdict(set)
        self.numbers: dict[str, set[str]] = defaultdict(set)
        self.titles: dict[str, set[str]] = defaultdict(set)
        self.keys: dict[str, set[str]] = defaultdict(set)
        self.sounds: dict[str, set[str]] = defaultdict(set)
        for f in db.execute(
            "SELECT entity_id,name,value,qualifier FROM fact WHERE name LIKE 'title_%' OR name='external_id'"
        ):
            if f["name"] == "external_id":
                if f["qualifier"] == source:
                    self.external[f["value"]].add(f["entity_id"])
                    self.numbers[f["entity_id"]].add(f["value"])
            elif key := title_key(f["value"]):
                self.titles[key].add(f["entity_id"])
                self.keys[f["entity_id"]].add(key)
                if heard := sound(f["value"]):
                    self.sounds[f["entity_id"]].add(heard)

    def find_all(self, items: list[Item]) -> list[Match]:
        """Two works of the file cannot be the same entry: half a season and the whole one, for instance."""
        found = [self.find(item) for item in items]
        owners = defaultdict(list)
        for i, match in enumerate(found):
            if match.entry_id:
                owners[match.entry_id].append(i)
        for entry_id, positions in owners.items():
            if len(positions) > 1:
                for i in positions:
                    found[i] = Match(None, "several_for_one", (entry_id,))
        return found

    def find(self, item: Item) -> Match:
        if self.source == OwnList.source:
            return self._own(item)
        name = names.parse(item.title)
        by_id = self._seasons(self.external.get(item.external_id, set()), name.season)
        if by_id:
            fits = [e for e in by_id if not self._against(item, name, e)]
            if len(fits) == 1 and len(by_id) == 1:
                # Is the identifier of a long series about its first season? Only the number of episodes tells.
                carriers = self.external[item.external_id]
                whole = fits[0] not in carriers and name.season is None
                titled, counted = self._same_title(item, name, fits[0]), self._same_count(item, fits[0])
                # A record with several identifiers groups several works: a series and its web version with one title, or
                # two arcs of twelve episodes. There, either sign alone may belong to the other work.
                grouped = any(len(self.numbers[c]) > 1 for c in carriers)
                if titled and not whole and (counted or not grouped):
                    return Match(fits[0], "id_and_title")
                if counted and (titled or not grouped):
                    return Match(fits[0], "id_and_episodes")
                return Match(None, "only_id", tuple(by_id))
            return Match(None, "contradiction" if not fits else "several", tuple(by_id))
        by_title = self._seasons(self.titles.get(title_key(item.title), set()), name.season)
        if not by_title and name.season and len(name.base) >= SHORT:
            series = {e for e in self.titles.get(name.base, ()) if self.children.get(e)}
            by_title = sorted({c for s in series if (c := self.children[s].get(name.season))})
        fits = [e for e in by_title if not self._against(item, name, e)]
        if len(fits) == 1 and len(by_title) == 1 and self._same_count(item, fits[0]):
            return Match(fits[0], "title_and_episodes")
        if not by_title:
            return Match(None, "not_found")
        return Match(None, "only_title" if fits else "contradiction", tuple(by_title))

    def _own(self, item: Item) -> Match:
        """Our own file names the record and its place. If the place changed, the viewer decides."""
        entry_id = self.by_source.get(item.external_id)
        if not entry_id:
            return Match(None, "not_found")
        e = self.entries[entry_id]
        series = self.entries[e["parent"]]["source_id"] if e["parent"] else None
        same = (e["kind"], series, e["ordinal"]) == (
            item.kind,
            item.raw.get("series"),
            item.raw.get("ordinal"),
        )
        return Match(entry_id, "own") if same else Match(None, "moved", (entry_id,))

    def _seasons(self, ids: set[str], number: int | None) -> list[str]:
        """Other sites list each season, and the source often puts the identifier of the first one on the whole series."""
        found = set()
        for e in ids:
            seasons = self.children.get(e)
            found.add(seasons.get(number or 1, e) if seasons else e)
        return sorted(found)

    def _against(self, item: Item, name: names.Name, entry_id: str) -> bool:
        e = self.entries[entry_id]
        return bool(
            self.children.get(entry_id)
            or (item.kind in COMPATIBLE and e["kind"] not in COMPATIBLE[item.kind])
            or (item.episodes and e["episodes"] and item.episodes != e["episodes"])
            or (name.half and name.half > 1)
            or (name.season and e["ordinal"] and name.season != e["ordinal"])
            or (
                (name.season or 1) > 1
                and not e["ordinal"]
                and title_key(item.title) not in self.keys[entry_id]
            )
            or (e["episodes"] and item.seen > e["episodes"])
            or ((known := self._known(e)) and item.external_id not in known)
        )

    def _known(self, e: sqlite3.Row) -> set[str]:
        """Identifiers of that site for this entry. On a series, the source writes the one of its first season."""
        own = self.numbers.get(e["id"], set())
        return own or (self.numbers.get(e["parent"], set()) if e["ordinal"] == 1 else set())

    def _same_count(self, item: Item, entry_id: str) -> bool:
        """One episode is what every film has: it proves nothing."""
        return bool(
            item.episodes and item.episodes > 1 and item.episodes == self.entries[entry_id]["episodes"]
        )

    def _same_title(self, item: Item, name: names.Name, entry_id: str) -> bool:
        key, heard = title_key(item.title), sound(item.title)
        parent = self.entries[entry_id]["parent"]
        own = self.keys[entry_id] | (self.keys[parent] if parent else set())
        if {key, name.base} & own or heard and heard in self.sounds[entry_id] | self.sounds[parent]:
            return True
        return any(min(len(key), len(k)) >= 8 and fuzz.ratio(key, k) >= ALIKE for k in own)
