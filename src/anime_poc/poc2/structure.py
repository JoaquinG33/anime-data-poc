"""E4, second part: how much of the season > series > franchise structure Wikidata already states."""

from __future__ import annotations

from collections import Counter, defaultdict

from ..evaluation import ratio_row
from ..models import FRANCHISE, SEASON, WORK, SourceRecord
from ..normalize import season_number
from ..providers.wikidata import batched

SERIES_QUERY = """SELECT ?i ?v ?n ?before ?after WHERE {{ VALUES ?i {{ {ids} }} ?i p:P179 ?s. ?s ps:P179 ?v.
 OPTIONAL {{ ?s pq:P1545 ?n }} OPTIONAL {{ ?s pq:P155 ?before }} OPTIONAL {{ ?s pq:P156 ?after }} }}"""


def fetch_series_links(query, ids: list[str]) -> dict[str, list[dict]]:
    """``query`` runs a SPARQL text and returns its bindings."""
    tail = lambda b, k: b[k]["value"].rsplit("/", 1)[-1] if k in b else ""  # noqa: E731
    out: dict[str, list[dict]] = defaultdict(list)
    for batch in batched(ids):
        for b in query(SERIES_QUERY.format(ids=" ".join(f"wd:{i}" for i in batch))):
            out[tail(b, "i")].append({"parent": tail(b, "v"), "ordinal": b["n"]["value"] if "n" in b else "",
                                      "before": tail(b, "before"), "after": tail(b, "after")})
    return dict(out)


def describe(item: SourceRecord, items: dict[str, SourceRecord], links: dict[str, list[dict]]) -> dict[str, bool]:
    relations = defaultdict(set)
    for a in item.attributes:
        if a.name == "relation":
            relations[a.qualifier].add(a.value)
    own = links.get(item.source_id, [])
    parents = {x["parent"] for x in own} | relations["part_of_series"]
    in_scope = [items[p] for p in parents if p in items]
    neighbours = {x["before"] for x in own} | {x["after"] for x in own} | relations["follows"] | relations["followed_by"]
    start = item.first("start_date")
    titles = [season_number(t) for t in item.values("title_ja") + item.values("title_intl")]
    stated = any(x["ordinal"] for x in own) or bool(neighbours - {""})
    return {
        "parent_stated": bool(parents),
        "parent_is_anime_series": any(p.level in (WORK, FRANCHISE) for p in in_scope),
        "order_stated": stated,
        "order_stated_or_deducible": stated or any(titles) or bool(start and start.qualifier in ("day", "month")),
        "franchise_reachable": bool(relations["franchise"]) or any(p.level == FRANCHISE for p in in_scope)
        or any(a.name == "relation" and a.qualifier in ("franchise", "part_of_series")
               for p in in_scope for a in p.attributes),
    }


def structure_table(items: dict[str, SourceRecord], links: dict[str, list[dict]]) -> list[dict]:
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for item in items.values():
        start = item.first("start_date")
        recent = bool(start and start.value >= "2020")
        for era in ("all", *(["2020-"] if recent else [])):
            for group in ((item.level, era), (f"{item.level}:{item.format}", era)):
                counts[group]["n"] += 1
                counts[group].update(k for k, v in describe(item, items, links).items() if v)
    return [{"group": g, "era": e, **ratio_row(name, c[name], c["n"])}
            for (g, e), c in sorted(counts.items()) if g.startswith((SEASON, WORK)) and c["n"] >= 20
            for name in ("parent_stated", "parent_is_anime_series", "order_stated", "order_stated_or_deducible",
                         "franchise_reachable")]


def placement(items: dict[str, SourceRecord], links: dict[str, list[dict]]) -> Counter:
    """Can each season be stored as 'season N of one series' without anybody deciding?"""
    counts, used = Counter(), defaultdict(int)
    for item in items.values():
        if item.level != SEASON:
            continue
        own = links.get(item.source_id, [])
        known = {x["parent"]: items[x["parent"]].level for x in own if x["parent"] in items}
        parents = {p for p, level in known.items() if level == WORK}
        ordinals = {x["ordinal"] for x in own if x["parent"] in parents and x["ordinal"]}
        if not own:
            counts["no_parent"] += 1
        elif not parents:
            counts["season_inside_a_season" if SEASON in known.values() else "parent_is_not_an_anime_series"] += 1
        elif len(parents) > 1:
            counts["several_parents"] += 1
        elif len(ordinals) != 1 or not min(ordinals).isdigit():
            counts["no_single_ordinal"] += 1
        else:
            used[min(parents), int(min(ordinals))] += 1
    for n in used.values():
        counts["clear" if n == 1 else "same_ordinal_twice"] += n
    return counts
