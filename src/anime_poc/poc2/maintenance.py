"""X6: twelve months of upkeep of the unified catalogue.

Two parts that never share a table:
- ``replay``: the works that really premiered in 2026 enter in the month of their premiere, and nothing else changes.
  The records are real; the month of entry is an approximation, because sources announce works earlier.
- ``synthetic``: the same replay plus invented events (corrections, merges, deletions, unfinished airing data). Their
  frequency is the measured one for Wikidata and an assumption for the other sources.

Every month goes through the same steps as a real update: guard, linking, ids kept by the registry, queue of doubts.
"""

from __future__ import annotations

import random
import re
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from ..catalog import Records
from ..guard import inspect
from ..models import BROADCAST, Attribute, SourceRecord
from . import unify
from .unify import Catalogue, Node, Registry

MONTHS = 12
AIRING = 3  # months in which a season has no final episode count nor end date
SERIOUS = {("start_date", "another year"), ("start_date", "another month"), ("format", "different")}


@dataclass(frozen=True, slots=True)
class Rates:
    """Yearly share of the records of each source."""

    replaced: dict[str, float]  # attribute -> a stored value is replaced
    merged: float
    deleted: float

    def times(self, k: float) -> Rates:
        return Rates({n: v * k for n, v in self.replaced.items()}, self.merged * k, self.deleted * k)


@dataclass(slots=True)
class State:
    records: Records
    catalogue: Catalogue
    asked: set[frozenset[Node]] = field(default_factory=set)
    troubled: set[tuple[str, str, str]] = field(default_factory=set)
    moved: dict[Node, Node] = field(default_factory=dict)


def arrivals(records: Records, first_month: int) -> tuple[Records, list[Records]]:
    """What was there before the first month, and what comes in each of the twelve."""
    base = {p: {} for p in records}
    monthly = [{p: {} for p in records} for _ in range(MONTHS)]
    for p, rs in records.items():
        for sid, r in rs.items():
            start = None if r.level == BROADCAST else unify.view(r).first
            place = start - first_month if start is not None else -1
            (monthly[place] if 0 <= place < MONTHS else base)[p][sid] = r
    return base, monthly


def _doubts(c: Catalogue) -> set[frozenset[Node]]:
    return {frozenset((t.a, t.b)) for t in unify.queue(c)}


def _conflicts(c: Catalogue) -> set[tuple[str, str, str]]:
    return {(u.id, *x) for u in c.units for x in u.conflicts if x in SERIOUS}


def _shown(c: Catalogue) -> dict[str, tuple]:
    return {u.id: tuple(a and a.value for a in (u.title, u.value("start_date"), u.value("format"))) for u in c.units}


def begin(records: Records, ordinals: dict[str, int]) -> State:
    c = unify.build(records, ordinals)
    return State(records, c, _doubts(c), _conflicts(c))


def advance(state: State, incoming: Records, ordinals: dict[str, int], moved: dict[Node, Node] | None = None,
            closed: bool = False) -> tuple[State, dict]:
    """One monthly update. ``incoming`` holds the full new copy of every source."""
    started = time.perf_counter()
    refused, kept = [], {}
    for p, new in incoming.items():
        old = state.records.get(p, {})
        report = inspect(old, new)
        if report.refused:
            refused.append(p)
            kept[p] = old
        else:
            kept[p] = {sid: old.get(sid, r) if sid in report.quarantine else r for sid, r in new.items()}
            kept[p] = {sid: r for sid, r in kept[p].items() if sid in old or sid not in report.quarantine}
    before = state.catalogue
    moved = {**state.moved, **(moved or {})}
    now = unify.build(kept, ordinals, before.registry, before.series_registry, moved)
    current, redirects = {u.id for u in now.units}, now.registry.redirects
    old_ids = {u.id for u in before.units}
    alive = [n for n in before.registry.owner if n in now.registry.owner]
    parted = sum((o if (o := before.registry.owner[n]) in current else redirects.get(o)) != now.registry.owner[n] for n in alive)
    doubts, troubled = _doubts(now), _conflicts(now)
    was, shown = _shown(before), _shown(now)
    row = {
        "units": len(current), "new_units": len(current - old_ids),
        "new_doubts": len(doubts - state.asked), "new_serious_conflicts": len(troubled - state.troubled),
        "shown_values_changed": sum(was[i] != shown[i] for i in was.keys() & shown.keys()),
        "ids_joined": sum(bool(redirects.get(i)) for i in old_ids - current),
        "ids_gone_from_every_source": sum(redirects.get(i) == "" for i in old_ids - current),
        "ids_without_destination": sum(i not in redirects for i in old_ids - current),
        "records_moved_to_another_id": parted, "sources_refused": len(refused),
        "seconds": round(time.perf_counter() - started, 1),
    }
    return State(kept, now, state.asked | doubts, state.troubled | troubled, moved), row


def replay(records: Records, ordinals: dict[str, int], first_month: int) -> tuple[list[dict], State]:
    base, monthly = arrivals(records, first_month)
    state, rows = begin(base, ordinals), []
    for n, new in enumerate(monthly, 1):
        incoming = {p: {**state.records[p], **new[p]} for p in records}
        state, row = advance(state, incoming, ordinals)
        rows.append({"month": n, "records_added": sum(map(len, new.values())), **row})
    return rows, state


# --- Invented events ------------------------------------------------------------------------------------------

def _corrected(r: SourceRecord, name: str, rng: random.Random, shifts: list[int]) -> SourceRecord:
    """Another plausible value for one field. ``shifts``: days that a date may move."""
    from datetime import date, timedelta

    out, done = [], False
    for a in r.attributes:
        if a.name == name and not done:
            done = True
            if name in ("start_date", "end_date"):
                if a.qualifier == "day":
                    a = replace(a, value=(date.fromisoformat(a.value) + timedelta(days=rng.choice(shifts))).isoformat())
                elif len(a.value) == 4:
                    a = replace(a, value=str(int(a.value) + rng.choice((-1, 1))))
            elif name in ("episode_count", "season_count"):
                a = replace(a, value=str(max(1, int(a.value) + rng.choice((-1, 1, 1, 2)))))
            else:
                a = replace(a, value=a.value + rng.choice(("!", " 新版", "～")))
        out.append(a)
    return replace(r, attributes=out)


def _unfinished(r: SourceRecord) -> SourceRecord:
    return replace(r, attributes=[a for a in r.attributes if a.name not in ("end_date", "episode_count")])


def synthetic(records: Records, ordinals: dict[str, int], first_month: int, rates: Rates, shifts: list[int],
              seed: int, outage: dict[str, set[int]] | None = None) -> tuple[list[dict], State]:
    """The real arrivals with invented events on top. ``outage``: months in which a source gives nothing new."""
    rng = random.Random(seed)
    base, monthly = arrivals(records, first_month)
    truth: Records = {p: dict(rs) for p, rs in base.items()}  # what each source publishes
    month_of: dict[Node, int] = {}
    state, rows = begin(base, ordinals), []
    for n, new in enumerate(monthly, 1):
        events: Counter = Counter()
        moved: dict[Node, Node] = {}
        for p in sorted(records):
            ids = sorted(sid for sid, r in truth[p].items() if r.level != BROADCAST)
            for name, yearly in sorted(rates.replaced.items()):
                holders = [sid for sid in ids if truth[p][sid].first(name)]
                for sid in rng.sample(holders, round(len(holders) * yearly / MONTHS)):
                    truth[p][sid] = _corrected(truth[p][sid], name, rng, shifts)
                    events["corrections"] += 1
            for sid in rng.sample(ids, round(len(ids) * rates.deleted / MONTHS)):
                del truth[p][sid]
                events["deletions"] += 1
            for sid in rng.sample(sorted(truth[p].keys() & set(ids)), round(len(ids) * rates.merged / MONTHS)):
                other = re.sub(r"\d+", lambda m: f"9{int(m[0]):08}", sid)  # the page that stays is another one with the same content
                truth[p][other] = replace(truth[p].pop(sid), source_id=other)
                moved[p, sid] = p, other
                events["merges"] += 1
            for sid, r in new[p].items():
                truth[p][sid] = _unfinished(r) if r.format == "tv" else r
                month_of[p, sid] = n
            for (q, sid), entered in month_of.items():
                if q == p and n - entered == AIRING and sid in truth[p]:
                    truth[p][sid] = records[p][sid]
                    events["seasons_finished"] += 1
        incoming = {p: state.records[p] if n in (outage or {}).get(p, ()) else dict(truth[p]) for p in records}
        state, row = advance(state, incoming, ordinals, moved)
        rows.append({"month": n, "records_added": sum(map(len, new.values())),
                     **{k: events[k] for k in ("corrections", "merges", "deletions", "seasons_finished")}, **row})
    return rows, State({}, unify.Catalogue([], {}, {}, [], Registry(), Registry(), {}))  # light: it may cross processes


# --- Losing a source ------------------------------------------------------------------------------------------

def without(records: Records, c: Catalogue, ordinals: dict[str, int], since: int) -> list[dict]:
    """The catalogue of today with one source less: what remains, and which ids still lead somewhere."""
    def recent(cat: Catalogue) -> list[unify.Unit]:
        return [u for u in cat.units if not u.division and (s := u.value("start_date")) and int(s.value[:4]) >= since]

    def summary(name: str, cat: Catalogue) -> dict:
        ids, new = {u.id for u in cat.units}, recent(cat)
        old = {u.id for u in c.units}
        keep = {u.id for u in recent(c)}
        alive = lambda i: i in ids or bool(cat.registry.redirects.get(i))  # noqa: E731
        return {"sources": name, "units": len(cat.units), "units_lost": sum(not alive(i) for i in old),
                f"units_since_{since}": len(new), f"units_lost_since_{since}": sum(not alive(i) for i in keep),
                f"complete_since_{since}": sum(not u.missing for u in new), "ids_without_destination":
                sum(i not in ids and i not in cat.registry.redirects for i in old)}

    out = [summary("all", c)]
    for lost in sorted(records):
        left = {p: rs for p, rs in records.items() if p != lost}
        cat = unify.build(left, ordinals, c.registry, c.series_registry)
        out.append(summary(f"without_{lost}", cat))
        back = unify.build(records, ordinals, cat.registry, cat.series_registry)
        out[-1]["records_with_another_id_when_it_returns"] = sum(
            back.registry.owner[n] != i and back.registry.redirects.get(i) != back.registry.owner[n] for n, i in c.registry.owner.items())
    out[0]["records_with_another_id_when_it_returns"] = 0
    return out


def blind_spot(records: Records, c: Catalogue, last_month: int, spans: Iterable[int] = (1, 3, 6)) -> list[dict]:
    """If a source stops answering for some months, how many of the works of those months does nobody else bring?"""
    out = []
    for lost in sorted(records):
        for span in spans:
            fresh = [u for u in c.units if not u.division
                     and any((v := unify.view(records[n[0]][n[1]])).first is not None and last_month - span < v.first <= last_month for n in u.nodes)]
            only = sum({n[0] for n in u.nodes} == {lost} for u in fresh)
            out.append({"source_down": lost, "months": span, "works_premiered": len(fresh), "nobody_else_has_them": only,
                        "share": round(only / len(fresh), 4) if fresh else 0})
    return out


# --- People ---------------------------------------------------------------------------------------------------

def workload(rows: list[dict], backlog: int, minutes_doubt: float, minutes_new: float, hours_week: float) -> list[dict]:
    """Queue of a team that gives ``hours_week``. The minutes are assumptions; the tasks come from the simulation."""
    waiting, out = backlog * minutes_doubt / 60, []
    for r in rows:
        demand = ((r["new_doubts"] + r["new_serious_conflicts"]) * minutes_doubt + r["new_units"] * minutes_new) / 60
        waiting = max(0.0, waiting + demand - hours_week * 52 / 12)
        out.append({"month": r["month"], "hours_needed": round(demand, 1), "hours_waiting": round(waiting, 1)})
    return out
