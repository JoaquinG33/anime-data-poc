"""Which record of a source describes this season? Rule of PoC 2.1, see docs/poc2_1/CRITERIA.md.

The earlier rules looked for a similar title and then decided. Three of the lost seasons never became candidates: their
records had no title in a language that was read, although they stated their series, their number and their date. Here:

1. candidates come from titles in every language, readings, ids and the *relations* between records;
2. each pair is judged by groups of evidence (text, time, id), counted once per origin, and by its contradictions;
3. a link needs two independent groups, no unexplained contradiction and no rival of the same strength;
4. 'absent' is only said when no free record is compatible. If one is, the answer is a doubt that shows it.

Pure functions: the same records always give the same answers, whatever their order.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from ..matching import formats_compatible
from ..models import BROADCAST, FRANCHISE, SEASON, WORK, SourceRecord
from ..normalize import date_gap_days, kana_to_romaji, romaji_key, title_key
from ..poc2 import identify as idf
from ..poc2.season_coverage import _months
from ..poc2.unify import ONE_EPISODE, QUARTERS
from . import names
from .enrich import UNSTATED
from .estimate import DOUBT, LINK, SEASON_ABSENT, SPANS, WORK_ABSENT

TITLES = ("title_ja", "title_alt", "title_intl", "title_romaji")
SHORT = 3  # shorter names (K, 86) are not proof by themselves
PREFIX = 4  # shortest name that may be the beginning of a longer title
NEAR, FAR = 1, 6  # months: same premiere; a date that contradicts
WEEK = 7  # days between broadcast, streaming and time zones
ONE_SEASON = 14  # months from the first to the last episode of a season shown in two parts
PAUSED = 36  # months: a last season may take years between its parts, and then a person decides
ALIKE = 80  # 0-100: titles written almost the same
SHOWN = 6  # records that a doubt shows
SEASONED = ("tv", "ona", "ova")  # formats that come in seasons
SCHEMES = ("myanimelist", "syobocal")
ORIGIN_OF_ID = {"myanimelist": "mal", "syobocal": "syoboi"}


@dataclass(slots=True)
class Profile:
    id: str
    level: str
    format: str
    title: str
    full: frozenset[str]
    own: dict[str, names.Name]  # full key -> what that title says
    bases: frozenset[str]
    readings: frozenset[str]
    main: names.Name
    orders: frozenset[int]  # numbers of season that titles or relations state
    year_mark: int | None
    first: int | None  # earliest and latest month in which it may have started
    last: int | None
    day: str
    end: int | None
    episodes: int | None
    one_episode: bool
    ids: dict[str, frozenset[str]]
    parents: tuple[str, ...] = ()
    family: frozenset[str] = frozenset()  # names of the series that it belongs to
    origin: dict[str, frozenset[str]] = field(default_factory=dict)
    japanese: bool = True
    cut: bool = False  # shown in parts, and each part has a record of its own


def _span(r: SourceRecord) -> tuple[int | None, int | None, str]:
    start = r.first("start_date")
    quarter = next((a.value for a in r.attributes if a.name == "note_flag" and a.qualifier == "broadcast_quarter"), "")
    if start and len(start.value) >= 7:
        month = _months(start.value)
        return month, month, start.value if start.qualifier == "day" else ""
    if quarter:
        year, name = quarter.split("-")
        month = int(year) * 12 + QUARTERS[name] - 1
        return month, month + 2, ""
    if start:
        return int(start.value[:4]) * 12, int(start.value[:4]) * 12 + 11, ""
    return None, None, ""


def profile(r: SourceRecord, extra: dict | None = None, parents: Iterable[SourceRecord] = ()) -> Profile:
    titles = [v for n in TITLES for v in r.values(n)]
    own = {k: names.parse(t) for t in reversed(titles) if (k := title_key(t))}  # the first title of each key wins
    main = own.get(title_key(titles[0])) if titles else None
    main = main or names.Name("")
    stated = {int(x["ordinal"]) for x in (extra or {}).get("series", []) if x["ordinal"].isdigit()} if r.level == SEASON else set()
    written = {n.season for n in own.values() if n.season} if r.level == SEASON else {main.season} - {None}
    first, last, day = _span(r)
    ids = defaultdict(set)
    for a in r.attributes:
        if a.name == "external_id":
            ids[a.qualifier].add(a.value)
    year = idf._YEAR.search(idf.folded(titles[0])) if titles else None
    eps, end = r.first("episode_count"), r.first("end_date")
    latin = {romaji_key(t) for t in titles if t.isascii()}
    kana = {romaji_key(kana_to_romaji(v).replace(" ", "")) for v in r.values("title_kana")}
    family = {k for p in parents for n in TITLES for v in p.values(n) if (k := names.parse(v).base)}
    return Profile(
        r.source_id, r.level, r.format, titles[0] if titles else "", frozenset(own), own,
        frozenset(n.base for n in own.values() if len(n.base) >= 2), frozenset(x for x in latin | kana if len(x) >= 5), main,
        frozenset(stated | written), int(re.search(r"[0-9]{4}", year[0])[0]) if year else None, first, last, day,
        _months(end.value) if end else None, int(eps.value) if eps else None, bool(titles and ONE_EPISODE.search(titles[0])),
        {k: frozenset(v) for k, v in ids.items()}, tuple(sorted(p.source_id for p in parents)), frozenset(family),
        {k: frozenset(v) for k, v in (extra or {}).get("origin", {}).items()}, bool(r.values("title_ja")))


def gap(a: Profile, b: Profile) -> int | None:
    if a.first is None or b.first is None:
        return None
    return max(0, a.first - b.last, b.first - a.last)


# --- The records that may answer --------------------------------------------------------------------

class Targets:
    """One source, with its families: which records are a whole series and which are its seasons."""

    def __init__(self, records: dict[str, SourceRecord], extra: dict[str, dict] | None = None,
                 queries: Iterable[Profile] = ()) -> None:
        extra = extra or {}
        records = {k: r for k, r in sorted(records.items()) if r.level not in (BROADCAST, FRANCHISE)}
        parents: dict[str, set[str]] = defaultdict(set)
        for sid, r in records.items():
            found = {a.value for a in r.attributes if a.name == "relation" and a.qualifier == "part_of_series"}
            found |= {x["id"] for x in extra.get(sid, {}).get("series", []) + (extra.get(sid, {}).get("whole", []) if r.level == SEASON else [])}
            parents[sid] |= {p for p in found if p in records and p != sid}
            for part in extra.get(sid, {}).get("parts", []):  # the same relation, stated from the other end
                if part["id"] in records and records[part["id"]].level == SEASON and part["id"] != sid:
                    parents[part["id"]].add(sid)
        self.children: dict[str, list[str]] = defaultdict(list)
        for sid, above in parents.items():
            for p in above:
                self.children[p].append(sid)
        self.items = {sid: profile(r, extra.get(sid), [records[p] for p in sorted(parents[sid])]) for sid, r in records.items()}
        for sid, above in parents.items():  # number given by the series and not by the season
            for p in above:
                for part in extra.get(p, {}).get("parts", []):
                    if part["id"] == sid and part["ordinal"].isdigit() and not self.items[sid].orders:
                        self.items[sid].orders = frozenset({int(part["ordinal"])})
        self.near = {sid: [x for x in extra.get(sid, {}).get("before", []) + extra.get(sid, {}).get("after", []) if x in records]
                     for sid in records}
        self.series = self._series(records, queries)
        self.by_full, self.by_name, self.by_reading, self.by_id = (defaultdict(set) for _ in range(4))
        self.by_month: dict[int, set[str]] = defaultdict(set)
        for sid, t in self.items.items():
            for key in t.full:
                self.by_full[key].add(sid)
            for key in t.bases | t.family:
                self.by_name[key].add(sid)
            for key in t.readings:
                self.by_reading[key].add(sid)
            for scheme in SCHEMES:
                for value in t.ids.get(scheme, ()):
                    self.by_id[scheme, value].add(sid)
            if t.first is not None and t.last - t.first <= 2:
                for month in range(t.first, t.last + 1):
                    self.by_month[month].add(sid)

    def _series(self, records: dict[str, SourceRecord], queries: Iterable[Profile]) -> set[str]:
        out = {sid for sid, below in self.children.items() if any(records[x].level == SEASON for x in below)}
        named: dict[tuple[str, str], dict[tuple, int]] = defaultdict(dict)  # seasons, and not the parts of one season
        for q in queries:
            for scheme in SCHEMES if q.format in SEASONED else ():
                for value in q.ids.get(scheme, ()):
                    named[scheme, value][q.main.base, q.main.season or 1] = q.first or 0
        for sid, r in records.items():
            count = r.first("season_count")
            works: dict[tuple, int] = {}
            for scheme in SCHEMES:
                for value in self.items[sid].ids.get(scheme, ()):
                    works |= named.get((scheme, value), {})
            if count and int(count.value) > 1 or len(works) > 1 and r.format in SEASONED and max(works.values()) - min(works.values()) > NEAR:
                out.add(sid)
        return {sid for sid in out if self.items[sid].level != SEASON}

    def relatives(self, sid: str) -> set[str]:
        """Seasons of the same series, and the records stated as the next or the previous one."""
        t = self.items[sid]
        return {x for p in (*t.parents, sid) for x in self.children.get(p, ())} | set(self.near[sid])


# --- One pair -----------------------------------------------------------------------------------------

FULL, BASE, READING, SUBTITLE, LONGER, NOTHING = "full", "base", "reading", "subtitle", "longer", ""
LONGER_RECORD = "the record is much longer"


@dataclass(slots=True)
class Pair:
    q: str
    t: str
    relation: str
    groups: set[str] = field(default_factory=set)  # independent ones only
    text: str = ""  # full, ordered, named
    exact_day: bool = False
    months: int | None = None
    same_length: bool = False
    own_name: bool = False  # the title that they share is not the one of the series
    against: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    independence: str = ""
    status: str = ""

    @property
    def strength(self) -> tuple:
        return (len(self.groups), self.text == "full", self.text == "ordered", self.exact_day, self.same_length,
                self.relation in (FULL, BASE))


def relation(q: Profile, t: Profile) -> tuple[str, str]:
    """How both names are related, and the text that the query adds to the name of the record."""
    if q.full & t.full:
        return FULL, ""
    known = t.bases | t.family
    if q.bases & known:
        return BASE, ""
    if q.readings & t.readings:
        return READING, ""
    best, short = "", names.heads(q.title)
    for key in known:
        if (len(key) >= PREFIX or key in short) and len(key) > len(best) and title_key(q.title).startswith(key):
            best = key
    if best:
        return SUBTITLE, idf.rest_after(q.title, best) or ""
    if len(q.main.base) >= PREFIX and any(k.startswith(q.main.base) for k in t.full):
        return LONGER, ""
    return NOTHING, ""


def _independent(q: Profile, t: Profile, groups: set[str], schemes: set[str]) -> tuple[set[str], str]:
    """Date and id count as one when both come from the same place. Most values of Wikidata do not say where they come
    from: then their independence is an assumption, and the link carries that mark."""
    dates = t.origin.get("start_date", frozenset({UNSTATED}))
    if {"time", "id"} <= groups and len(same := {ORIGIN_OF_ID[s] for s in schemes}) == 1 and dates <= same:
        return groups - {"time"}, "shared"
    used = ([dates] if "time" in groups else []) + ([t.origin.get(s, frozenset({UNSTATED})) for s in schemes] if "id" in groups else [])
    return groups, UNSTATED if any(UNSTATED in x for x in used) else "stated"


def compare(q: Profile, t: Profile, targets: Targets, used_ids: Counter) -> Pair:
    kind, rest = relation(q, t)
    p = Pair(q.id, t.id, kind, months=gap(q, t))
    shared = {s for s in SCHEMES if q.ids.get(s, frozenset()) & t.ids.get(s, frozenset())}
    unique = {s for s in shared if any(used_ids[s, v] == 1 and len(targets.by_id[s, v]) == 1 for v in q.ids[s] & t.ids[s])}

    # Order. A title without a number usually is the first season, but nobody says so.
    # A title of its own ('X さん☆ハイ!') says nothing: only the bare name of the series suggests the first one.
    explicit = q.main.season if not q.full & t.family or q.main.season in t.orders else None  # the series itself is called 'X act II'
    shared_names = (q.full | q.bases) & (t.full | t.bases | t.family)
    p.own_name = own_name = bool(shared_names & t.full) and bool(t.family) and not shared_names & t.family
    bare = kind in (FULL, BASE, READING) and not own_name
    asked = explicit or (1 if bare else None)
    given = t.orders or (frozenset({1}) if t.level == WORK and kind in (FULL, BASE, READING) else frozenset())
    ordered = bool(asked and asked in given and len(given) == 1 and (explicit or t.orders))
    if asked and given and asked not in given and not (kind == FULL and own_name):  # 'X act II' may be the first season of X act II
        p.against.append("order" if explicit or not t.orders else "order_implied")
    crowd = max((len({x for x in targets.by_full[k] if targets.items[x].level == t.level} & (targets.relatives(t.id) | {t.id}))
                 for k in q.full & t.full), default=0)
    if kind == FULL and crowd <= 1 and max(map(len, q.full & t.full)) >= SHORT:
        p.text = "full"
    elif kind in (BASE, READING, FULL) and (ordered or own_name and not explicit):
        p.text = "ordered"
    elif kind:
        p.text = "named"
    if p.text in ("full", "ordered") and "order" not in p.against:
        p.groups.add("text")

    if p.months is not None:
        p.exact_day = bool(q.day and t.day and date_gap_days(q.day, t.day) <= WEEK)
        narrow = q.last - q.first <= 2 and t.last - t.first <= 2
        if p.months <= NEAR and narrow:
            p.groups.add("time")
        elif p.months == 0 and p.text == "full" and q.format == t.format:
            p.groups.add("time")  # the year is all that one of them knows, and nobody else has that title
            p.notes.append("only the year is known")
        elif p.months > FAR:
            p.against.append("time")
        else:
            p.notes.append("premieres some months apart" if narrow else "only the year is known")
    else:
        p.notes.append("no date")
    if unique:
        p.groups.add("id")
    elif shared:
        p.notes.append("id used by several records")
    elif any(q.ids.get(s) and t.ids.get(s) for s in SCHEMES):
        p.against.append("id")

    if q.episodes and t.episodes:
        p.same_length = q.episodes == t.episodes
        if q.episodes < t.episodes * 2 / 3:
            p.notes.append(LONGER_RECORD)
        elif q.episodes * 2 / 3 > t.episodes and q.episodes - t.episodes > 6:
            p.notes.append("the record is much shorter")
            if t.level == SEASON:
                p.against.append("scope")
    if t.main.half and t.main.half != (q.main.half or 1):
        p.against.append("scope")
    one_off = q.format == "tv" and t.format == "special" and p.text == "full"  # Annict files TV specials as TV
    if not formats_compatible(q.format, t.format) and not one_off:
        p.against.append("format")
    side = idf.marks(rest).side if kind == SUBTITLE else q.main.side != t.main.side and t.japanese and kind != FULL
    if side and not unique:
        p.against.append("side_work")
    if q.year_mark and t.first is not None and abs(q.year_mark - t.first // 12) > 1:
        p.against.append("version")
    if q.one_episode != t.one_episode:
        p.against.append("single_episode")
    p.groups, p.independence = _independent(q, t, p.groups, unique)
    return p


def _wrong_date(p: Pair, targets: Targets) -> bool:
    """The record repeats the premiere of a sister with another number: one of both dates is an error of the source."""
    t = targets.items[p.t]
    return any(s != t.id and (o := targets.items[s]).orders and t.orders and not o.orders & t.orders
               and o.first is not None and o.first == t.first and o.day == t.day for s in targets.relatives(t.id))


OK, HALF, MAYBE, NO = "ok", "half", "maybe", "no"


def status(p: Pair, q: Profile, targets: Targets) -> str:
    """ok: enough to link. half: a part of what the record covers. maybe: a person has to look. no: not this one."""
    t, against = targets.items[p.t], set(p.against)
    if t.id in targets.series:  # some series carry the date and the episodes of their first season
        return MAYBE if {"text", "time"} <= p.groups and p.same_length and "format" not in against else NO
    much_longer = LONGER_RECORD in p.notes
    after = (t.first is not None and q.first is not None and t.first < q.first and "time" not in p.groups)
    named = p.relation in (FULL, BASE, READING)
    if "format" in against or "single_episode" in against or "version" in against or "side_work" in against:
        # The same name and month under another type of video: the sources do not classify alike.
        same_name = named and "time" in p.groups and not {"version", "single_episode"} & against
        return MAYBE if "id" in p.groups or same_name else NO
    if after and named and not {"order", "scope"} & against and (q.main.half or 1) > 1 and q.first - t.first <= PAUSED:
        if q.first - t.first > ONE_SEASON:
            return MAYBE
        if t.end is not None and q.first <= t.end:  # it was still on air
            p.groups.add("time")
        return HALF if len(p.groups) >= 2 and ("time" in p.groups or much_longer) else MAYBE
    # Perhaps one more part, under a subtitle or a numbering of its own: 'X Stone Ocean 3' is not the third season of X.
    if after and p.relation and "scope" not in against and ("order" not in against or p.own_name):
        if much_longer and q.first - t.first <= ONE_SEASON or p.relation == SUBTITLE and (q.main.half or 1) > 1 and q.first - t.first <= PAUSED:
            return MAYBE
    if "time" in against:
        if {"text", "id"} <= p.groups and p.same_length and _wrong_date(p, targets):
            p.notes.append("the date of the record is that of another season")
            return OK
        # A free season with exactly this title: the sources do write wrong dates, and they are not always seen from inside.
        if "id" in p.groups or p.relation == FULL and t.level == SEASON:
            return MAYBE
        # The same name long after is another season or another version, unless a number above one says otherwise.
        return MAYBE if p.text == "ordered" and (q.main.season or 1) > 1 and "order" not in against else NO
    if "order" in against:
        return MAYBE if {"time", "id"} & p.groups or p.own_name and t.first is None else NO
    if "id" in against:
        return MAYBE if p.groups else NO
    if "order_implied" in against:
        return OK if {"time", "id"} <= p.groups else MAYBE if {"time", "id"} & p.groups else NO
    if "scope" in against:
        return MAYBE if p.groups else NO
    if len(p.groups) >= 2:
        if much_longer:
            return HALF
        counted_apart = p.relation == BASE and p.own_name and q.main.season and q.main.season not in t.orders  # 'X Stone Ocean 1'
        if (q.cut or counted_apart) and not (q.episodes and t.episodes and abs(q.episodes - t.episodes) <= 1) and not t.main.half:
            p.notes.append("the record does not say whether it covers the other part")
            return MAYBE
        return OK
    if p.groups:
        return MAYBE
    if p.text == "named" and t.level == SEASON and (p.months is None or "only the year is known" in p.notes):
        return MAYBE  # a season of this series that does not say enough: neither its number nor its month agree or disagree
    return NO


# --- All of them ----------------------------------------------------------------------------------------

@dataclass(slots=True)
class Answer:
    kind: str
    record: str = ""
    work: str = ""
    candidates: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()
    independence: str = ""
    evident: bool = False
    notes: tuple[str, ...] = ()


def _candidates(q: Profile, targets: Targets) -> set[str]:
    found: set[str] = set()
    for scheme in SCHEMES:
        for value in q.ids.get(scheme, ()):
            found |= targets.by_id.get((scheme, value), set())
    for key in q.full:
        found |= targets.by_full.get(key, set())
    for key in q.bases:
        found |= targets.by_name.get(key, set())
    for key in q.readings:
        found |= targets.by_reading.get(key, set())
    title = title_key(q.title)
    for head in (*(title[:size] for size in range(PREFIX, len(title))), *names.heads(q.title)):
        found |= targets.by_name.get(head, set())
    for sid in list(found):  # a season without a readable title is reached through its family
        found |= targets.relatives(sid)
    return found


def _alike(q: Profile, t: Profile) -> bool:
    """Nearly the same writing, in any language, or the same sound."""
    known = t.full | t.bases | t.family
    return (any(min(len(a), len(b)) >= 5 and (a in b or b in a or fuzz.ratio(a, b, score_cutoff=ALIKE)) for a in q.full | q.bases for b in known)
            or any(fuzz.ratio(a, b, score_cutoff=ALIKE) for a in q.readings for b in t.readings))


def resolve(queries: dict[str, SourceRecord], records: dict[str, SourceRecord], extra: dict[str, dict] | None = None) -> dict[str, Answer]:
    """One answer per query. All the queries are needed at once: a record taken by one season is not free for another."""
    asked = {k: profile(r) for k, r in sorted(queries.items())}
    sisters: dict[str, list[Profile]] = defaultdict(list)
    for q in asked.values():
        sisters[q.main.base].append(q)
    for q in asked.values():
        q.cut = (q.main.half or 0) > 1 or any((x.main.half or 0) > 1 and _same_season(q, x) for x in sisters[q.main.base])
    targets = Targets(records, extra, asked.values())
    used_ids = Counter((s, v) for q in asked.values() for s in SCHEMES for v in q.ids.get(s, ()))
    pairs: dict[str, list[Pair]] = {}
    for qid, q in asked.items():
        pairs[qid] = [compare(q, targets.items[t], targets, used_ids) for t in sorted(_candidates(q, targets))]
        for p in pairs[qid]:
            p.status = status(p, q, targets)

            if p.status == HALF and _whole_series(p, q, sisters[q.main.base], targets):
                p.status = NO
                targets.series.add(p.t)

    # The strongest first, and never a coin toss: equals are a doubt for everybody.
    best_of: dict[str, list[Pair]] = defaultdict(list)
    for found in pairs.values():
        for p in found:
            if p.status == OK:
                best_of[p.t].append(p)
    chosen: dict[str, Pair] = {}
    for qid, found in pairs.items():
        good = sorted((p for p in found if p.status == OK), key=lambda p: p.strength, reverse=True)
        if not good:
            continue
        top = good[0]
        rivals = sorted((p for p in best_of[top.t] if p.q != qid), key=lambda p: p.strength, reverse=True)
        if len(good) > 1 and good[1].strength == top.strength or rivals and rivals[0].strength >= top.strength:
            continue
        chosen[qid] = top
    taken = {p.t for p in chosen.values()}

    out = {}
    for qid, q in asked.items():
        found = pairs[qid]
        if p := chosen.get(qid):
            out[qid] = Answer(LINK, p.t, "", (p.t,), tuple(sorted(p.groups)), p.independence,
                              len(p.groups) == 3 and not p.against and not p.notes, tuple(p.notes))
            continue
        halves = sorted((p for p in found if p.status == HALF), key=lambda p: p.strength, reverse=True)
        if halves and (len(halves) == 1 or halves[0].strength > halves[1].strength) and _halves_add_up(halves[0], q, sisters[q.main.base], targets):
            p = halves[0]
            out[qid] = Answer(SPANS, p.t, "", (p.t,), tuple(sorted(p.groups)), p.independence, False, tuple(p.notes))
            continue
        # A record taken by the first part may cover this one too.
        maybe = [p for p in found if p.status == OK or p.status in (MAYBE, HALF) and (p.t not in taken or "id" in p.groups or q.cut
                                                                                    or p.own_name and q.main.season)]
        if not maybe and q.first is not None and q.last - q.first <= 2:  # last look before saying that nothing exists
            around = set().union(*(targets.by_month.get(m, set()) for m in range(q.first - NEAR, q.last + NEAR + 1)))
            maybe = [Pair(qid, t, "alike", notes=["nearly the same title"]) for t in sorted(around - taken - targets.series)
                     if formats_compatible(q.format, targets.items[t].format) and _alike(q, targets.items[t])
                     and not any(p.t == t and p.status == NO and p.relation for p in found)]
        if not maybe:  # 'BRAND own title', where the source only writes the title
            own = set().union(*(targets.by_full.get(k, set()) for k in names.tails(q.title)))
            maybe = [Pair(qid, t, "tail", notes=["the end of the title"]) for t in sorted(own - taken - targets.series)
                     if (g := gap(q, targets.items[t])) is None or g <= NEAR]
        if maybe:
            maybe.sort(key=lambda p: (tuple(-int(x) for x in p.strength), p.t))
            out[qid] = Answer(DOUBT, "", "", tuple(dict.fromkeys(p.t for p in maybe))[:SHOWN], tuple(sorted(maybe[0].groups)),
                              maybe[0].independence, False, tuple(maybe[0].against + maybe[0].notes))
            continue
        out[qid] = _absent(q, found, targets)
    return out


def _same_season(a: Profile, b: Profile) -> bool:
    """Two parts of one season: same number, and no more than a year from one to the other."""
    return ((a.main.season or 1) == (b.main.season or 1) and a.first is not None and b.first is not None
            and 0 < abs(a.first - b.first) <= ONE_SEASON)


def _adds_up(q: Profile, x: Profile, t: Profile) -> bool:
    return bool(q.episodes and x.episodes and t.episodes and abs(q.episodes + x.episodes - t.episodes) <= 1)


def _halves_add_up(p: Pair, q: Profile, sisters: list[Profile], targets: Targets) -> bool:
    """The record covers this part and a sister of it: their episodes add up to its own, or its end reaches this one."""
    t = targets.items[p.t]
    if None not in (t.first, t.end, q.first) and t.first < q.first <= t.end and t.end - t.first <= ONE_SEASON:
        return True
    return any(x.id != q.id and _same_season(q, x) and _adds_up(q, x, t) for x in sisters)


def _whole_series(p: Pair, q: Profile, sisters: list[Profile], targets: Targets) -> bool:
    """The episodes of two *seasons* add up to those of the record: it describes the series, and so none of them."""
    t = targets.items[p.t]
    return t.level == WORK and any((x.main.season or 1) != (q.main.season or 1) and _adds_up(q, x, t) for x in sisters)


def _absent(q: Profile, found: list[Pair], targets: Targets) -> Answer:
    """No record of the season. The work is only named when the name is the same, or a recent series that got a subtitle."""
    def recent(t: Profile) -> bool:
        return t.first is not None and q.first is not None and 0 <= q.first - (t.end or t.first) <= idf.MAX_PAUSE

    works = []
    for p in found:
        t = targets.items[p.t]
        if {"format", "side_work", "version"} & set(p.against) or t.first is not None and q.first is not None and t.first > q.last + NEAR:
            continue
        if p.relation in (FULL, BASE, READING) and (len(q.main.base) >= SHORT or q.full & t.full) or p.relation == SUBTITLE and recent(t) or "id" in p.groups:
            whole = [x for x in t.parents if x in targets.series]
            works.append((p.relation == SUBTITLE, t.id not in targets.series and not whole, -(t.first or 0), whole[0] if whole else t.id))
    if works:
        return Answer(SEASON_ABSENT, work=min(works)[3])
    return Answer(WORK_ABSENT)
