"""E3: is Annict's real content as good as the public id maps suggested? Only aggregates leave this module.

The readings of the criteria were written before any answer of Annict had been seen:
- presence: a listing counts when a work of Annict declares its Syoboi id, or the public map ties both and
  that work really exists;
- complete: title, format and a premiere known to the day. Year and quarter are reported apart.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from ..evaluation import ratio_row
from ..models import SourceRecord
from ..normalize import title_key
from .references import IdMap, Listing
from .season_coverage import OWN, tv_listings

PRESENT_TARGET, COMPLETE_TARGET = 0.95, 0.95  # docs/poc2/DECISION.md, first condition
RECENT = 2020
Records = dict[str, SourceRecord]


def ids_of(record: SourceRecord, scheme: str) -> list[str]:
    return [a.value for a in record.attributes if a.name == "external_id" and a.qualifier == scheme]


def match(listings: list[Listing], annict: Records, ids: IdMap) -> dict[str, tuple[SourceRecord, str]]:
    """Listing -> its work in Annict. A direct id wins over the public map."""
    by_tid: dict[str, list[SourceRecord]] = defaultdict(list)
    for r in annict.values():
        for tid in ids_of(r, "syobocal"):
            by_tid[tid].append(r)
    out = {}
    for x in listings:
        if found := by_tid.get(x.tid):
            out[x.tid] = (min(found, key=lambda r: int(r.source_id)), "own_id")
        else:
            mapped = [str(row["annict_id"]) for row in ids.by_tid.get(x.tid, ()) if row.get("annict_id")]
            if existing := [annict[i] for i in mapped if i in annict]:
                out[x.tid] = (existing[0], "public_map")
    return out


def quarter_of(record: SourceRecord) -> str:
    return next((a.value for a in record.attributes if a.name == "note_flag" and a.qualifier == "broadcast_quarter"), "")


def completeness(records: list[SourceRecord], group: str) -> list[dict]:
    def has(r: SourceRecord, name: str) -> bool:
        return bool(r.values(name))

    def day(r: SourceRecord) -> bool:
        return any(a.name == "start_date" and a.qualifier == "day" for a in r.attributes)

    def title(r: SourceRecord) -> bool:
        return has(r, "title_ja") or has(r, "title_alt")

    checks = {
        "title": title, "format": lambda r: has(r, "format"), "premiere_day": day,
        "premiere_day_or_quarter": lambda r: day(r) or bool(quarter_of(r)), "episode_count": lambda r: has(r, "episode_count"),
        "reading": lambda r: has(r, "title_kana"), "english_title": lambda r: has(r, "title_intl"),
        "series": lambda r: has(r, "relation"), "myanimelist_id": lambda r: bool(ids_of(r, "myanimelist")),
        "title_format_and_day": lambda r: title(r) and has(r, "format") and day(r),
        "title_format_and_day_or_quarter": lambda r: title(r) and has(r, "format") and (day(r) or bool(quarter_of(r))),
    }
    return [{"group": group, **ratio_row(f"has:{n}", sum(map(f, records)), len(records))} for n, f in checks.items()]


def consistency(pairs: list[tuple[Listing, SourceRecord]], ids: IdMap) -> list[dict]:
    """Against Syoboi and the public map. Annict partly syncs with Syoboi: agreement is not independent proof."""
    c = Counter()
    for x, r in pairs:
        start = r.first("start_date")
        if start and len(start.value) >= 7:
            gap = abs(int(start.value[:4]) * 12 + int(start.value[5:7]) - x.year * 12 - x.month)
            c.update(month_n=1, same_month=int(gap == 0), near_month=int(gap <= 1))
        if (episodes := r.first("episode_count")) and x.episodes and x.end_year:
            c.update(episodes_n=1, same_episodes=int(int(episodes.value) == x.episodes))
        titles = {title_key(v) for n in ("title_ja", "title_alt") for v in r.values(n)}
        c.update(title_n=1, same_title=int(title_key(x.title) in titles))
        mapped = {str(row["mal_id"]) for row in ids.by_tid.get(x.tid, ()) if row.get("mal_id")}
        if (own := set(ids_of(r, "myanimelist"))) and mapped:
            c.update(mal_n=1, same_mal=int(bool(own & mapped)))
    return [{"group": "tv_since_2020", **ratio_row(f"agrees:{name}", c[key], c[n])} for name, key, n in (
        ("premiere_same_month", "same_month", "month_n"), ("premiere_within_one_month", "near_month", "month_n"),
        ("episode_count_of_finished_seasons", "same_episodes", "episodes_n"), ("title", "same_title", "title_n"),
        ("myanimelist_id_with_public_map", "same_mal", "mal_n")) if c[n]]


def integrity(annict: Records) -> list[dict]:
    """Defects visible inside Annict, without any other source."""
    out = []
    for scheme in ("syobocal", "myanimelist"):
        used = Counter(i for r in annict.values() for i in ids_of(r, scheme))
        out.append(ratio_row(f"shared_id:{scheme}", sum(n > 1 for n in used.values()), len(used)))
    dated = [r for r in annict.values() if (s := r.first("start_date"))]
    years = [int(r.first("start_date").value[:4]) for r in dated]
    out.append(ratio_row("impossible_year", sum(not 1907 <= y <= 2030 for y in years), len(years)))
    out.append(ratio_row("no_date_at_all", len(annict) - len(dated), len(annict)))
    out.append(ratio_row("no_known_format", sum(not r.values("format") for r in annict.values()), len(annict)))
    return [{"group": "all_works", **row} for row in out]


def currency(listings: list[Listing], matched: dict, today: tuple[int, int]) -> list[dict]:
    """Presence of what is on air or about to start, by month of broadcast."""
    now = today[0] * 12 + today[1]
    groups = defaultdict(list)
    for x in listings:
        gap = x.year * 12 + x.month - now
        if -6 <= gap <= 6:
            groups["last_6_months" if gap <= 0 else "next_6_months"].append(x.tid in matched)
    return [{"group": g, **ratio_row("present", sum(v), len(v))} for g, v in sorted(groups.items())]


def measure(all_listings: list[Listing], table: list[dict], annict: Records, ids: IdMap,
            today: tuple[int, int]) -> tuple[list[dict], dict]:
    listings = tv_listings(all_listings)
    dated = [x for x in all_listings if x.category in {"1", "10"} and x.year and x.month]
    matched = match(dated, annict, ids)
    recent = [x for x in listings if x.year >= RECENT]
    kinds = {r["tid"]: r["class"] for r in table}
    pairs = [(x, matched[x.tid][0]) for x in recent if x.tid in matched]
    real = {x.tid for x, _ in pairs}
    estimated = {x.tid for x in recent if ids.annict_for_tid(x.tid)}
    missing = [x.tid for x in recent if kinds[x.tid] != OWN]
    n = len(recent)
    presence = [
        ("estimated_from_public_map", len(estimated), n), ("present", len(real), n),
        ("present_by_own_id", sum(matched[t][1] == "own_id" for t in real), n),
        ("estimate_confirmed", len(estimated & real), len(estimated)),
        ("present_but_not_in_the_estimate", len(real - estimated), n),
        ("baseline_season_or_annict", sum(kinds[x.tid] == OWN or x.tid in real for x in recent), n),
        ("present_among_missing_seasons", sum(t in real for t in missing), len(missing)),
    ]
    found = [r for _, r in pairs]
    rows = [{"group": "tv_since_2020", **ratio_row(*p)} for p in presence]
    rows += completeness(found, "tv_since_2020") + completeness(list(annict.values()), "all_works")
    rows += consistency(pairs, ids) + integrity(annict) + currency(dated, matched, today)
    value = {(r["group"], r["metric"]): r["value"] for r in rows}
    present, complete = value["tv_since_2020", "present"], value["tv_since_2020", "has:title_format_and_day"]
    return rows, {"works": len(annict), "present": present, "complete": complete,
                  "condition_met": present >= PRESENT_TARGET and complete >= COMPLETE_TARGET}
