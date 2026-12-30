"""Experiments. Every function is pure over loaded records and returns plain rows."""

from __future__ import annotations

import hashlib
import json
import math
import platform
import sqlite3
import statistics
import time
from collections import Counter, defaultdict
from contextlib import closing
from importlib.metadata import version
from pathlib import Path

from .catalog import Records
from .matching import AUTO, SAME, PairMatcher, build_candidate
from .models import BROADCAST, SEASON, WORK, SourceRecord
from .normalize import date_gap_days, title_key
from .sampling import era_of, year_of

COMPLETENESS = (
    "title_ja", "title_kana", "title_romaji", "title_intl", "title_alt", "start_date", "end_date",
    "format", "season_count", "episode_count", "studio", "genre", "synopsis", "status", "relation",
    "external_id",
)


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total == 0:
        return (0.0, 1.0)
    p = successes / total
    d = 1 + z * z / total
    centre = p + z * z / (2 * total)
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total))
    return ((centre - half) / d, (centre + half) / d)


def ratio_row(name: str, ok: int, total: int) -> dict:
    lo, hi = wilson(ok, total)
    return {"metric": name, "ok": ok, "total": total, "value": round(ok / total, 4) if total else None,
            "ci95_low": round(lo, 4), "ci95_high": round(hi, 4)}


def productions(records: dict[str, SourceRecord]) -> list[SourceRecord]:
    return [r for r in records.values() if r.level == WORK]


def catalogue_size(records: Records) -> list[dict]:
    rows = []
    for provider, rs in sorted(records.items()):
        counts = Counter((r.level, r.format, era_of(year_of(r))) for r in rs.values())
        rows += [{"provider": provider, "level": lv, "format": f, "era": e, "records": n}
                 for (lv, f, e), n in sorted(counts.items())]
    return rows


def yearly_size(records: Records) -> list[dict]:
    rows = []
    for provider, rs in sorted(records.items()):
        counts = Counter(year_of(r) for r in productions(rs) if year_of(r))
        rows += [{"provider": provider, "year": y, "records": n} for y, n in sorted(counts.items())]
    return rows


def has_attribute(r: SourceRecord, name: str) -> bool:
    if name == "start_date":  # a bare year is not enough for a release calendar
        a = r.first(name)
        return bool(a) and a.qualifier == "day"
    return r.first(name) is not None


def completeness(records: Records, detailed_tvmaze: set[str]) -> list[dict]:
    """Share of productions with each attribute, by provider, format and era.

    TVmaze titles, seasons and episode counts need a detail call, so TVmaze is measured only on
    the shows for which that call was made.
    """
    rows = []
    for provider, rs in sorted(records.items()):
        items = productions(rs)
        if provider == "tvmaze" and detailed_tvmaze:
            items = [r for r in items if r.source_id in detailed_tvmaze]
        groups: dict[tuple[str, str], list[SourceRecord]] = defaultdict(list)
        for r in items:
            era = era_of(year_of(r))
            for key in {("all", "all"), (r.format, "all"), ("all", era), (r.format, era)}:
                groups[key].append(r)
        for (fmt, era), members in sorted(groups.items()):
            for name in COMPLETENESS:
                n = sum(has_attribute(r, name) for r in members)
                rows.append({"provider": provider, "format": fmt, "era": era, "attribute": name,
                             "records": len(members), "with_value": n, "share": round(n / len(members), 4)})
    return rows


def split_half(key: str) -> str:
    """Deterministic development/test split; thresholds may only be tuned on 'dev'."""
    return "dev" if hashlib.sha256(key.encode()).digest()[0] % 2 else "test"


def silver_evaluation(records: Records, left: str, right: str, limit_right: set[str] | None = None):
    """Hide all identifiers, match by title and date, and compare with Wikidata's stated ids.

    ``left`` must be wikidata. Returns metric rows and every contradiction for inspection.
    """
    truth: dict[str, set[str]] = defaultdict(set)
    stated: dict[str, set[str]] = defaultdict(set)  # includes ids absent from our copy of the source
    for r in productions(records[left]):
        for a in r.attributes:
            if a.name == "external_id" and a.qualifier == right and a.value in records[right]:
                truth[r.source_id].add(a.value)
    claimed: dict[str, set[str]] = defaultdict(set)
    for r in records[left].values():
        for a in r.attributes:
            if a.name == "external_id" and a.qualifier == right:
                stated[r.source_id].add(a.value)
                claimed[a.value].add(r.source_id)
    a = [build_candidate(r) for r in records[left].values()]
    b = [build_candidate(r) for r in records[right].values() if r.level != BROADCAST]
    links = PairMatcher(a, b, use_direct_ids=False, use_shared_ids=False).run()
    auto = {(l.a[1], l.b[1]) for l in links if l.status == AUTO and l.relation == SAME}
    review = {(l.a[1], l.b[1]) for l in links if l.status != AUTO}
    pairs = [(q, v) for q, vs in truth.items() for v in vs if limit_right is None or v in limit_right]
    rows, wrong = [], []
    for part in ("dev", "test"):
        # A prediction is judged as soon as either end has a stated id. Requiring both ends
        # hides contradictions and yields a spurious 100 %.
        judged = [(q, v) for q, v in auto if split_half(v) == part and (q in stated or v in claimed)]
        good = [p for p in judged if p[1] in truth[p[0]]]
        rows.append({"pair": f"{left}-{right}", "split": part, **ratio_row("auto_agreement_with_stated_ids", len(good), len(judged))})
        wrong += [(part, *p) for p in judged if p[1] not in truth[p[0]]]
        mine = [p for p in pairs if split_half(p[1]) == part]
        rows.append({"pair": f"{left}-{right}", "split": part,
                     **ratio_row("auto_recall", sum(p in auto for p in mine), len(mine))})
        rows.append({"pair": f"{left}-{right}", "split": part,
                     **ratio_row("auto_or_review_recall", sum(p in auto or p in review for p in mine), len(mine))})
    return rows, sorted(wrong)


LONG_RUN_DAYS = 366


def _scope_evidence(show: SourceRecord, item: SourceRecord) -> str:
    """Which end dates back the claim that both records cover the same episodes."""
    start, end, item_end = show.first("start_date"), show.first("end_date"), item.first("end_date")
    if end and item_end:
        return "both_ends"
    if item_end:
        return "tvmaze_open"
    if not end:
        return "no_ends"
    long_run = start and date_gap_days(start.value, end.value) > LONG_RUN_DAYS
    return "wikidata_open_tvmaze_long" if long_run else "wikidata_open_tvmaze_short"


def scope_risk(records: Records, links, reviews: list[dict]) -> tuple[list[dict], list[dict]]:
    """Automatic TVmaze-Wikidata links whose scope (one season or the whole run) is unproven.

    Returns every link by the end dates available, and the list for the pattern behind the known
    errors. ``hint`` only orders the manual review: it has not been validated.
    """
    verdicts = {frozenset((r["record_a"], r["record_b"])): r["verdict"]
                for r in reviews if r["round"] == "3-random"}
    tied: dict[str, set[str]] = defaultdict(set)
    same = []
    for link in links:
        ends = dict((link.a, link.b))
        if ends.keys() == {"tvmaze", "wikidata"}:
            tied[ends["tvmaze"]].add(ends["wikidata"])
            if link.status == AUTO and link.relation == SAME:
                same.append((ends["tvmaze"], ends["wikidata"], link))
    counts, reviewed, failed, listed = Counter(), Counter(), Counter(), []
    for show_id, item_id, link in same:
        show, item = records["tvmaze"][show_id], records["wikidata"][item_id]
        pattern = _scope_evidence(show, item)
        verdict = verdicts.get(frozenset((show_id, item_id)), "")
        counts[pattern] += 1
        reviewed[pattern] += bool(verdict)
        failed[pattern] += verdict not in ("", "correct")
        if pattern != "wikidata_open_tvmaze_long":
            continue
        levels = {records["wikidata"][q].level for q in tied[show_id] - {item_id}}
        seasons = item.first("season_count")
        if WORK in levels:
            hint = "another_item_on_same_show"
        elif SEASON in levels or (seasons and seasons.value != "1"):
            hint = "item_declares_several_seasons"
        else:
            hint = "no_evidence"
        listed.append({"tvmaze_id": show_id, "wikidata_id": item_id, "format": item.format,
                       "direct_id": int("direct_id" in link.method), "hint": hint, "round3_verdict": verdict})
    table = [{"evidence": p, "links": n, "reviewed_round3": reviewed[p], "not_correct": failed[p]}
             for p, n in sorted(counts.items())]
    return table, sorted(listed, key=lambda r: (r["hint"], int(r["tvmaze_id"]), r["wikidata_id"]))


def input_manifest(records: Records) -> dict:
    """Fingerprint of the source data and tools, to tell a changed input from a changed result."""
    sources = {}
    for provider, rs in sorted(records.items()):
        digest = hashlib.sha256()
        for sid in sorted(rs):
            r = rs[sid]
            facts = sorted(json.dumps([a.name, a.value, a.lang, a.qualifier]) for a in r.attributes)
            digest.update(json.dumps([sid, r.level, r.format, facts]).encode())
        dates = sorted(r.retrieved_at for r in rs.values())
        sources[provider] = {"records": len(rs), "dataset_versions": sorted({r.dataset_version for r in rs.values()})[:5],
                             "retrieved_from": dates[0], "retrieved_to": dates[-1], "content_sha256": digest.hexdigest()}
    return {"sources": sources, "python": platform.python_version(),
            "packages": {name: version(name) for name in ("httpx", "rapidfuzz")}}


def agreement(records: Records, links) -> list[dict]:
    """How often linked records say the same thing."""
    stats: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for l in links:
        if l.status != AUTO or l.relation != SAME:
            continue
        x, y = records[l.a[0]][l.a[1]], records[l.b[0]][l.b[1]]
        pair = "-".join(sorted((x.provider, y.provider)))
        dx, dy = x.first("start_date"), y.first("start_date")
        if dx and dy and dx.qualifier == dy.qualifier == "day":
            gap = date_gap_days(dx.value, dy.value)
            stats[pair, "start_date_exact"][gap == 0] += 1
            stats[pair, "start_date_within_7d"][gap <= 7] += 1
        dx, dy = x.first("end_date"), y.first("end_date")
        if dx and dy and dx.qualifier == dy.qualifier == "day":
            stats[pair, "end_date_within_7d"][date_gap_days(dx.value, dy.value) <= 7] += 1
        for name in ("episode_count", "season_count", "format"):
            ax, ay = x.first(name), y.first(name)
            if ax and ay:
                stats[pair, name][ax.value == ay.value] += 1
        jx, jy = ({title_key(v) for v in r.values("title_ja")} for r in (x, y))
        if jx and jy:
            stats[pair, "title_ja"][bool(jx & jy)] += 1
    return [{"pair": p, **ratio_row(n, c[True], c.total())} for (p, n), c in sorted(stats.items())]


def duplicates(records: Records) -> list[dict]:
    """Productions of one source sharing title, format and start date."""
    rows = []
    for provider, rs in sorted(records.items()):
        groups = defaultdict(set)
        items = productions(rs)
        for r in items:
            start = r.first("start_date")
            for t in {title_key(v) for n in ("title_ja", "title_intl") for v in r.values(n)}:
                if t and start:
                    groups[t, r.format, start.value].add(r.source_id)
        dup = {frozenset(g) for g in groups.values() if len(g) > 1}
        extra = len(set().union(*dup)) - len(dup) if dup else 0
        rows.append({"provider": provider, "productions": len(items), "duplicate_groups": len(dup),
                     "surplus_records": max(extra, 0), "share": round(max(extra, 0) / len(items), 4)})
    return rows


def query_performance(path: Path, repeats: int = 200) -> list[dict]:
    """Latency of the reads a catalogue service would need."""
    with closing(sqlite3.connect(path)) as conn:
        ids = [r[0] for r in conn.execute("SELECT entity_id FROM entity ORDER BY entity_id LIMIT ?", (repeats,))]
        keys = [r[0] for r in conn.execute("SELECT key FROM title_index ORDER BY key LIMIT ?", (repeats,))]
        cases = {
            "entity_with_all_facts": ("SELECT * FROM fact WHERE entity_id=?", ids),
            "exact_title_lookup": ("SELECT entity_id FROM title_index WHERE key=?", keys),
            "external_id_lookup": ("SELECT entity_id FROM fact WHERE name='external_id' AND value=?", keys),
            "substring_title_scan": ("SELECT entity_id FROM title_index WHERE key LIKE '%'||?||'%'", keys[:30]),
        }
        rows = []
        for name, (sql, args) in cases.items():
            times = []
            for arg in args:
                t = time.perf_counter()
                conn.execute(sql, (arg,)).fetchall()
                times.append((time.perf_counter() - t) * 1000)
            times.sort()
            rows.append({"query": name, "runs": len(times), "median_ms": round(statistics.median(times), 3),
                         "p95_ms": round(times[int(len(times) * 0.95) - 1], 3)})
    return rows
