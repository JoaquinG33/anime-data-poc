"""Validation of the unified catalogue: are the joined records the same work, and which pairs were left apart?

One blind sheet: every drawn record comes with its nearest candidates in random order, whether the builder joined them
or not. The labels say which candidates are the same work; only ids and labels are published.
"""

from __future__ import annotations

import random
import re
from collections import Counter, defaultdict

from rapidfuzz import fuzz

from ..catalog import Records
from ..evaluation import ratio_row
from . import unify
from .unify import Catalogue, Node, View

SEED = 20270118
DEVELOPMENT = 3300  # ids of Annict up to here, and every id ending in 0, were looked at while writing the rules
JOINED, ALONE, SECOND = "joined", "alone", "similar_title_madb_wikidata"
SIZES = {JOINED: 200, ALONE: 80, SECOND: 60}


def held_out(source_id: str) -> bool:
    return int(source_id) > DEVELOPMENT and int(source_id) % 10 != 0


def draw(c: Catalogue, seen: set[Node]) -> list[tuple[str, Node]]:
    """``joined``: Annict records with company. ``alone``: without any. ``second``: joined by the pass of similar titles.

    ``seen``: records printed at any moment while writing the rules.
    """
    pools: dict[str, list[Node]] = defaultdict(list)
    for u in c.units:
        for n in u.nodes:
            if n[0] == "annict" and held_out(n[1]) and n not in seen:
                pools[JOINED if len(u.nodes) > 1 else ALONE].append(n)
    for t in c.ties:
        if t.status == "auto" and t.method in ("similar_title", "contained_title") and {t.a[0], t.b[0]} == {"madb", "wikidata"} \
                and not {t.a, t.b} & seen:
            pools[SECOND].append(min(t.a, t.b))
    rng = random.Random(SEED)
    return [(name, n) for name, size in SIZES.items() for n in rng.sample(sorted(set(pools[name])), min(size, len(pools[name])))]


def candidates(drawn: list[tuple[str, Node]], c: Catalogue, records: Records, each: int = 3) -> dict[Node, list[Node]]:
    """The records joined with each drawn one, plus the nearest others by title and date, from every other source."""
    views = {(p, sid): unify.view(r) for p, rs in records.items() if p in ("annict", "madb", "wikidata")
             for sid, r in rs.items() if r.level not in ("broadcast", "franchise") and (p, sid) not in c.evidence}
    unit_of = {n: u for u in c.units for n in u.nodes}
    by_month: dict[int, list[View]] = defaultdict(list)
    undated: list[View] = []
    for v in views.values():
        if v.first is None:
            undated.append(v)
        elif v.last - v.first <= 11:
            for m in range(v.first, v.last + 1):
                by_month[m].append(v)
    rng, out = random.Random(SEED), {}
    for _, node in drawn:
        a = views[node]
        near = {v.node: v for m in range((a.first or 0) - 6, (a.last or -7) + 7) for v in by_month.get(m, ())} if a.first is not None else {}
        near |= {v.node: v for v in undated if v.titles & a.titles}
        near |= {n: views[n] for t in c.ties if node in (t.a, t.b) for n in (t.a, t.b) if n in views}
        scored: dict[str, list[tuple[float, Node]]] = defaultdict(list)
        for v in near.values():
            if v.node[0] != node[0]:
                score = max((max(fuzz.ratio(x, y), 0.95 * fuzz.partial_ratio(x, y) if min(len(x), len(y)) >= 4 else 0)
                             for x in a.titles for y in v.titles), default=0)
                gap = unify.gap(a, v)
                if score >= 55 or a.titles & v.titles:
                    scored[v.node[0]].append((score - 4 * (6 if gap is None else gap), v.node))
        chosen = {n for n in unit_of[node].nodes if n != node}
        for found in scored.values():
            chosen |= {n for _, n in sorted(found, key=lambda x: (-x[0], x[1]))[:each]}
        out[node] = rng.sample(sorted(chosen), len(chosen))
    return out


def sheet(drawn: list[tuple[str, Node]], found: dict[Node, list[Node]], records: Records) -> str:
    """Text for whoever labels: it does not say what the builder did, nor the stratum."""
    def line(n: Node) -> str:
        r = records[n[0]][n[1]]
        v = unify.view(r)
        titles = list(dict.fromkeys(r.values("title_ja") + r.values("title_alt") + r.values("title_intl")))[:2]
        when = v.day or (f"{v.first // 12}-{v.first % 12 + 1:02}~" if v.first is not None else "?")
        ids = ",".join(f"{k[0]}{','.join(sorted(x))}" for k, x in sorted(v.ids.items()) if k in ("myanimelist", "syobocal"))
        return f"{n[0][0]}{n[1]} {r.format} {when} ep{v.episodes or '?'} {' / '.join(titles)} {ids}"

    order = random.Random(SEED + 1).sample(drawn, len(drawn))
    return "\n".join(f"#{n} {line(node)}" + "".join(f"\n   {x}) {line(o)}" for x, o in enumerate(found[node], 1))
                     for n, (_, node) in enumerate(order, 1))


PAGES = {"anilist": r"anilist\.co/anime/(\d+)", "anidb": r"anidb\.net/anime/(\d+)",
         "ann": r"animenewsnetwork\.com/encyclopedia/anime\.php\?id=(\d+)"}


def cross_check(c: Catalogue, records: Records, entries: list[dict]) -> list[dict]:
    """Every joined pair of Annict and Wikidata, seen by ids that the rules never read.

    Wikidata states AniList, AniDB and ANN ids; the list used to measure says which MyAnimeList id each one is; Annict states its own.
    """
    mal_of: dict[tuple[str, str], set[str]] = defaultdict(set)
    for e in entries:
        mal = {m[1] for s in e["sources"] if (m := re.search(r"myanimelist\.net/anime/(\d+)", s))}
        for s in e["sources"]:
            for scheme, page in PAGES.items():
                if m := re.search(page, s):
                    mal_of[scheme, m[1]] |= mal

    def ids(node: Node, scheme: str) -> set[str]:
        return {a.value for a in records[node[0]][node[1]].attributes if a.name == "external_id" and a.qualifier == scheme}

    counts: dict[str, Counter] = defaultdict(Counter)
    for u in c.units:
        by = {n[0]: n for n in u.nodes}
        if {"annict", "wikidata"} <= by.keys():
            a, w = by["annict"], by["wikidata"]
            shared = any(ids(a, s) & ids(w, s) for s in ("myanimelist", "syobocal"))
            own, seen = ids(a, "myanimelist"), {m for s in PAGES for i in ids(w, s) for m in mal_of.get((s, i), ())}
            k = counts["joined_with_a_shared_id" if shared else "joined_by_title_only"]
            k.update(pairs=1, checked=int(bool(own and seen)), confirmed=int(bool(own & seen)))
    return [{"stratum": name, **row} for name, k in sorted(counts.items()) for row in (
        ratio_row("pairs_that_can_be_checked", k["checked"], k["pairs"]),
        ratio_row("confirmed_by_ids_the_rules_never_read", k["confirmed"], k["checked"]))]


def score(drawn: list[tuple[str, Node]], c: Catalogue, labels: dict[tuple[Node, Node], str]) -> list[dict]:
    """``labels``: same, different, or undecidable. Pairs that nobody listed are different by construction of the sheet."""
    unit_of = {n: u for u in c.units for n in u.nodes}
    counts: dict[str, Counter] = defaultdict(Counter)
    for name, node in drawn:
        k = counts[name]
        mates = {n for n in unit_of[node].nodes if n != node}
        if name == SECOND:
            mates = {n for n in mates if n[0] == "wikidata"}
        for m in mates:
            label = labels.get((node, m), "unlabelled")
            k.update({"pairs": 1, label: 1})
        twins = {b for (a, b), label in labels.items() if a == node and label == "same"}
        k["records"] += 1
        k["with_twin"] += bool(twins)
        k["missed"] += bool(twins - mates)
        k["missed_source"] += bool({t[0] for t in twins} - {m[0] for m in mates})
    rows = []
    for name, k in counts.items():
        decided = k["same"] + k["different"]
        if name != ALONE:
            rows += [{"stratum": name, **ratio_row("joined_pairs_are_the_same_work", k["same"], decided)},
                     {"stratum": name, **ratio_row("joined_pairs_undecidable", k["undecidable"], k["pairs"])}]
        rows += [{"stratum": name, **ratio_row("records_with_a_twin_left_apart", k["missed"], k["records"])},
                 {"stratum": name, **ratio_row("records_without_their_twin_of_some_source", k["missed_source"], k["records"])}]
        if k["unlabelled"]:
            rows.append({"stratum": name, **ratio_row("joined_pairs_without_label", k["unlabelled"], k["pairs"])})
    return rows
