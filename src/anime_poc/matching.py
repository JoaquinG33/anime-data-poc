"""Entity resolution between pairs of providers.

Precision first: anything ambiguous goes to ``review`` and is never merged. Links are computed
pair by pair, so removing one provider only removes the links it takes part in.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from .models import BROADCAST, FRANCHISE, SEASON, SourceRecord
from .normalize import (
    date_gap_days,
    kana_to_romaji,
    romaji_key,
    season_number,
    side_markers,
    title_key,
)

AUTO, REVIEW = "auto", "review"
SAME, PART_OF, BROADCAST_OF = "same_as", "part_of", "broadcast_of"

SAME_DAY_GAP = 7  # premieres differ by a few days between countries, pre-airings and time zones
ID_DATE_GAP = 366
SCOPE_GAP = 180  # end dates further apart mean "one season" against "the whole run"
MIN_KEY = 3  # shorter title keys (K, 86, X) are never enough on their own
REVIEW_SIMILARITY = 88
SERIAL = {"tv", "ona", "unknown"}
VIDEO = {"ova", "ona", "special", "short", "unknown"}


@dataclass(slots=True)
class Candidate:
    """Precomputed comparison view of a source record."""

    provider: str
    id: str
    level: str
    format: str
    titles: frozenset[str]
    romaji: frozenset[str]
    season: int | None
    side: frozenset[str]
    start: str | None
    start_precision: str | None
    end: str | None
    ids: dict[str, frozenset[str]]
    single_run: bool = False


@dataclass(slots=True)
class Link:
    a: tuple[str, str]
    b: tuple[str, str]
    relation: str
    status: str
    confidence: float
    method: str
    reasons: list[str] = field(default_factory=list)


def build_candidate(r: SourceRecord) -> Candidate:
    titles, romaji, ids = set(), set(), defaultdict(set)
    main_titles: list[str] = []
    start = end = None
    for a in r.attributes:
        if a.name in ("title_ja", "title_intl", "title_romaji", "title_alt"):
            titles.add(title_key(a.value))
            if a.name != "title_alt":
                main_titles.append(a.value)
            if a.value.isascii() or a.name == "title_romaji":
                romaji.add(romaji_key(a.value))
        elif a.name == "title_kana":
            romaji.add(romaji_key(kana_to_romaji(a.value).replace(" ", "")))
        elif a.name == "start_date":
            start = start or a
        elif a.name == "end_date":
            end = end or a
        elif a.name == "external_id":
            ids[a.qualifier].add(a.value)
    numbers = {n for t in main_titles if (n := season_number(t))}
    side = set().union(*(side_markers(t) for t in main_titles)) if main_titles else set()
    return Candidate(
        r.provider, r.source_id, r.level, r.format,
        frozenset(t for t in titles if t), frozenset(t for t in romaji if t),
        max(numbers) if numbers else None, frozenset(side),
        start.value if start else None, start.qualifier if start else None,
        end.value if end else None, {k: frozenset(v) for k, v in ids.items()},
        "single_run" in r.values("note_flag"),
    )


def formats_compatible(a: str, b: str) -> bool:
    if a == b or "unknown" in (a, b):
        return True
    return (a in SERIAL and b in SERIAL) or (a in VIDEO and b in VIDEO)


def _index(items: Iterable[Candidate], keys) -> dict[str, list[Candidate]]:
    index: dict[str, list[Candidate]] = defaultdict(list)
    for c in items:
        for key in keys(c):
            index[key].append(c)
    return index


class PairMatcher:
    """Compare two providers. ``use_direct_ids``/``use_shared_ids`` exist for ablation studies."""

    def __init__(self, left: list[Candidate], right: list[Candidate], *,
                 use_direct_ids: bool = True, use_shared_ids: bool = True) -> None:
        self.left = [c for c in left if c.level != FRANCHISE]
        self.right = [c for c in right if c.level != FRANCHISE]
        self.use_direct_ids = use_direct_ids
        self.use_shared_ids = use_shared_ids
        self._by_id = {c.id: c for c in self.right}
        self._by_title = _index(self.right, lambda c: c.titles)
        self._by_romaji = _index(self.right, lambda c: c.romaji)
        self._by_shared = _index(self.right, self._shared_keys)

    @staticmethod
    def _shared_keys(c: Candidate) -> Iterator[str]:
        for scheme in ("imdb", "tvdb_series"):
            for value in c.ids.get(scheme, ()):
                yield f"{scheme}:{value}"

    def _pairs(self) -> Iterator[tuple[Candidate, Candidate, set[str]]]:
        for a in self.left:
            found: dict[str, tuple[Candidate, set[str]]] = {}

            def add(c: Candidate, how: str, found=found) -> None:
                found.setdefault(c.id, (c, set()))[1].add(how)

            if self.use_direct_ids:
                for value in a.ids.get(self.right[0].provider, ()) if self.right else ():
                    if value in self._by_id:
                        add(self._by_id[value], "direct_id")
                # The identifier may be stated on the other side instead.
                for c in self._reverse_ids().get(a.id, ()):
                    add(c, "direct_id")
            if self.use_shared_ids:
                for key in self._shared_keys(a):
                    for c in self._by_shared.get(key, ()):
                        add(c, key.split(":")[0])
            for key in a.titles:
                for c in self._by_title.get(key, ()):
                    add(c, "title")
            for key in a.romaji:
                if len(key) >= MIN_KEY:
                    for c in self._by_romaji.get(key, ()):
                        add(c, "romaji")
            for c, how in found.values():
                yield a, c, how

    def _reverse_ids(self) -> dict[str, list[Candidate]]:
        if not hasattr(self, "_reverse"):
            provider = self.left[0].provider if self.left else ""
            self._reverse = _index(self.right, lambda c: c.ids.get(provider, ()))
        return self._reverse

    def run(self) -> list[Link]:
        links = []
        split_shows: set[tuple[str, str]] = set()
        for a, b, how in self._pairs():
            if not (link := score(a, b, how)):
                continue
            links.append(link)
            run, other = (a, b) if a.single_run else (b, a)
            if run.single_run and other.level == SEASON and run.start and other.start:
                if date_gap_days(run.start, other.start) <= SAME_DAY_GAP:
                    split_shows.add((run.provider, run.id))
        for link in links:
            if link.status == AUTO and (link.a in split_shows or link.b in split_shows):
                link.status, link.confidence = REVIEW, 0.6
                link.reasons.append("a season entity starts on the same date: scope is ambiguous")
        return enforce_one_to_one(links)


def score(a: Candidate, b: Candidate, how: set[str]) -> Link | None:
    """Decide one candidate pair. ``None`` means the pair is rejected."""
    ends = ((a.provider, a.id), (b.provider, b.id))
    gap = date_gap_days(a.start, b.start) if a.start and b.start else None
    title = "title" in how and any(len(t) >= MIN_KEY for t in a.titles & b.titles)
    romaji = "romaji" in how
    id_based = how & {"direct_id", "imdb", "tvdb_series"}
    method = "+".join(sorted(how))

    if BROADCAST in (a.level, b.level):
        if title and formats_compatible(a.format, b.format):
            return Link(*ends, BROADCAST_OF, REVIEW, 0.6, method, ["listing evidence only"])
        return None
    if (a.level == SEASON) != (b.level == SEASON):
        # A season entity against a whole show: containment, never identity.
        if id_based or title:
            other = b if a.level == SEASON else a
            season = a if a.level == SEASON else b
            if other.season and other.season == season.season and gap is not None and gap <= SAME_DAY_GAP:
                return Link(*ends, SAME, REVIEW, 0.7, method, ["season entity against sequel record"])
            return Link(*ends, PART_OF, REVIEW, 0.7, method, ["season against show"])
        return None

    reasons = []
    if not formats_compatible(a.format, b.format):
        reasons.append(f"format {a.format}/{b.format}")
    if (a.season or 1) != (b.season or 1):
        reasons.append(f"season {a.season}/{b.season}")
    if a.side != b.side and not id_based:
        reasons.append("movie/ova/special marker on one side only")
    if a.single_run != b.single_run:
        # A broadcast run may be the first season of the other record: both ends must agree.
        if not a.end or not b.end:
            reasons.append("scope unverified: end date missing")
        elif date_gap_days(a.end, b.end) > SCOPE_GAP:
            reasons.append("end dates differ: season against whole run")
        if 1 in (a.season, b.season) and a.season != b.season:
            reasons.append("explicit first season on one side only")
    elif a.end and b.end and date_gap_days(a.end, b.end) > SCOPE_GAP:
        # Even a stated identifier may tie the first series to a page that groups all of them.
        reasons.append("end dates differ: one record may cover only part of the run")
    if gap is not None and gap > ID_DATE_GAP:
        reasons.append(f"start dates {gap} days apart")

    if id_based:
        if gap is None and not (title or romaji):
            reasons.append("identifier without any corroboration")
        if gap is not None and gap > 31 and not (title or romaji):
            reasons.append("identifier contradicted by date and title")
        if "direct_id" not in how and gap is not None and gap > 31:
            reasons.append(f"shared identifier with dates {gap} days apart")
        confidence = 0.99 if "direct_id" in how else 0.97
        status = REVIEW if reasons else AUTO
        return Link(*ends, SAME, status, 0.6 if reasons else confidence, method, reasons)

    if gap is not None and gap > ID_DATE_GAP:
        return None  # same name, different production (remake, reboot, homonym)
    exact_days = a.start_precision == b.start_precision == "day"
    if gap is None:
        reasons.append("missing start date")
    elif not exact_days:
        reasons.append("start date without day precision")
    elif gap > SAME_DAY_GAP:
        reasons.append(f"start dates {gap} days apart")
    if not title and not romaji:
        reasons.append("title too short to be distinctive")
    if reasons:
        return Link(*ends, SAME, REVIEW, 0.5, method, reasons)
    return Link(*ends, SAME, AUTO, 0.95 if title else 0.92, method, [])


def enforce_one_to_one(links: list[Link]) -> list[Link]:
    """An automatic link must be the only automatic one for both of its records."""
    rank = {"direct_id": 0}
    autos = [l for l in links if l.status == AUTO]
    by_end: dict[tuple[str, str], list[Link]] = defaultdict(list)
    for link in autos:
        by_end[link.a].append(link)
        by_end[link.b].append(link)
    for group in by_end.values():
        if len(group) < 2:
            continue
        best = min(rank.get(m, 1) for l in group for m in l.method.split("+"))
        keep = [l for l in group if min(rank.get(m, 1) for m in l.method.split("+")) == best]
        for link in group:
            if len(keep) == 1 and link is keep[0]:
                continue
            link.status, link.confidence = REVIEW, 0.5
            link.reasons.append("several automatic candidates")
    return links


def fuzzy_candidates(record: Candidate, pool: list[Candidate], limit: int = 5) -> list[tuple[float, Candidate]]:
    """Loose retrieval used only to build the manual reference set, never to merge."""
    scored = []
    for c in pool:
        best = max((fuzz.ratio(x, y) for x in record.titles for y in c.titles), default=0.0)
        if record.romaji and c.romaji:
            best = max(best, max(fuzz.ratio(x, y) for x in record.romaji for y in c.romaji))
        # Homonyms (remakes) tie on title: show the closest premiere first.
        gap = date_gap_days(record.start, c.start) if record.start and c.start else 10**6
        scored.append((best, c, gap))
    scored = [(s, c) for s, c, _ in sorted(scored, key=lambda t: (-round(t[0]), t[2], t[1].id))]
    return scored[:limit]
