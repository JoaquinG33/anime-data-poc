"""E1 and E2: does a catalogue know each Japanese broadcast season, and what would Annict add?"""

from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ..catalog import Records
from ..evaluation import ratio_row
from ..models import BROADCAST, FRANCHISE, SEASON, WORK
from ..normalize import kana_to_romaji, romaji_key, title_key
from .references import TV_CATEGORIES, IdMap, Listing

OWN, SERIES, UNKNOWN = "A_season", "B_series_only", "C_unknown"
ERAS = (("1960-1989", 1960, 1989), ("1990-2004", 1990, 2004), ("2005-2019", 2005, 2019), ("2020-2026", 2020, 2026))
MIN_PREFIX = 4  # shorter titles (K, 86, X) match by prefix too easily
PREMIERE_GAP = 6  # months between a streaming or foreign premiere and the Japanese broadcast
_SEQUEL = re.compile(
    r"\s*(?:[(（].*?[)）]\s*$|第\s*[0-9一二三四五六七八九]+\s*(?:期|シリーズ|シーズン|クール|部|章).*$"
    r"|\b(?:season|シーズン|part|パート)\s*[0-9]+.*$|\b[0-9]+(?:st|nd|rd|th)\s+(?:season|series).*$"
    r"|(?:Ⅱ|Ⅲ|Ⅳ|Ⅴ).*$|(?<=[ぁ-んァ-ヶ一-龠々ー])(?:ii|iii|iv|[2-9])(?=[\s~～〜-]|$).*$"
    r"|\s(?:ii|iii|iv|v|[2-9])$|\b(?:2nd|3rd|final)\b.*$)", re.I)


def base_title(title: str) -> str:
    """Title without its sequel marker, or the title itself when nothing would be left."""
    short = _SEQUEL.sub("", title).strip()
    return short if len(title_key(short)) >= 2 else title


@dataclass(slots=True)
class Known:
    provider: str
    id: str
    level: str
    month: int | None  # months since year 0, only when the month is really known
    year: int | None
    several_seasons: bool
    titles: set[str] = field(default_factory=set)


def head(title: str) -> str:
    """Key of the text before the first separator: 'X -#000000-' and 'X -#FFFFFF-' share it."""
    key = title_key(re.split(r"\s*[-－~〜～:：!！\s]\s*", title.strip(), maxsplit=1)[0])
    return key if len(key) > MIN_PREFIX else ""


def _months(date: str | None) -> int | None:
    return int(date[:4]) * 12 + int(date[5:7]) - 1 if date and len(date) >= 7 else None


class SeasonIndex:
    """Lookup of catalogue records by title, title prefix, reading and external id."""

    def __init__(self, records: Records, tids: dict[str, set[str]]) -> None:
        self.by_title: dict[str, list[Known]] = defaultdict(list)
        self.by_reading: dict[str, list[Known]] = defaultdict(list)
        self.by_head: dict[str, list[tuple[str, Known]]] = defaultdict(list)
        self.by_id: dict[tuple[str, str], list[Known]] = defaultdict(list)
        self.by_family: dict[str, list[Known]] = defaultdict(list)
        for provider, items in records.items():
            for r in items.values():
                if r.level in (BROADCAST, FRANCHISE):
                    continue
                start, end, seasons = (r.first(n) for n in ("start_date", "end_date", "season_count"))
                first, last = (_months(a.value) if a else None for a in (start, end))
                known = Known(provider, r.source_id, r.level, first, int(start.value[:4]) if start else None,
                              r.level == WORK and "single_run" not in r.values("note_flag")
                              and bool((seasons and seasons.value != "1")
                                       or (first and last and last - first > 14)))
                for a in r.attributes:
                    if a.name in ("title_ja", "title_intl", "title_romaji", "title_alt"):
                        known.titles.add(title_key(a.value))
                        if a.name == "title_ja" and (family := head(a.value)):
                            self.by_family[family].append(known)
                    elif a.name == "title_kana":
                        self.by_reading[self.reading(a.value)].append(known)
                    elif a.name == "external_id":
                        self.by_id[a.qualifier, a.value].append(known)
                for tid in tids.get(r.source_id, ()) if provider == "wikidata" else ():
                    self.by_id["syobocal", tid].append(known)
                for key in known.titles - {""}:
                    self.by_title[key].append(known)
                    if len(key) >= MIN_PREFIX:
                        self.by_head[key[:MIN_PREFIX]].append((key, known))

    @staticmethod
    def reading(kana: str) -> str:
        return romaji_key(kana_to_romaji(kana).replace(" ", ""))

    def related(self, listing: Listing, ids: IdMap) -> list[tuple[Known, str]]:
        found: dict[tuple[str, str], tuple[Known, str]] = {}

        def add(items, how):
            for k in items:
                found.setdefault((k.provider, k.id), (k, how))

        add(self.by_id.get(("syobocal", listing.tid), ()), "id")
        for row in ids.by_tid.get(listing.tid, ()):
            for scheme, field_name in (("myanimelist", "mal_id"), ("anilist", "anilist_id")):
                if row.get(field_name):
                    add(self.by_id.get((scheme, str(row[field_name])), ()), "id")
        full, base = title_key(listing.title), title_key(base_title(listing.title))
        add(self.by_title.get(full, ()), "title")
        if listing.kana:
            add(self.by_reading.get(self.reading(listing.kana), ()), "reading")
        if len(base) >= 2:
            add(self.by_title.get(base, ()), "base_title")
        if len(base) >= MIN_PREFIX:
            add((k for key, k in self.by_head.get(full[:MIN_PREFIX], ())
                 if full.startswith(key) or key.startswith(base)), "prefix")
        add(self.by_family.get(head(listing.title), ()), "same_beginning")
        return list(found.values())


def classify_all(listings: list[Listing], index: SeasonIndex, ids: IdMap) -> dict[str, tuple[str, Known | None, str]]:
    """OWN: a record of that season. SERIES: the work is known, but not that season.

    First pass: a record that starts the same month (+-1). Second pass, in order of broadcast: a record
    tied by an external id that no other season has taken, when its date is missing or is a foreign or
    streaming premiere a few months away.
    """
    out: dict[str, tuple[str, Known | None, str]] = {}
    taken: set[tuple[str, str]] = set()
    related = {x.tid: index.related(x, ids) for x in listings}
    ordered = sorted(listings, key=lambda x: (x.year, x.month, int(x.tid)))
    for x in ordered:
        start = x.year * 12 + x.month - 1
        same = [(k, how) for k, how in related[x.tid]
                if how != "same_beginning" and k.month is not None and abs(k.month - start) <= 1]
        if same:
            known, how = min(same, key=lambda t: (t[0].level != SEASON and t[0].several_seasons, t[1], t[0].id))
            out[x.tid] = (OWN, known, how)
            taken |= {(k.provider, k.id) for k, _ in same}
    for x in ordered:
        if x.tid in out:
            continue
        start = x.year * 12 + x.month - 1
        free = [(k, how) for k, how in related[x.tid] if how in ("id", "title") and (k.provider, k.id) not in taken]
        fits = [(k, how) for k, how in free
                if (k.month is None and k.year in (None, x.year))
                or (how == "id" and k.month is not None and abs(k.month - start) <= PREMIERE_GAP)]
        if fits:
            known, how = min(fits, key=lambda t: (t[1], t[0].id))
            out[x.tid] = (OWN, known, how + "_other_date")
            taken.add((known.provider, known.id))
            continue
        earlier = [(k, how) for k, how in related[x.tid] if how == "id" or (k.year or x.year) <= x.year]
        if earlier:
            known, how = min(earlier, key=lambda t: (t[1] != "id", t[1], t[0].id))
            out[x.tid] = (SERIES, known, how)
        else:
            out[x.tid] = (UNKNOWN, None, "")
    return out


def era(year: int) -> str:
    return next((n for n, a, b in ERAS if a <= year <= b), "")


def tv_listings(listings: list[Listing]) -> list[Listing]:
    return [x for x in listings if x.category in TV_CATEGORIES and x.year and x.month and era(x.year)]


def season_table(listings: list[Listing], records: Records, tids: dict[str, set[str]], ids: IdMap) -> list[dict]:
    index = SeasonIndex(records, tids)
    chosen = tv_listings(listings)
    decided = classify_all(chosen, index, ids)
    out = []
    for x in chosen:
        kind, known, how = decided[x.tid]
        out.append({"tid": x.tid, "year": x.year, "class": kind, "how": how,
                    "provider": known.provider if known else "", "source_id": known.id if known else "",
                    "record_level": known.level if known else "",
                    "own_date_missing_or_different": int(how.endswith("_other_date")),
                    "whole_series_record": int(bool(known and kind == OWN and known.several_seasons)),
                    "sequel": int(base_title(x.title) != x.title), "episodes": x.episodes,
                    "annict": int(ids.annict_for_tid(x.tid))})
    return out


def coverage_summary(table: list[dict]) -> list[dict]:
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in table:
        for key in (("era", era(row["year"])), *((("year", str(row["year"])),) if row["year"] >= 2020 else ()),
                    ("era_and_kind", f"{era(row['year'])}|{'sequel' if row['sequel'] else 'first_or_unmarked'}")):
            groups[key].append(row)
    out = []
    for (kind, value), rows in sorted(groups.items()):
        n = len(rows)
        own = [r["class"] == OWN for r in rows]
        for name, ok in (
            ("baseline_season", sum(own)),
            ("baseline_season_with_own_record", sum(o and not r["whole_series_record"] for o, r in zip(own, rows))),
            ("baseline_season_or_series", sum(r["class"] != UNKNOWN for r in rows)),
            ("annict_present_minimum", sum(r["annict"] for r in rows)),
            ("baseline_season_or_annict", sum(o or bool(r["annict"]) for o, r in zip(own, rows))),
            ("annict_among_missing_seasons", None),
        ):
            if ok is None:
                missing = [r for r in rows if r["class"] != OWN]
                out.append({"slice": kind, "value_of_slice": value,
                            **ratio_row(name, sum(r["annict"] for r in missing), len(missing))})
            else:
                out.append({"slice": kind, "value_of_slice": value, **ratio_row(name, ok, n)})
    return out


def rival_coverage(rivals: list[dict], records: Records, ids: IdMap) -> list[dict]:
    """E2, other formats: share of the rival catalogues' entries that Wikidata and Annict hold."""
    wikidata: dict[str, set[str]] = {"mal": set(), "anilist": set()}
    for r in records["wikidata"].values():
        for a in r.attributes:
            if a.name == "external_id" and a.qualifier in ("myanimelist", "anilist"):
                wikidata["mal" if a.qualifier == "myanimelist" else "anilist"].add(a.value)
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for e in rivals:
        if not e["year"] or not (e["mal"] and e["anilist"]) or not era(e["year"]):
            continue  # entries listed by both big catalogues: leaves out most noise
        in_wikidata = bool(e["mal"] & wikidata["mal"] or e["anilist"] & wikidata["anilist"])
        rows = [ids.by_mal.get(i, {}) for i in e["mal"]] + [ids.by_anilist.get(i, {}) for i in e["anilist"]]
        in_annict = any(r.get("annict_id") for r in rows)
        for key in ((era(e["year"]), e["type"]), (era(e["year"]), "ALL")):
            c = counts[key]
            c["n"] += 1
            c["wikidata"] += in_wikidata
            c["annict"] += in_annict
            c["either"] += in_wikidata or in_annict
    return [{"era": k[0], "type": k[1], **ratio_row(name, c[name], c["n"])}
            for k, c in sorted(counts.items()) for name in ("wikidata", "annict", "either")]


def review_sample(table: list[dict], per_class: int = 40, seed: int = 4) -> list[dict]:
    """Plan E1: simple random sample per class among the seasons since 2020."""
    out = []
    for kind in (OWN, SERIES, UNKNOWN):
        pool = sorted((r for r in table if r["class"] == kind and r["year"] >= 2020), key=lambda r: int(r["tid"]))
        out += random.Random(seed).sample(pool, min(per_class, len(pool)))
    return out
