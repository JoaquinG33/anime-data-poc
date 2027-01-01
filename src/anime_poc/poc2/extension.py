"""Runner of the extension of the second PoC: real data of Annict, unified catalogue and long-term upkeep.

Everything is written to ``results/poc2/extension``. The published tables of the PoC stay as they were.
See docs/poc2/PLAN_EXTENSION.md and docs/poc2/EXTENSION.md.
"""

from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from ..catalog import Records
from ..report import read_csv, write_csv
from ..evaluation import ratio_row
from ..normalize import title_key
from ..store import SourceStore
from ..config import data_dir
from . import annict_audit, annict_quality, catalogue_db, competitive, costs, formats, maintenance, merge_eval, merges
from . import identify as idf
from . import identify_eval, references, resilience, run, sync, unify
from . import season_coverage as sc

OUT = run.OUT / "extension"


class Inputs:
    """Loaded once and shared by the steps."""

    def __init__(self, records: Records) -> None:
        self.records = records
        self.baseline = {p: records[p] for p in ("madb", "wikidata")}
        self.annict = records.get("annict", {})
        self.ids = references.load_id_map(run._root() / "arm.json")
        self.listings = references.load_listings(run._root() / "syoboi.json")
        self.tids: dict[str, set[str]] = defaultdict(set)
        for qid, tid in run._read_json("wikidata_tids.json"):
            self.tids[qid].add(tid)
        self.links = run._read_json("series_links.json")
        self.ordinals = idf.ordinals_of(self.links)
        self.sources = unify.with_syoboi_ids({**self.baseline, "annict": self.annict}, self.tids)
        self._catalogue: unify.Catalogue | None = None

    @property
    def catalogue(self) -> unify.Catalogue:
        """Built from scratch, without memory of earlier ids: the same input must always give the same catalogue."""
        if self._catalogue is None:
            self._catalogue = unify.build(self.sources, self.ordinals)
        return self._catalogue

    def entries(self) -> list[formats.Entry]:
        entries = formats.load_entries(run._root() / "rivals.json")
        formats.classify(entries)
        return entries


def write(name: str, rows: list[dict]) -> None:
    if rows:
        write_csv(OUT / f"{name}.csv", rows)


# --- X4 -------------------------------------------------------------------------------------------

def _pattern(row: dict, fmt: str, answer: idf.Answer) -> str:
    """Why did the first rule propose another work? One cause per row, from the most evident one."""
    if fmt in ("movie", "ova"):
        return "film_or_ova_for_a_tv_season"
    if row["how"] == "same_beginning" or answer.why == "beginning":
        return "only_the_brand_in_common"
    if answer.why == "side_work":
        return "announced_side_work"
    if answer.why == "new_version":
        return "remake_or_new_version"
    return "free_subtitle_read_as_a_sequel"


def identification(data: Inputs) -> dict:
    table = read_csv(run.OUT / "season_table.csv")
    index = sc.SeasonIndex(data.baseline, data.tids)
    listings, facts = sc.tv_listings(data.listings), idf.facts_of(data.baseline)
    answers = {n: idf.classify(listings, index, data.ids, ordinals=data.ordinals, facts=facts, revision=n)
               for n in (1, 2)}
    known = {r["tid"] for r in read_csv(run.LABELS / "season_labels_v2.csv")}
    labels = {(r["tid"], r["source_id"]): r["relation"] for r in read_csv(run.LABELS / "identify_labels.csv")}
    rounds = {1: identify_eval.draw(table, known), 2: identify_eval.draw_rest(table, known)}
    samples = [("round_1", rounds[1], 1, "validation"), ("round_1", rounds[1], 2, "seen_during_development"),
               ("round_2", rounds[2], 1, "validation"), ("round_2", rounds[2], 2, "validation"),
               ("rounds_1_and_2", rounds[1] + rounds[2], 1, "validation")]
    rows = [{"sample": name, "revision_of_second_rule": revision, "role_of_sample": role, **row}
            for name, part, revision, role in samples
            for row in identify_eval.score(part, answers[revision], labels)]
    write("identify_validation", rows)

    formats = {(p, sid): r.format for p, rs in data.baseline.items() for sid, r in rs.items()}
    wrong = [r for r in rounds[1] + rounds[2] if r["class"] == sc.SERIES and labels[r["tid"], r["source_id"]] == "wrong"]
    wrong += [r for r in table if r["tid"] in {x["tid"] for x in read_csv(run.LABELS / "season_labels_v2.csv")
                                               if x["proposal"] == "wrong"}]
    causes = Counter()
    for r in wrong:
        a = answers[1][r["tid"]]
        if a.kind not in idf.ASSERTED:
            now = "abstains"
        else:  # another record is not enough: it must be a right one
            same = (a.known.provider, a.known.id) == (r["provider"], r["source_id"])
            now = "asserts_the_same_wrong_work" if same else "asserts_another_work:" + labels.get((r["tid"], a.known.id), "unlabelled")
        causes[_pattern(r, formats[r["provider"], r["source_id"]], a), now] += 1
    write("identify_patterns", [{"pattern": p, "second_rule": now, "wrong_works_of_first_rule": n}
                                for (p, now), n in sorted(causes.items())])

    moved = Counter()
    for r in table:
        moved[sc.era(int(r["year"])), r["class"], answers[2][r["tid"]].kind] += 1
    write("identify_effect", [{"era": e, "first_rule": old, "second_rule": new, "seasons": n}
                              for (e, old, new), n in sorted(moved.items())])
    pick = lambda sample, rev, metric: next(  # noqa: E731
        r["value"] for r in rows if (r["sample"], r["revision_of_second_rule"], r["rule"], r["metric"])
        == (sample, rev, "second", metric))
    return {"wrong_works_of_first_rule": len(wrong),
            "revision_1_rounds_1_and_2": pick("rounds_1_and_2", 1, "asserted_work_is_right"),
            "revision_2_round_2": pick("round_2", 2, "asserted_work_is_right"),
            "revision_2_round_2_exact": pick("round_2", 2, "asserted_answer_is_right")}


# --- X1 and X2 --------------------------------------------------------------------------------------

def annict(data: Inputs) -> dict:
    raw, copy = annict_audit.read_cache(data_dir() / "cache" / "annict")
    copy |= {"stored_works": len(data.annict), "ids_of_the_public_map": len(data.ids.annict),
             "ids_of_the_public_map_not_found": len(data.ids.annict - data.annict.keys())}
    recent = [x for x in data.listings if x.category in {"1", "10"} and x.year and x.month]
    matched = annict_quality.match(recent, data.annict, data.ids)
    entries = data.entries()
    annict_audit.mark_real(entries, data.records, data.ids, data.annict)
    write("annict_formats", formats.coverage(entries))
    write("annict_completeness", annict_audit.completeness(data.annict))
    write("annict_by_year", annict_audit.by_year(data.annict))
    write("annict_presence_tv", annict_audit.presence_tv(data.listings, matched))
    write("annict_reruns", annict_audit.reruns(raw))
    pairs = [(data.sources[t.a[0]][t.a[1]], data.sources[t.b[0]][t.b[1]]) for t in data.catalogue.ties
             if t.a[0] == "annict" and t.relation == "same_as" and t.status == "auto"]
    write("annict_agreement", annict_audit.agreement(pairs))
    wrong_ids, _ = annict_audit.external_ids(data.annict, data.ids, references.load_rivals(run._root() / "rivals.json"),
                                             data.catalogue.ties)
    write("annict_defects", [{"subject": name, **row} for name, rows in (
        ("titles", annict_audit.titles(data.annict, pairs)), ("external_ids", wrong_ids),
        ("scope", annict_audit.scope(data.annict, data.listings, data.ids, matched)),
        ("duplicates", annict_audit.duplicates(data.annict)),
        ("presence", annict_audit.absent_by_id(data.listings, matched, data.annict, 2020)),
        ("relations", annict_audit.relations(data.annict, data.catalogue))) for row in rows])
    return copy


# --- X3 -------------------------------------------------------------------------------------------

def _agreement_with_listings(data: Inputs) -> list[dict]:
    """Evidence for ``unify.PRIORITY``: which source agrees most with the list used to measure, on units with several."""
    matched = annict_quality.match(sc.tv_listings(data.listings), data.annict, data.ids)
    by_annict = {r.source_id: x for x in sc.tv_listings(data.listings) if (m := matched.get(x.tid)) for r in (m[0],)}
    c: Counter = Counter()
    for u in data.catalogue.units:
        x = next((by_annict[sid] for p, sid in u.nodes if p == "annict" and sid in by_annict), None)
        if x is None or len(u.nodes) < 2:
            continue
        for p, sid in u.nodes:
            r = data.sources[p][sid]
            if (s := r.first("start_date")) and len(s.value) >= 7:
                c.update({("start_date", p, "n"): 1, ("start_date", p, "ok"): int(s.value[:7] == f"{x.year}-{x.month:02}")})
            if (e := r.first("episode_count")) and x.episodes >= 5 and x.end_year:
                c.update({("episode_count", p, "n"): 1, ("episode_count", p, "ok"): int(int(e.value) == x.episodes)})
            if (s := r.first("end_date")) and len(s.value) >= 7 and x.end_year and x.end_month:
                c.update({("end_date", p, "n"): 1, ("end_date", p, "ok"): int(s.value[:7] == f"{x.end_year}-{x.end_month:02}")})
            if names := r.values("title_ja") or r.values("title_alt"):
                c.update({("title_ja", p, "n"): 1, ("title_ja", p, "ok"): int(title_key(names[0]) == title_key(x.title))})
            c.update({("format", p, "n"): 1, ("format", p, "ok"): int(r.format == "tv")})
    return [{"field": f, "source": p, **ratio_row("agrees_with_the_list", c[f, p, "ok"], c[f, p, "n"])}
            for f, p in sorted({k[:2] for k in c})]


def _rebuilt(path: Path, sources: Records, ordinals: dict[str, int], registries: tuple = ()) -> str:
    c = unify.build(sources, ordinals, *registries)
    catalogue_db.write(path, c, unify.queue(c))
    return catalogue_db.fingerprint(path)


def unified(data: Inputs) -> dict:
    c, path = data.catalogue, data_path("catalogue.sqlite")
    doubts = unify.queue(c)
    catalogue_db.write(path, c, doubts)
    first = catalogue_db.fingerprint(path)
    again, updated = data_path("catalogue-again.sqlite"), data_path("catalogue-updated.sqlite")
    with ProcessPoolExecutor(2) as pool:  # other processes: inside one, the order of the sets hides differences between runs
        scratch = pool.submit(_rebuilt, again, data.sources, data.ordinals)
        update = pool.submit(_rebuilt, updated, data.sources, data.ordinals, catalogue_db.registries(path))
        same = {"identical_from_scratch": scratch.result() == first, "identical_when_updated_without_news": update.result() == first}
    size = path.stat().st_size
    again.unlink()
    updated.unlink()

    units = [u for u in c.units if not u.division]
    year = lambda u: int(s.value[:4]) if (s := u.value("start_date")) else 0  # noqa: E731
    fmt = lambda u: f.value if (f := u.value("format")) else "unknown"  # noqa: E731
    slices = {"all": units, "since_2020": [u for u in units if 2020 <= year(u) <= 2026]}
    slices |= {f"since_2020:{f}": [u for u in slices["since_2020"] if fmt(u) == f] for f in ("tv", "movie", "ova", "ona", "special")}
    slices["2005-2019"] = [u for u in units if 2005 <= year(u) < 2020]
    slices["before_2005"] = [u for u in units if 0 < year(u) < 2005]
    write("unified_completeness", [{"units": name, **ratio_row(metric, sum(map(test, us)), len(us))}
                                   for name, us in slices.items() for metric, test in (
        ("title_type_and_day", lambda u: not u.missing), ("title", lambda u: "title" not in u.missing),
        ("format", lambda u: "format" not in u.missing), ("premiere_day", lambda u: "premiere_day" not in u.missing),
        ("premiere_quarter_at_least", lambda u: _quarter(u)), ("two_or_more_sources", lambda u: len(u.nodes) > 1),
        ("serious_conflict", lambda u: any(x in maintenance.SERIOUS for x in u.conflicts)), ("in_a_series", lambda u: bool(u.series)))])
    mixes = Counter(("since_2020" if 2020 <= year(u) <= 2026 else "rest", "+".join(sorted(n[0] for n in u.nodes))) for u in units)
    write("unified_sources", [{"period": a, "sources": b, "units": n} for (a, b), n in sorted(mixes.items())])
    write("unified_conflicts", [{"field": a, "kind": b, "units": n} for (a, b), n in
                                sorted(Counter(x for u in units for x in u.conflicts).items())])
    write("unified_links", [{"other_source": b, "relation": rel, "status": s, "method": m, "links": n} for (b, rel, s, m), n in sorted(
        Counter((t.b[0] if t.a[0] == "annict" else "madb-wikidata", t.relation, t.status, t.method.split(":")[0]) for t in c.ties).items())])
    write("unified_doubts", [{"reason": r, "pairs": n} for r, n in Counter(
        r.split(" ")[0] if r.startswith("format ") else r for t in doubts for r in t.reasons).most_common()])
    write("unified_priority", _agreement_with_listings(data))
    write("unified_cross_check", merge_eval.cross_check(c, data.sources, run._read_json("rivals.json")["data"]))
    facts = [f for u in c.units for f in u.facts]
    traced = sum(bool(f.node[0] and f.attribute.source_field and f.attribute.license_id) for f in facts)
    out = {"units": len(units), "divisions": len(c.units) - len(units), "series": len(c.series), "values": len(facts),
           "values_with_provider_field_and_licence": traced, "doubts": len(doubts), "megabytes": round(size / 1e6, 1),
           "fingerprint": first, **same}
    if (labels := run.LABELS / "merge_labels.csv").exists():
        rows = read_csv(labels)
        pairs = {((r["provider"], r["source_id"]), (r["other_provider"], r["other_id"])): r["relation"] for r in rows}
        drawn = [(r["stratum"], (r["provider"], r["source_id"])) for r in read_csv(run.LABELS / "merge_sample.csv")]
        score = merge_eval.score(drawn, c, pairs)
        write("unified_validation", score)
        out["joined_pairs_are_right"] = next(r["value"] for r in score if r["stratum"] == "joined")
    return out


def _quarter(u: unify.Unit) -> bool:
    start = u.value("start_date")
    return bool(start and start.qualifier in ("day", "month")) or any(
        f.attribute.name == "note_flag" and f.attribute.qualifier == "broadcast_quarter" for f in u.facts)


# --- X5 -------------------------------------------------------------------------------------------

def failures(data: Inputs) -> dict:
    """On a copy of the real records of Annict, in a temporary folder."""
    def renamed() -> object:
        from ..providers.annict import AnnictProvider

        return AnnictProvider().parse_work({"id": 1, "name": "renamed fields"}, resilience.AT)

    rows = resilience.run_all(data.annict, renamed)
    write("resilience", rows)
    return {"scenarios": len(rows), "passed": sum(r["passed"] for r in rows), "records": len(data.annict)}


# --- X6 -------------------------------------------------------------------------------------------

FIRST_MONTH = 2026 * 12  # January 2026


def real_year(data: Inputs) -> dict:
    rows, state = maintenance.replay(data.sources, data.ordinals, FIRST_MONTH)
    write("maintenance_replay", rows)
    return _year(rows) | {"start_queue": len(state.asked) - sum(r["new_doubts"] for r in rows)}


def _year(rows: list[dict]) -> dict:
    return {k: sum(r[k] for r in rows) for k in rows[0] if k not in ("month", "units", "seconds")} | {
        "units_at_the_end": rows[-1]["units"], "slowest_month_seconds": max(r["seconds"] for r in rows)}


SHIFTS = [d * sign for d in (1, 7, 30, 730, 1461) for sign in (1, -1)]  # days. The only two real contradictions moved years


CORE = ("title_ja", "start_date", "end_date", "episode_count", "season_count")  # what a wrong record would show


def _real_changes() -> list[dict]:
    """The last year of the sampled items, separating what contradicts the old value from what only makes it more exact."""
    now, old = (run.wikidata_entities.records_of(run._read_json(f"history-{d}.json")) for d in (0, 365))
    changed, common = run.sync.compare(old, now).changed, len(old.keys() & now.keys())
    kinds: dict[str, Counter] = defaultdict(Counter)
    works: Counter = Counter()
    for change in changed.values():
        seen = set()
        for name, (before, after) in change.items():
            gone = {v[0] for v in before} - {v[0] for v in after}
            kind = ("only_added" if not gone else
                    "more_exact" if name.endswith("date") and all(any(b.startswith(g) for b, *_ in after) for g in gone) else
                    "contradicted_or_lost")
            kinds[name][kind] += 1
            seen.add(kind)
            if kind == "contradicted_or_lost" and name in CORE:
                seen.add("contradicted_core_field")
        works.update(seen)
    return [{"field": name, **ratio_row(kind, n, common)} for name, c in (("any", works), *sorted(kinds.items()))
            for kind, n in sorted(c.items())]


def _rates(data: Inputs) -> maintenance.Rates:
    changes = _real_changes()
    write("wikidata_change_kinds", changes)
    replaced = {r["field"]: r["value"] for r in changes if r["metric"] == "contradicted_or_lost" and r["field"] not in ("any", "note_flag", "external_id")}
    gone = [m for m in run._read_json("extension/merges.json") if m["at"].startswith("2026")]
    rate = round(len(gone) / len(data.baseline["wikidata"]), 5)
    return maintenance.Rates(replaced, rate, rate)  # deletions were not measured: the same figure is an assumption


def invented_year(data: Inputs) -> dict:
    rates = _rates(data)
    scenarios = {"measured_rates": (rates, None), "triple_rates": (rates.times(3), None),
                 "annict_down_three_months": (rates, {"annict": {5, 6, 7}})}
    with ProcessPoolExecutor(3) as pool:  # independent of each other
        jobs = {name: pool.submit(maintenance.synthetic, data.sources, data.ordinals, FIRST_MONTH, r, SHIFTS, 2027, outage)
                for name, (r, outage) in scenarios.items()}
        years = {name: job.result()[0] for name, job in jobs.items()}
    write("maintenance_synthetic", [{"scenario": name, **row} for name, rows in years.items() for row in rows])
    write("wikidata_merges", merges.table(run._read_json("extension/merges.json"), len(data.baseline["wikidata"])))
    return {"yearly_merge_rate": rates.merged, **{name: _year(rows) for name, rows in years.items()}}


def loss(data: Inputs) -> dict:
    rows = maintenance.without(data.sources, data.catalogue, data.ordinals, 2020)
    write("loss_of_a_source", rows)
    write("loss_blind_spot", maintenance.blind_spot(data.sources, data.catalogue, FIRST_MONTH + 11))
    return {r["sources"]: r["units_lost_since_2020"] for r in rows}


def upkeep(data: Inputs) -> dict:
    """The cost model of the PoC with the volumes seen here. The minutes per task are the same assumptions as before."""
    before = costs.Volumes(**json.loads((run.OUT / "summary.json").read_text(encoding="utf-8"))["volumes"])
    replay = read_csv(OUT / "maintenance_replay.csv")
    total = lambda name: sum(int(r[name]) for r in replay)  # noqa: E731
    years = range(2020, 2026)
    kinds = Counter("tv" if r.format == "tv" else "other" for r in data.annict.values() if annict_audit.year_of(r) in years)
    changed = next(r["value"] for r in _real_changes() if (r["field"], r["metric"]) == ("any", "contradicted_core_field"))
    after = costs.Volumes(
        tv_seasons_per_year=round(kinds["tv"] / len(years), 1), other_works_per_year=round(kinds["other"] / len(years), 1),
        catalogue_records=len(data.annict) + len(data.baseline["wikidata"]),  # MADB did not change in three versions
        replaced_values_per_year=changed,
        ambiguous_structure=round((total("new_doubts") + total("new_serious_conflicts")) / total("new_units"), 4),
        backlog_links=len(unify.queue(data.catalogue)))
    rows = [{"volumes": name, "input": k, "value": getattr(v, k)} for name, v in (("before", before), ("after", after))
            for k in costs.Volumes.__slots__]
    write("cost_volumes", rows)
    table = [{"volumes": name, "scenario": s, **costs.estimate(v, a)} for name, v in (("before", before), ("after", after))
             for s, a in costs.SCENARIOS.items()]
    write("cost_scenarios", table)
    synthetic = read_csv(OUT / "maintenance_synthetic.csv")
    parts = {"real_replay": replay} | {name: [r for r in synthetic if r["scenario"] == name] for name in {r["scenario"] for r in synthetic}}
    queue = []
    for name, months in sorted(parts.items()):
        months = [{k: int(v) for k, v in r.items() if k in ("month", "new_doubts", "new_serious_conflicts", "new_units")} for r in months]
        for scenario, a in costs.SCENARIOS.items():
            for hours in (2, 5, 10):
                rows = maintenance.workload(months, after.backlog_links, a.minutes_per_review, a.minutes_per_new_season, hours)
                queue.append({"events": name, "minutes": scenario, "hours_a_week": hours, "busiest_month_hours": max(r["hours_needed"] for r in rows),
                              "hours_waiting_month_6": rows[5]["hours_waiting"], "hours_waiting_month_12": rows[-1]["hours_waiting"]})
    write("maintenance_queue", queue)
    return {name: {r["scenario"]: r["hours_week_total"] for r in table if r["volumes"] == name} for name in ("before", "after")}


# --- X7 -------------------------------------------------------------------------------------------

def rivals(data: Inputs) -> dict:
    rows, verdicts = competitive.measure(data.entries(), data.catalogue, data.sources, data.ids)
    write("competitive", rows)
    write("competitive_reading", verdicts)
    return {v["type"]: v["reading"] for v in verdicts}


STEPS: dict[str, Callable[[Inputs], dict]] = {
    "identify": identification, "annict": annict, "unified": unified, "failures": failures, "replay": real_year,
    "synthetic": invented_year, "loss": loss, "costs": upkeep, "rivals": rivals}


def execute(records: Records, only: str | None = None) -> dict:
    data, path = Inputs(records), OUT / "summary.json"
    OUT.mkdir(parents=True, exist_ok=True)
    summary = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for name, step in STEPS.items():
        if only in (None, name):
            started = time.perf_counter()
            summary[name] = step(data)
            print(json.dumps({"step": name, "seconds": round(time.perf_counter() - started, 1)}), flush=True)
            if only and path.exists():  # another step may have finished meanwhile
                summary = {**json.loads(path.read_text(encoding="utf-8")), name: summary[name]}
    path.write_text(json.dumps(dict(sorted(summary.items())), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {only: summary[only]} if only else summary


def data_path(name: str) -> Path:
    """Files with values of the sources: never inside the repository."""
    folder = run._root() / "extension"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name
