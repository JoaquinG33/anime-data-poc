"""X7: the unified catalogue against the size of the big western catalogues, for the works that a user expects.

The reference is anime-offline-database, used only to measure. Its entries get origin and content as in ``formats``,
without looking at our sources. Read with the thresholds written in PLAN_EXTENSION.md before measuring.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from ..catalog import Records
from ..evaluation import ratio_row
from . import formats
from .annict_quality import ids_of
from .references import IdMap
from .season_coverage import era
from .unify import Catalogue, Unit

TYPES = ("TV", *formats.FORMATS)
MINI = 300  # seconds: shorter pieces are clips more often than stories


def reading(present: float, complete: float) -> str:
    if present >= 0.95 and complete >= 0.90:
        return "competes"
    return "acceptable_with_notice" if present >= 0.85 and complete >= 0.75 else "do_not_include_yet"


def holders(c: Catalogue, records: Records, ids: IdMap) -> dict[tuple[str, str], list[Unit]]:
    """Units that answer to each MyAnimeList or AniList id, stated by a source or by the public map for a real Annict work."""
    out: dict[tuple[str, str], list[Unit]] = defaultdict(list)
    mapped: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for scheme, table in (("mal", ids.by_mal), ("anilist", ids.by_anilist)):
        for i, row in table.items():
            if row.get("annict_id"):
                mapped[str(row["annict_id"])].add((scheme, i))
    for u in c.units:
        if u.division:
            continue
        keys = set()
        for p, sid in u.nodes:
            r = records[p][sid]
            keys |= {("mal", i) for i in ids_of(r, "myanimelist")} | {("anilist", i) for i in ids_of(r, "anilist")}
            keys |= mapped.get(sid, set()) if p == "annict" else set()
        for k in keys:
            out[k].append(u)
    return out


def wanted(entries: list[formats.Entry]) -> list[formats.Entry]:
    return [e for e in entries if e.type in TYPES and e.mal and e.anilist and e.year and era(e.year)
            and e.origin == formats.JAPANESE and e.content == "story" and not e.upcoming]


# What somebody expects on the page of a work. Neither synopsis nor images exist in any of the three sources.
FIELDS = {"english_title": ("title_intl",), "romanised_title": ("title_romaji",), "reading": ("title_kana",),
          "episode_count": ("episode_count",), "end_date": ("end_date",), "studio": ("studio",), "genre": ("genre",), "synopsis": ("synopsis",)}


def measure(entries: list[formats.Entry], c: Catalogue, records: Records, ids: IdMap) -> tuple[list[dict], list[dict]]:
    index = holders(c, records, ids)
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for e in wanted(entries):
        units = [u for i in e.mal for u in index.get(("mal", i), ())] + [u for i in e.anilist for u in index.get(("anilist", i), ())]
        keys = [(era(e.year), e.type)]
        if e.type in ("ONA", "SPECIAL", "OVA") and e.seconds:
            keys.append((era(e.year), f"{e.type}:{'under' if e.seconds < MINI else 'over'}_5_minutes"))
        for k in (counts[x] for x in keys):
            k["n"] += 1
            if not units:
                continue
            best = min(units, key=lambda u: len(u.missing))
            start = best.value("start_date")
            named = bool(best.title and best.value("format"))
            quarter = any(f.attribute.name == "note_flag" and f.attribute.qualifier == "broadcast_quarter" for f in best.facts)
            k.update(present=1, day=int(named and "premiere_day" not in best.missing),
                     quarter=int(named and bool(quarter or start and start.qualifier in ("day", "month"))),
                     **{f"by_{p}": 1 for p in {n[0] for n in best.nodes}}, series=int(bool(best.series)))
            held = {f.attribute.name for f in best.facts}
            k.update({f"field_{name}": int(bool(held & set(names))) for name, names in FIELDS.items()})
    rows, verdicts = [], []
    for (when, kind), k in sorted(counts.items()):
        present, day = ratio_row("present", k["present"], k["n"]), ratio_row("title_type_and_day", k["day"], k["present"])
        extra = [ratio_row("title_type_and_quarter_at_least", k["quarter"], k["present"])]
        extra += [ratio_row(f"present_through_{p}", k[f"by_{p}"], k["n"]) for p in ("annict", "wikidata", "madb")]
        extra += [ratio_row(f"has_{f}", k[f"field_{f}"], k["present"]) for f in FIELDS] + [ratio_row("in_a_series", k["series"], k["present"])]
        rows += [{"era": when, "type": kind, **r} for r in (present, day, *extra)]
        if when == "2020-2026" and k["present"]:
            verdicts.append({"type": kind, "works": k["n"], "present": present["value"], "title_type_and_day": day["value"],
                             "title_type_and_quarter": extra[0]["value"], "reading": reading(present["value"], day["value"]),
                             "reading_with_quarter": reading(present["value"], extra[0]["value"])})
    return rows, verdicts
