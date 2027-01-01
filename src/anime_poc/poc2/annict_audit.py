"""X1 and X2: audit of the full copy of Annict against itself, the measuring lists, Wikidata and MADB.

Only counts leave this module. ``annict_quality`` keeps the reading of the original criterion.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from pathlib import Path

from ..evaluation import ratio_row
from ..models import SourceRecord
from ..normalize import has_japanese, title_key
from ..providers.annict import PAGE, is_premiere
from . import formats, unify
from . import identify as idf
from .annict_quality import ids_of, quarter_of
from .references import IdMap, Listing
from .season_coverage import era, tv_listings

Records = dict[str, SourceRecord]
LONG_RUN = 60  # episodes


def read_cache(folder: Path) -> tuple[list[dict], dict]:
    """Raw works kept by the HTTP cache, and how they arrived."""
    works, ranges, repeated, old_ids, newest = {}, [], 0, set(), 0
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix != ".tmp"):
        answer = json.loads(path.read_bytes())["data"]["searchWorks"]
        info, nodes = answer.get("pageInfo"), answer["nodes"]
        if info is None:
            newest = max(newest, *(w["annictId"] for w in nodes))
        elif "endCursor" in info:  # pages of the first method, kept to check the second one
            old_ids |= {w["annictId"] for w in nodes}
        else:
            ranges.append(len(nodes))
            for w in nodes:
                repeated += w["annictId"] in works
                works[w["annictId"]] = w
    facts = {"highest_id": newest, "ranges_read": len(ranges), "ranges_expected": -(-newest // PAGE), "works": len(works),
             "repeated_ids": repeated, "seen_by_the_old_method": len(old_ids),
             "seen_by_the_old_method_and_missing": len(old_ids - works.keys())}
    return [works[i] for i in sorted(works)], facts


def year_of(r: SourceRecord) -> int:
    return int(start.value[:4]) if (start := r.first("start_date")) else 0


def period(year: int) -> str:
    return era(year) or ("before_1960" if 0 < year < 1960 else "after_2026" if year else "no_date")


CHECKS: dict[str, Callable[[SourceRecord], bool]] = {
    "japanese_title": lambda r: bool(r.values("title_ja")),
    "any_title": lambda r: bool(r.values("title_ja") or r.values("title_alt")),
    "reading": lambda r: bool(r.values("title_kana")),
    "romanised_title": lambda r: bool(r.values("title_romaji")),
    "english_title": lambda r: bool(r.values("title_intl")),
    "format": lambda r: bool(r.values("format")),
    "premiere_day": lambda r: any(a.name == "start_date" and a.qualifier == "day" for a in r.attributes),
    "premiere_quarter": lambda r: bool(quarter_of(r)),
    "premiere_year": lambda r: bool(r.values("start_date")),
    "episode_count": lambda r: bool(r.values("episode_count")),
    "series": lambda r: bool(r.values("relation")),
    "myanimelist_id": lambda r: bool(ids_of(r, "myanimelist")),
    "syoboi_id": lambda r: bool(ids_of(r, "syobocal")),
}


def completeness(annict: Records) -> list[dict]:
    groups: dict[tuple[str, str], list[SourceRecord]] = defaultdict(list)
    for r in annict.values():
        for fmt in ("all", r.format):
            for when in ("all", period(year_of(r))):
                groups[when, fmt].append(r)
    return [{"period": when, "format": fmt, **ratio_row(name, sum(map(check, rs)), len(rs))}
            for (when, fmt), rs in sorted(groups.items()) for name, check in CHECKS.items()]


def by_year(annict: Records) -> list[dict]:
    counts = Counter((year_of(r), r.format) for r in annict.values())
    return [{"year": y or "", "format": f, "works": n} for (y, f), n in sorted(counts.items())]


def presence_tv(listings: list[Listing], matched: dict) -> list[dict]:
    """The independent list of TV seasons, by era and by year since 2015."""
    groups = defaultdict(list)
    for x in tv_listings(listings):
        groups["era", era(x.year)].append(x.tid in matched)
        if x.year >= 2015:
            groups["year", str(x.year)].append(x.tid in matched)
    return [{"slice": kind, "value_of_slice": value, **ratio_row("present", sum(v), len(v))}
            for (kind, value), v in sorted(groups.items())]


def absent_by_id(listings: list[Listing], matched: dict, annict: Records, since: int) -> list[dict]:
    """Seasons counted as missing although Annict holds a work with that very title: what fails is the id, not the work."""
    held = {title_key(v) for r in annict.values() for n in ("title_ja", "title_alt") for v in r.values(n)}
    gone = [x for x in tv_listings(listings) if x.year >= since and x.tid not in matched]
    return [ratio_row("missing_seasons_whose_title_is_in_annict", sum(title_key(x.title) in held for x in gone), len(gone))]


def mark_real(entries: list[formats.Entry], records: dict[str, Records], ids: IdMap, annict: Records) -> None:
    """Presence proved by the copy: the public map only counts when the work that it names exists."""
    formats.mark_presence(entries, records, ids, None)
    own = {i for r in annict.values() for i in ids_of(r, "myanimelist")}
    for e in entries:
        rows = [ids.by_mal.get(i, {}) for i in e.mal] + [ids.by_anilist.get(i, {}) for i in e.anilist]
        e.in_annict = bool(e.mal & own) or any(str(r.get("annict_id")) in annict for r in rows)


def titles(annict: Records, pairs: Iterable[tuple[SourceRecord, SourceRecord]]) -> list[dict]:
    """Are the fields what their names say? And do other sources use the same title?"""
    c = Counter()
    for r in annict.values():
        for name, wrong in (("title_intl", has_japanese), ("title_romaji", has_japanese),
                            ("title_kana", lambda v: any("\u4e00" <= ch <= "\u9fff" for ch in v))):
            for v in r.values(name):
                c.update({f"{name}:n": 1, f"{name}:bad": int(wrong(v))})
        romaji, english = r.values("title_romaji"), r.values("title_intl")
        if romaji and english:
            c.update({"same:n": 1, "same:bad": int(title_key(romaji[0]) == title_key(english[0]))})
        c.update({"edge:n": 1, "edge:bad": int(any(v != v.strip() or "  " in v for v in r.values("title_ja")))})
        c.update({"plain:n": 1, "plain:bad": int(not r.values("title_ja"))})
    out = [ratio_row(label, c[f"{key}:bad"], c[f"{key}:n"]) for key, label in (
        ("title_intl", "english_title_with_japanese_text"), ("title_romaji", "romanised_title_with_japanese_text"),
        ("title_kana", "reading_with_kanji"), ("same", "english_title_is_only_the_romanised_one"),
        ("edge", "stray_spaces"), ("plain", "title_without_japanese_letters"))]
    agree = Counter()
    for a, b in pairs:
        keys = {title_key(v) for v in a.values("title_ja") + a.values("title_alt")}
        other = {title_key(v) for v in b.values("title_ja")}
        if other:
            agree.update({f"{b.provider}:n": 1, f"{b.provider}:ja": int(bool(keys & other))})
        if b.values("title_intl") and a.values("title_intl"):
            same = {title_key(v) for v in a.values("title_intl")} & {title_key(v) for v in b.values("title_intl") + b.values("title_alt")}
            agree.update({f"{b.provider}:en_n": 1, f"{b.provider}:en": int(bool(same))})
    for p in ("wikidata", "madb"):
        out.append(ratio_row(f"same_japanese_title_as_{p}", agree[f"{p}:ja"], agree[f"{p}:n"]))
    out.append(ratio_row("same_english_title_as_wikidata", agree["wikidata:en"], agree["wikidata:en_n"]))
    return out


def reruns(raw: list[dict]) -> list[dict]:
    """How often the first programme that Annict lists is not the premiere."""
    c: dict[str, Counter] = defaultdict(Counter)
    for w in raw:
        programs = (w.get("programs") or {}).get("nodes") or []
        when = period(w.get("seasonYear") or 0)
        for key in (when, "all"):
            c[key]["works"] += 1
            if not programs or not programs[0].get("startedAt"):
                c[key]["no_programme"] += 1
            elif programs[0].get("rebroadcast"):
                c[key]["marked_as_rerun"] += 1
            elif not is_premiere(programs[0]["startedAt"][:10], w):
                c[key]["outside_its_own_quarter"] += 1
            else:
                c[key]["taken_as_premiere"] += 1
    return [{"period": k, **ratio_row(name, v[name], v["works"])} for k, v in sorted(c.items())
            for name in ("no_programme", "marked_as_rerun", "outside_its_own_quarter", "taken_as_premiere")]


def agreement(pairs: Iterable[tuple[SourceRecord, SourceRecord]]) -> list[dict]:
    """Dates, formats and episodes of linked records. The link itself needed near dates: read the days, not the months."""
    c: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for a, b in pairs:
        va, vb = unify.view(a), unify.view(b)
        for when in ("all", period(year_of(a))):
            k = c[b.provider, when]
            if va.day and vb.day:
                days = _days(va.day, vb.day)
                k.update(day_n=1, same_day=int(days == 0), one_day=int(days <= 1), week=int(days <= 7))
            if vb.day and not va.day and quarter_of(a):
                k.update(quarter_n=1, in_quarter=int(va.first <= vb.first <= va.last))
            if va.episodes and vb.episodes:
                k.update(ep_n=1, same_ep=int(va.episodes == vb.episodes), near_ep=int(abs(va.episodes - vb.episodes) <= 1))
            if a.values("format") and b.values("format"):
                k.update(fmt_n=1, same_fmt=int(a.format == b.format))
    return [{"other_source": p, "period": when, **ratio_row(label, k[key], k[n])} for (p, when), k in sorted(c.items())
            for key, n, label in (("same_day", "day_n", "same_day"), ("one_day", "day_n", "one_day_apart_at_most"),
                                  ("week", "day_n", "one_week_apart_at_most"),
                                  ("in_quarter", "quarter_n", "their_day_is_in_our_quarter"),
                                  ("same_ep", "ep_n", "same_episode_count"), ("near_ep", "ep_n", "episode_count_within_one"),
                                  ("same_fmt", "fmt_n", "same_format")) if k[n]]


def _days(a: str, b: str) -> int:
    from ..normalize import date_gap_days

    return date_gap_days(a, b)


def external_ids(annict: Records, ids: IdMap, rivals: list[dict], ties: list[unify.Tie]) -> tuple[list[dict], set[str]]:
    """Wrong MyAnimeList ids, seen from three sides: repeated, another year in the rival list, another id in the map."""
    used = defaultdict(set)
    for r in annict.values():
        for i in ids_of(r, "myanimelist"):
            used[i].add(r.source_id)
    listed = {i: e for e in rivals for i in e["mal"]}
    mapped = defaultdict(set)
    for mal, row in ids.by_mal.items():
        if row.get("annict_id"):
            mapped[str(row["annict_id"])].add(mal)
    c, doubtful = Counter(), set()
    for r in annict.values():
        for i in ids_of(r, "myanimelist"):
            c["ids"] += 1
            if len(used[i]) > 1:
                c["shared"] += 1
                doubtful.add(r.source_id)
            if e := listed.get(i):
                if e["year"] and year_of(r):
                    far = abs(e["year"] - year_of(r)) > 1
                    c.update(year_n=1, year_bad=int(far))
                    if far:
                        doubtful.add(r.source_id)
            else:
                c["unlisted"] += 1
            if mapped.get(r.source_id):
                c.update(map_n=1, map_bad=int(i not in mapped[r.source_id]))
    clash = sum(t.a[0] == "annict" and t.reasons == ["their external ids name different works"] for t in ties)
    return [ratio_row("myanimelist_id_used_by_several_works", c["shared"], c["ids"]),
            ratio_row("myanimelist_id_whose_year_differs_by_more_than_one", c["year_bad"], c["year_n"]),
            ratio_row("myanimelist_id_not_in_the_rival_list", c["unlisted"], c["ids"]),
            ratio_row("myanimelist_id_differs_from_public_map", c["map_bad"], c["map_n"]),
            ratio_row("same_title_and_date_as_wikidata_but_another_id", clash, c["ids"])], doubtful


def scope(annict: Records, listings: list[Listing], ids: IdMap, matched: dict) -> list[dict]:
    """One entry per season? Annict keeps a single Syoboi id per work, so shared ids cannot tell: the episodes can."""
    works = {}
    for x in tv_listings(listings):
        if x.tid in matched:
            works[x.tid] = {str(row["annict_id"]) for row in ids.by_tid.get(x.tid, ()) if str(row.get("annict_id")) in annict}
    tv = [r for r in annict.values() if r.format == "tv"]
    long_runs = [r for r in tv if (e := r.first("episode_count")) and int(e.value) > LONG_RUN]
    compared = [(int(matched[x.tid][0].first("episode_count").value), x) for x in tv_listings(listings)
                if x.tid in matched and matched[x.tid][0].first("episode_count") and x.episodes >= 5 and x.end_year]
    return [ratio_row("listed_seasons_split_among_works", sum(len(v) > 1 for v in works.values()), len(works)),
            ratio_row(f"tv_works_over_{LONG_RUN}_episodes", len(long_runs), len(tv)),
            ratio_row("at_least_half_more_episodes_than_the_listed_season",
                      sum(own >= 1.5 * x.episodes for own, x in compared), len(compared)),
            ratio_row("same_episodes_as_the_listed_season", sum(own == x.episodes for own, x in compared), len(compared))]


def duplicates(annict: Records) -> list[dict]:
    """Two works of Annict that look the same: equal title, format and quarter."""
    groups = defaultdict(list)
    for r in annict.values():
        title = (r.values("title_ja") or r.values("title_alt") or [""])[0]
        if title:
            groups[title_key(title), r.format, year_of(r), quarter_of(r)].append(r.source_id)
    extra = sum(len(v) - 1 for v in groups.values() if len(v) > 1)
    same_name = Counter(k[0] for k in groups)
    return [ratio_row("same_title_format_and_quarter", extra, len(annict)),
            ratio_row("title_shared_by_several_works", sum(n > 1 for n in same_name.values()), len(same_name))]


def relations(annict: Records, catalogue: unify.Catalogue) -> list[dict]:
    """Do the series of Annict group the same seasons as the series built from the other sources?"""
    group = {r.source_id: set(r.values("relation")) for r in annict.values()}
    sizes = Counter(s for v in group.values() for s in v)
    later = [r for r in annict.values() if r.format == "tv" and (idf.marks((r.values("title_ja") or r.values("title_alt") or [""])[0]).season or 1) > 1]
    both = same = 0
    for units in catalogue.series.values():
        inside = [n[1] for u in catalogue.units if u.id in units for n in u.nodes if n[0] == "annict"] if len(units) > 1 else []
        for a, b in zip(inside, inside[1:]):
            if group[a] and group[b]:
                both += 1
                same += bool(group[a] & group[b])
    return [ratio_row("works_in_a_series", sum(map(bool, group.values())), len(group)),
            ratio_row("numbered_seasons_in_a_series", sum(bool(group[r.source_id]) for r in later), len(later)),
            ratio_row("series_with_a_single_work", sum(n == 1 for n in sizes.values()), len(sizes)),
            ratio_row("works_in_several_series", sum(len(v) > 1 for v in group.values()), len(group)),
            ratio_row("neighbour_seasons_also_together_in_annict", same, both)]
