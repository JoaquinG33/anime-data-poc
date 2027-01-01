"""X3: experimental catalogue made of MADB, Wikidata and Annict. A data product to be judged, not the final base.

The unit is the season (or the film, OVA...). A record that covers several seasons is never merged with one of
them: it becomes the *series* that groups them. That is the lesson of the first PoC, where one page for a whole
run was the origin of nearly every wrong merge.

Pure functions: the same records and the same registry of ids always give the same catalogue.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from rapidfuzz import fuzz

from ..catalog import Records, link_all
from ..matching import AUTO, REVIEW, SAME, formats_compatible
from ..models import BROADCAST, FRANCHISE, SEASON, Attribute, SourceRecord
from ..normalize import date_gap_days, kana_to_romaji, romaji_key, title_key
from . import identify as idf
from .references import IdMap, Listing
from .season_coverage import SeasonIndex, _months, base_title

Node = tuple[str, str]  # provider, source id
PART = "part_of"
KEPT = "kept"  # joined in the last catalogue; the sources no longer agree and a person has to say
QUARTERS = {"winter": 1, "spring": 4, "summer": 7, "autumn": 10}
NEAR, SAME_RUN = 1, 14  # months: same premiere; longest single season shown with a pause
ID_GAP = 6  # months that a stated id may bridge: early streaming, festival showing
ONE_EPISODE = re.compile(r"第\s*\d+\s*話")  # a page for one episode, such as its early screening
SHORT, LONG = 3, 5  # letters: shorter titles need the exact day; long ones may do without a date when nobody else uses them


@dataclass(slots=True)
class View:
    """What the linking rules look at."""

    node: Node
    level: str
    format: str
    one_episode: bool
    titles: frozenset[str]
    readings: frozenset[str]
    marks: idf.Marks
    first: int | None  # earliest and latest month in which it may have started
    last: int | None
    day: str  # exact premiere, or empty
    end: int | None
    seasons: int | None
    episodes: int | None
    ids: dict[str, frozenset[str]]
    base: frozenset[str] = frozenset()  # titles without numbering, to know whether the name is used once


def view(r: SourceRecord) -> View:
    start, end, seasons, episodes = (r.first(n) for n in ("start_date", "end_date", "season_count", "episode_count"))
    first = last = None
    quarter = next((a.value for a in r.attributes if a.name == "note_flag" and a.qualifier == "broadcast_quarter"), "")
    if start and len(start.value) >= 7:
        first = last = _months(start.value)
    elif quarter:
        year, name = quarter.split("-")
        first = int(year) * 12 + QUARTERS[name] - 1
        last = first + 2
    elif start:
        first = int(start.value[:4]) * 12
        last = first + 11
    ids = defaultdict(set)
    for a in r.attributes:
        if a.name == "external_id":
            ids[a.qualifier].add(a.value)
    main = [idf.folded(t) for t in r.values("title_ja") or r.values("title_alt") or r.values("title_intl")]
    number = next((m for t in main if (m := idf.marks(t[len(base_title(t)):] if base_title(t) != t else "")).season), None)
    whole = idf.marks(main[0]) if main else idf.Marks(None, None, False)
    return View(
        (r.provider, r.source_id), r.level, r.format, bool(main and ONE_EPISODE.search(main[0])),
        frozenset(title_key(v) for n in ("title_ja", "title_alt", "title_intl", "title_romaji") for v in r.values(n)) - {""},
        frozenset(romaji_key(kana_to_romaji(v).replace(" ", "")) for v in r.values("title_kana")) - {""},
        idf.Marks(number.season if number else None, whole.half, whole.side), first, last,
        start.value if start and start.qualifier == "day" else "", _months(end.value) if end else None,
        int(seasons.value) if seasons else None, int(episodes.value) if episodes else None,
        {k: frozenset(v) for k, v in ids.items()}, frozenset(title_key(base_title(t)) for t in main))


def gap(a: View, b: View) -> int | None:
    """Fewest months between both premieres, or None when one is unknown."""
    if a.first is None or b.first is None:
        return None
    return max(0, a.first - b.last, b.first - a.last)


@dataclass(slots=True)
class Tie:
    a: Node
    b: Node
    relation: str  # same_as, or part_of: a is one season of b
    status: str
    method: str
    reasons: list[str] = field(default_factory=list)


# --- Which records cover several seasons? -----------------------------------------------------------

def series_records(records: Records, views: dict[Node, View], annict: Iterable[View]) -> dict[Node, str]:
    """Wikidata items that stand for a whole series, with the evidence."""
    out: dict[Node, str] = {}
    for r in records.get("wikidata", {}).values():
        if r.level == SEASON:
            for a in r.attributes:
                parent = ("wikidata", a.value)
                if a.name == "relation" and a.qualifier == "part_of_series" and parent in views and views[parent].level not in (SEASON, FRANCHISE):
                    out.setdefault(parent, "has season items")
    claimed: dict[Node, set[Node]] = defaultdict(set)
    by_id = _by_id(v for v in views.values() if v.node[0] == "wikidata")
    for v in annict:
        for key in _id_keys(v):
            for w in by_id.get(key, ()):
                claimed[w.node].add(v.node)
    for node, v in views.items():
        if node[0] != "wikidata" or v.level in (SEASON, FRANCHISE) or v.format not in ("tv", "ona", "unknown"):
            continue
        if (v.seasons or 1) > 1:
            out.setdefault(node, "states several seasons")
        elif len(claimed[node]) > 1:
            out.setdefault(node, "its ids name several works of another source")
    return out


def _id_keys(v: View) -> Iterator[tuple[str, str]]:
    for scheme in ("myanimelist", "syobocal"):
        for value in v.ids.get(scheme, ()):
            yield scheme, value


def _by_id(views: Iterable[View]) -> dict[tuple[str, str], list[View]]:
    index = defaultdict(list)
    for v in views:
        for key in _id_keys(v):
            index[key].append(v)
    return index


# --- Links of Annict ---------------------------------------------------------------------------------

def judge(a: View, b: View, by_id: bool, by_title: bool, by_reading: bool, b_is_series: bool, alone: bool = False) -> Tie | None:
    """``a`` from Annict against ``b`` from Wikidata or MADB. ``alone``: no other record of either uses that name."""
    months, method = gap(a, b), "+".join(n for n, on in (("id", by_id), ("title", by_title), ("reading", by_reading)) if on)
    clash = any(a.ids.get(s) and b.ids.get(s) and not a.ids[s] & b.ids[s] for s in ("myanimelist", "syobocal"))
    if b_is_series:
        inside = (months is not None and a.last >= b.first - ID_GAP and (b.end is None or a.first <= b.end + NEAR))
        if by_id or (by_title and inside and a.format in ("tv", "ona")):
            return Tie(a.node, b.node, PART, AUTO if by_id or inside else REVIEW, method)
        return None
    reasons = []
    # Annict has no type for TV specials and films: it files them as TV.
    one_off = a.format == "tv" and (b.format == "special" and by_title or b.format == "movie" and by_title and by_id)
    if not formats_compatible(a.format, b.format) and not one_off:
        reasons.append(f"format {a.format}/{b.format}")
    if (a.marks.season or 1) != (b.marks.season or 1) and not by_id:
        reasons.append("different season number")
    if a.marks.side != b.marks.side and not by_id:
        reasons.append("only one is a side work")
    if (a.marks.half or 1) != (b.marks.half or 1) and b.node[0] != "wikidata":
        reasons.append("only one is a second half")
    if clash and not by_id:
        reasons.append("their external ids name different works")
    if a.one_episode != b.one_episode:
        reasons.append("only one is a single episode")
    # Annict cuts some seasons in two halves. Not asked to MADB, which often counts the short stories inside each episode.
    if b.node[0] == "wikidata" and a.episodes and b.episodes and a.episodes < b.episodes * 2 / 3:
        reasons.append("the other one is much longer")
    if by_id:
        if months is None and not (by_title or by_reading):
            reasons.append("id without date or title")
        elif months is not None and months > ID_GAP:
            reasons.append("id contradicted by the date")
        elif months is not None and months > NEAR and not (by_title or by_reading):
            reasons.append("id with another title and month")
        if (a.marks.half or 1) > 1 and months is not None and months > NEAR:
            reasons.append("second half against the whole season")
    else:
        if months is not None and months > 12:
            return None  # same name, another production
        if months is None:
            if not (alone and by_title and a.format == b.format):
                reasons.append("missing date")
        elif months > NEAR:
            reasons.append("premieres months apart")
        elif a.last - a.first > 2 or b.last - b.first > 2:
            if not (months == 0 and alone and by_title and a.format == b.format):
                reasons.append("only the year is known")
        shared = a.titles & b.titles
        if by_title and not by_reading and max(map(len, shared)) < SHORT and not (a.day and a.day == b.day):
            reasons.append("short title without the same day")
        if not by_title and by_reading and (months != 0 or a.format != b.format):
            reasons.append("only the reading agrees")
    return Tie(a.node, b.node, SAME, REVIEW if reasons else AUTO, method, reasons)


def annict_ties(annict: list[View], others: list[View], series: dict[Node, str]) -> list[Tie]:
    ids, titles, readings = _by_id(others), defaultdict(list), defaultdict(list)
    for v in others:
        for t in v.titles:
            titles[t].append(v)
        for t in v.readings:
            readings[t].append(v)
    used = Counter((v.node[0], t) for v in (*annict, *others) for t in v.base)

    def alone(a: View, b: View) -> bool:
        return any(len(t) >= LONG and all(used[v.node[0], t] == 1 for v in (a, b)) for t in a.base & b.base)

    out = []
    for a in annict:
        found: dict[Node, tuple[View, set[str]]] = {}
        for how, hits in (("id", (v for k in _id_keys(a) for v in ids.get(k, ()))),
                          ("title", (v for t in a.titles for v in titles.get(t, ()))),
                          ("reading", (v for t in a.readings if len(t) >= LONG for v in readings.get(t, ())))):
            for v in hits:
                found.setdefault(v.node, (v, set()))[1].add(how)
        for v, how in found.values():
            if v.level != FRANCHISE and (tie := judge(a, v, "id" in how, "title" in how, "reading" in how, v.node in series,
                                                             alone(a, v))):
                out.append(tie)
    return _only_one(sorted(out, key=lambda t: (t.a, t.b)))  # sets have another order in every run


def _strength(t: Tie) -> int:
    return 2 * ("id" in t.method) + ("title" in t.method)


def _only_one(ties: list[Tie]) -> list[Tie]:
    """An automatic identity must be the best one for both records; equals go to review."""
    ends = defaultdict(list)
    for t in ties:
        if t.status == AUTO and t.relation == SAME:
            ends[t.a, t.b[0]].append(t)
            ends[t.b, t.a[0]].append(t)
    for group in ends.values():
        if len(group) > 1:
            best = max(map(_strength, group))
            keep = [t for t in group if _strength(t) == best]
            for t in group:
                if len(keep) > 1 or t is not keep[0]:
                    t.status = REVIEW
                    t.reasons.append("several candidates")
    return ties


# --- Units, series and ids ----------------------------------------------------------------------------

class Groups:
    """Union-find that remembers its members."""

    def __init__(self, nodes: Iterable) -> None:
        self.parent = {n: n for n in nodes}
        self.members = {n: [n] for n in self.parent}

    def find(self, n):
        while self.parent[n] != n:
            self.parent[n] = self.parent[self.parent[n]]
            n = self.parent[n]
        return n

    def join(self, a, b) -> None:
        a, b = self.find(a), self.find(b)
        if a != b:
            self.parent[b] = a
            self.members[a] += self.members.pop(b)

    def all(self) -> list[list]:
        return sorted(sorted(m) for m in self.members.values())


ANCHOR = {"wikidata": 0, "madb": 1, "annict": 2}  # open licences first: the id survives without the other sources


def new_id(prefix: str, nodes: Iterable[Node]) -> str:
    anchor = min(nodes, key=lambda n: (ANCHOR[n[0]], n[1]))
    return prefix + hashlib.sha256(f"{anchor[0]}:{anchor[1]}".encode()).hexdigest()[:12]


@dataclass(slots=True)
class Registry:
    """Memory of the ids already given. Without it a catalogue can be rebuilt, but not updated."""

    owner: dict[Node, str] = field(default_factory=dict)  # source record -> entity
    redirects: dict[str, str] = field(default_factory=dict)  # retired id -> current one, or '' when nothing is left


def assign_ids(units: list[list[Node]], registry: Registry, prefix: str = "u_",
               moved: dict[Node, Node] | None = None) -> tuple[list[str], Registry]:
    """Keep every id that can be kept; retire the rest with a destination.

    ``moved``: records that their source merged into another one. Whoever held the old record goes where the new one is.
    """
    claims: dict[str, list[tuple]] = defaultdict(list)
    came = defaultdict(list)
    for old, new in (moved or {}).items():
        came[new].append(old)
    for i, nodes in enumerate(units):
        for n in (x for n in nodes for x in (n, *came.get(n, ()))):
            if old := registry.owner.get(n):
                claims[old].append((ANCHOR[n[0]], n[1], i))
    owned: dict[int, list[str]] = defaultdict(list)
    for old, wanted in claims.items():  # after a split, the id follows the record of the strongest source
        owned[min(wanted)[2]].append(old)
    ids, redirects = [], dict(registry.redirects)
    used = set(claims) | set(registry.redirects)
    for i, nodes in enumerate(units):
        if owned[i]:
            keep = min(owned[i], key=lambda o: min(claims[o]))
            redirects |= {o: keep for o in owned[i] if o != keep}
        else:
            keep, n = new_id(prefix, nodes), 0
            while keep in used:  # the anchor left this entity for another one: its old id is not free
                n += 1
                keep = new_id(prefix, nodes) + f"_{n}"
        used.add(keep)
        ids.append(keep)
    current = set(ids)
    for old in set(registry.owner.values()) - current:
        redirects.setdefault(old, "")

    def final(old: str) -> str:
        while old and old not in current:
            old = redirects.get(old, "")
        return old

    redirects = {old: final(new) for old, new in redirects.items() if old not in current}
    return ids, Registry({n: ids[i] for i, nodes in enumerate(units) for n in nodes}, redirects)


# --- Chosen values -------------------------------------------------------------------------------------

@dataclass(slots=True)
class Fact:
    attribute: Attribute
    node: Node
    selected: bool


SINGLE = ("title_ja", "start_date", "end_date", "format", "episode_count")
PRIORITY = {  # first the source that agrees most with the independent list, see docs/poc2/EXTENSION.md
    "title_ja": ("annict", "wikidata", "madb"),
    "start_date": ("madb", "wikidata", "annict"),
    "end_date": ("wikidata", "madb"),
    "format": ("annict", "wikidata", "madb"),
    "episode_count": ("wikidata", "annict", "madb"),
}
PRECISION = {"day": 0, "month": 1, "year": 2}


def choose(nodes: list[Node], records: Records) -> list[Fact]:
    """All the values, with one selected per single field: two sources that agree beat one; then the priority."""
    facts = [Fact(a, n, a.name not in SINGLE) for n in nodes for a in records[n[0]][n[1]].attributes]
    for name in SINGLE:
        options = [f for f in facts if f.attribute.name == name]
        if not options:
            continue
        if name == "format" and any(f.attribute.value == "special" for f in options):  # Annict files specials as TV
            options = [f for f in options if (f.node[0], f.attribute.value) != ("annict", "tv")]
        same = (lambda v: title_key(v)) if name == "title_ja" else (lambda v: v)
        votes = Counter(value for value, _ in {(same(f.attribute.value), f.node[0]) for f in options})
        order = PRIORITY[name]
        best = min(options, key=lambda f: (PRECISION.get(f.attribute.qualifier or "", 3) if name.endswith("date") else 0,
                                           -votes[same(f.attribute.value)], order.index(f.node[0]) if f.node[0] in order else 9))
        best.selected = True
    return facts


def conflicts_of(facts: list[Fact]) -> list[tuple[str, str]]:
    """Field and kind of disagreement. Values stay in the facts; nothing is averaged or deleted."""
    out = []
    for name in SINGLE[1:]:
        values = {}
        for f in facts:
            if f.attribute.name == name:
                values.setdefault(f.node[0], f.attribute)
        if len(values) < 2:
            continue
        texts = [a.value for a in values.values()]
        if name.endswith("date"):
            for size, kind in ((4, "another year"), (7, "another month"), (10, "another day")):
                if len({t[:size] for t in texts if len(t) >= size}) > 1:  # each one compared as far as it goes
                    out.append((name, kind))
                    break
        elif len(set(texts)) > 1:
            out.append((name, "different"))
    return out


# --- The whole catalogue ---------------------------------------------------------------------------------

@dataclass(slots=True)
class Unit:
    id: str
    nodes: list[Node]
    facts: list[Fact]
    conflicts: list[tuple[str, str]]
    series: str = ""
    division: bool = False  # an arc of a long run that another record already covers: kept, but not a season of its own

    def value(self, name: str) -> Attribute | None:
        return next((f.attribute for f in self.facts if f.selected and f.attribute.name == name), None)

    @property
    def title(self) -> Attribute | None:
        """Official title. Some works have one without Japanese letters, such as BLOOD+: Annict files it in the same field."""
        return self.value("title_ja") or next(
            (f.attribute for f in self.facts if f.attribute.name == "title_alt" and f.attribute.source_field == "title"), None)

    @property
    def missing(self) -> list[str]:
        start = self.value("start_date")
        return [n for n, ok in (("title", self.title), ("format", self.value("format")),
                                ("premiere_day", start and start.qualifier == "day")) if not ok]


@dataclass(slots=True)
class Catalogue:
    units: list[Unit]
    series: dict[str, list[str]]  # series -> its units, by premiere
    series_nodes: dict[str, list[Node]]
    ties: list[Tie]
    registry: Registry
    series_registry: Registry
    evidence: dict[Node, str]


def with_syoboi_ids(records: Records, tids: dict[str, set[str]]) -> Records:
    """Wikidata states the Syoboi id of many items (P11648, CC0); the adapter of the first PoC does not read it."""
    out = {}
    for sid, r in records["wikidata"].items():
        extra = [Attribute("external_id", t, qualifier="syobocal", source_field="P11648", license_id="cc0-1.0")
                 for t in sorted(tids.get(sid, ()))]
        out[sid] = SourceRecord(r.provider, r.source_id, r.level, r.format, r.url, r.dataset_version, r.retrieved_at,
                                [*r.attributes, *extra]) if extra else r
    return {**records, "wikidata": out}


def _join(groups: Groups, ties: list[Tie]) -> None:
    """The strongest first; never two records of one source, because each source separates its own seasons."""
    for t in sorted((t for t in ties if t.status == AUTO and t.relation == SAME), key=lambda t: (-_strength(t), t.a, t.b)):
        a, b = groups.find(t.a), groups.find(t.b)
        if a != b and {n[0] for n in groups.members[a]} & {n[0] for n in groups.members[b]}:
            t.status = REVIEW
            t.reasons.append("would join two records of one source")
        elif a != b:
            groups.join(a, b)


def _keep(groups: Groups, nodes: list[Node], registry: Registry) -> list[Tie]:
    """A correction at one source must not split by itself an entity that users have already seen."""
    homes: dict[str, list[Node]] = defaultdict(list)
    for n in nodes:
        if home := registry.owner.get(n):
            homes[home].append(n)
    out = []
    for first, *rest in homes.values():
        for n in rest:
            a, b = groups.find(first), groups.find(n)
            if a != b and not {m[0] for m in groups.members[a]} & {m[0] for m in groups.members[b]}:
                groups.join(a, b)
                out.append(Tie(first, n, SAME, KEPT, "kept", ["joined before, but the data no longer agree"]))
    return out


def build(records: Records, ordinals: dict[str, int], registry: Registry | None = None,
          series_registry: Registry | None = None, moved: dict[Node, Node] | None = None) -> Catalogue:
    records = {p: {sid: r for sid, r in sorted(rs.items()) if r.level != BROADCAST} for p, rs in sorted(records.items())}
    views = {(p, sid): view(r) for p, rs in records.items() for sid, r in rs.items()}
    annict = [v for v in views.values() if v.node[0] == "annict"]
    evidence = series_records(records, views, annict)
    ties = []
    base = {p: records[p] for p in ("madb", "wikidata") if p in records}
    for link in link_all(base):
        if link.relation == SAME:
            wd, other = (link.a, link.b) if link.a[0] == "wikidata" else (link.b, link.a)
            if wd in evidence:
                ties.append(Tie(other, wd, PART, link.status, "first_poc:" + link.method, link.reasons))
            else:
                ties.append(Tie(other, wd, SAME, link.status, "first_poc:" + link.method, link.reasons))
    others = [v for v in views.values() if v.node[0] != "annict"]
    ties += annict_ties(annict, others, evidence)

    plain = [n for n, v in views.items() if v.level != FRANCHISE and n not in evidence]
    groups = Groups(plain)
    _join(groups, ties)
    second = similar_ties([views[n] for n in plain], groups, {frozenset((t.a, t.b)) for t in ties})
    _join(groups, second)
    ties += second
    if registry:
        ties += _keep(groups, plain, registry)
    ids, registry = assign_ids(clusters := groups.all(), registry or Registry(), moved=moved)
    units = []
    for uid, nodes in zip(ids, clusters):
        facts = choose(nodes, records)
        units.append(Unit(uid, nodes, facts, conflicts_of(facts)))
    out = Catalogue(units, {}, {}, ties, registry, series_registry or Registry(), evidence)
    _group_series(out, records, views, ordinals, moved)
    return out


def _group_series(c: Catalogue, records: Records, views: dict[Node, View], ordinals: dict[str, int],
                  moved: dict[Node, Node] | None) -> None:
    unit_of = {n: u for u in c.units for n in u.nodes}
    # 'u' are units and 's' whole-series records. Only what a source states or the identification rule asserts joins them.
    groups = Groups([("u", u.id) for u in c.units] + [("s", "/".join(n)) for n in c.evidence])
    key = lambda n: ("s", "/".join(n)) if n in c.evidence else ("u", unit_of[n].id) if n in unit_of else None  # noqa: E731
    stated = [(0, t.b, t.a) for t in c.ties if t.relation == PART and t.status == AUTO]
    children: dict[Node, list[Node]] = defaultdict(list)
    for r in records.get("wikidata", {}).values():
        for a in r.attributes:
            if r.level == SEASON and a.name == "relation" and a.qualifier == "part_of_series" and ("wikidata", a.value) in c.evidence:
                children["wikidata", a.value].append(("wikidata", r.source_id))
    stated += [(len(seasons), parent, s) for parent, seasons in children.items() for s in seasons]  # the narrowest parent first
    stated += [(10**6, answer, node) for node, answer in _same_work(c, records, views, ordinals).items()]
    for _, a, b in sorted(stated):
        a, b = key(a), key(b)
        if a and b and groups.find(a) != groups.find(b):
            whole = [sum(kind == "s" for kind, _ in groups.members[groups.find(x)]) for x in (a, b)]
            if min(whole) == 0:  # a season with two parents must not melt two series into one
                groups.join(a, b)
    by_id = {u.id: u for u in c.units}
    order = {u.id: (s.value if (s := u.value("start_date")) else "9999", u.id) for u in c.units}
    nodes = []
    for g in groups.all():
        if len(g) < 2 and g[0][0] == "u":
            continue
        whole = [tuple(x.split("/", 1)) for kind, x in g if kind == "s"]
        inside = sorted((x for kind, x in g if kind == "u"), key=order.get)
        nodes.append((whole or [n for uid in inside for n in by_id[uid].nodes], whole, inside))
    ids, c.series_registry = assign_ids([sorted(n) for n, _, _ in nodes], c.series_registry, "s_", moved)
    for sid, (_, whole, inside) in zip(ids, nodes):
        c.series[sid], c.series_nodes[sid] = inside, whole
        for uid in inside:
            by_id[uid].series = sid
        _mark_divisions([by_id[uid] for uid in inside], views)


def _mark_divisions(units: list[Unit], views: dict[Node, View]) -> None:
    """Wikidata cuts some endless series into arcs. When another source shows them as one run, the arcs are not seasons."""
    arcs = [u for u in units if all(n[0] == "wikidata" for n in u.nodes)]
    runs = [views[n] for u in units if u not in arcs for n in u.nodes if n[0] != "wikidata"]
    long_run = any((v.episodes or 0) > 60 or (v.end and v.first is not None and v.end - v.first > SAME_RUN) for v in runs)
    # A run without a stated end is taken to last one week per episode.
    spans = [(v.first, v.end or v.first + (v.episodes or 0) // 4 + 2) for v in runs if v.first is not None]
    for u in arcs:
        first = views[u.nodes[0]].first
        u.division = long_run and (first is None or any(a < first <= b for a, b in spans))


def _same_work(c: Catalogue, records: Records, views: dict[Node, View], ordinals: dict[str, int]) -> dict[Node, Node]:
    """Rule X4 on the TV seasons of Annict that nothing else ties to an older season."""
    index = SeasonIndex({p: rs for p, rs in records.items() if p != "annict"}, {})
    tied = {t.a for t in c.ties if t.relation == PART and t.status == AUTO}
    alone = []
    for r in records.get("annict", {}).values():
        v = views["annict", r.source_id]
        if v.format == "tv" and v.first is not None and v.node not in tied:
            title = (r.values("title_ja") or r.values("title_alt"))[0]
            month = v.first + (v.last - v.first) // 2
            alone.append(Listing(r.source_id, title, next(iter(r.values("title_kana")), ""), "1", month // 12, month % 12 + 1,
                                 None, None, "", v.episodes or 0, ""))
    answers = idf.classify(alone, index, IdMap(set(), {}, {}, {}), ordinals=ordinals, facts=idf.facts_of(records))
    return {("annict", sid): (a.known.provider, a.known.id) for sid, a in answers.items() if a.kind in (idf.SERIES, idf.SPANS)}


# --- Titles that are nearly the same ------------------------------------------------------------------------

ALIKE = 80  # 0-100, similarity of the normalised titles


def _alike(v: View, w: View) -> str:
    """How two different titles look the same: one holds the other, or few letters change."""
    alike = ""
    for a in v.titles:
        for b in w.titles:
            short = min(len(a), len(b))
            if short >= LONG and (a in b or b in a):
                return "contained_title"
            if short >= SHORT and fuzz.ratio(a, b, score_cutoff=ALIKE):
                alike = "similar_title"
    return alike


def similar_ties(views: Iterable[View], groups: Groups, seen: set[frozenset[Node]]) -> list[Tie]:
    """Records that share premiere and format, and nearly the title. Automatic only when nobody else is as close."""
    by_month: dict[int, list[View]] = defaultdict(list)
    rows = [v for v in views if v.first is not None and v.last - v.first <= 2 and v.titles]
    for v in rows:
        for month in range(v.first, v.last + 1):
            by_month[month].append(v)
    pairs: dict[tuple, tuple[View, View, str]] = {}
    for v in rows:
        near = {w.node: w for month in range(v.first - NEAR, v.last + NEAR + 1) for w in by_month.get(month, ()) if w.node > v.node}
        for w in near.values():
            if not formats_compatible(v.format, w.format) or frozenset((v.node, w.node)) in seen:
                continue
            a, b = groups.find(v.node), groups.find(w.node)
            if a == b or {n[0] for n in groups.members[a]} & {n[0] for n in groups.members[b]}:
                continue
            if how := _alike(v, w):
                pairs.setdefault((min(a, b), max(a, b)), (v, w, how))
    rivals = Counter(end for pair in pairs for end in pair)
    out = []
    for pair, (v, w, how) in sorted(pairs.items()):
        reasons = [text for text, wrong in (
            ("several candidates", max(rivals[end] for end in pair) > 1),
            ("another format", v.format != w.format),
            ("different season number", (v.marks.season or 1) != (w.marks.season or 1)),
            ("only one is a side work", v.marks.side != w.marks.side),
            ("only one is a second half", (v.marks.half or 1) != (w.marks.half or 1)),
            ("not the same days", not (date_gap_days(v.day, w.day) <= 1 if v.day and w.day else gap(v, w) == 0)),
            ("their external ids name different works",
             any(v.ids.get(s) and w.ids.get(s) and not v.ids[s] & w.ids[s] for s in ("myanimelist", "syobocal"))),
            ("only one is a single episode", v.one_episode != w.one_episode),
            ("very different length", bool(v.episodes and w.episodes) and not 2 / 3 <= v.episodes / w.episodes <= 1.5),
        ) if wrong]
        out.append(Tie(v.node, w.node, SAME, REVIEW if reasons else AUTO, how, reasons))
    return out


# --- What a person should look at ---------------------------------------------------------------------------

def queue(c: Catalogue) -> list[Tie]:
    """Doubts that would still change something: both ends are units, apart, and may be joined."""
    unit_of = {n: u for u in c.units for n in u.nodes}
    out: dict[tuple[str, ...], Tie] = {}
    for t in c.ties:
        a, b = unit_of.get(t.a), unit_of.get(t.b)
        if t.status == KEPT:
            out[t.a + t.b] = t
        if t.status != REVIEW or t.relation != SAME or a is None or b is None or a is b:
            continue
        if {n[0] for n in a.nodes} & {n[0] for n in b.nodes}:
            continue  # each source already has its own record for the other one
        key = tuple(sorted((a.id, b.id)))
        if key not in out or _strength(t) > _strength(out[key]):
            out[key] = t
    return [out[k] for k in sorted(out)]
