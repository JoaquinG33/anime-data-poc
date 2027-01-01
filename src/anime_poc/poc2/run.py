"""Collect the inputs of the second PoC and regenerate results/poc2. See docs/poc2/RESULTS.md."""

from __future__ import annotations

import hashlib
import json
import random
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..catalog import Records, link_all
from ..config import RESULTS_DIR, VALIDATION_DIR, data_dir
from ..evaluation import ratio_row, wilson
from ..http_client import HttpClient, mediawiki_ok
from ..matching import AUTO
from ..models import BROADCAST, WORK
from ..providers import wikidata as wd
from ..providers import wikidata_entities
from ..providers.madb import DATASETS, MadbProvider
from ..report import read_csv, write_csv
from ..store import SourceStore
from . import (
    annict_quality,
    audit_closing,
    blind_audit,
    costs,
    formats,
    model,
    references,
    review,
    season_coverage,
    structure,
    sync,
    transition,
)

OUT, LABELS = RESULTS_DIR / "poc2", VALIDATION_DIR / "poc2"
SNAPSHOT = datetime(2026, 12, 30, 12, tzinfo=UTC)  # history is measured back from here
HISTORY_DAYS, HISTORY_SAMPLE, HISTORY_SEED = (30, 365), 200, 6
MADB_VERSIONS = ("1.2.6", "1.2.7")
MADB_URL = "https://github.com/mediaarts-db/dataset/releases/download/{}/metadata{}_json.zip"
SYOBOI_ID_QUERY = "SELECT ?i ?v WHERE { ?i wdt:P11648 ?v }"
TRUE_CLASS = {"A": season_coverage.OWN, "B": season_coverage.SERIES, "C": season_coverage.UNKNOWN}


def _root() -> Path:
    return data_dir() / "poc2"


def _http(name: str, interval: float = 1.0) -> HttpClient:
    return HttpClient(_root() / "cache" / name, min_interval=interval)


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def _read_json(name: str):
    return json.loads((_root() / name).read_text(encoding="utf-8"))


# --- collect -------------------------------------------------------------------------------------

def collect_reference_lists() -> None:
    root = _root()
    with _http("syoboi", references.SYOBOI_INTERVAL) as http:
        references.save_listings(references.fetch_listings(http), root / "syoboi.json")
    with _http("maps") as http:
        http.download(references.ARM, root / "arm.json")
        http.download(references.OFFLINE_DB, root / "rivals.json")


def collect_wikidata() -> None:
    """The same ingest against the old and the new query service, plus the series qualifiers."""
    timings = []
    for name in ("v1", "v2"):
        started = time.perf_counter()
        with _http(f"wd-{name}") as http:
            store = SourceStore(_root() / f"wikidata-{name}", "wikidata")
            count = store.replace_all(wd.WikidataProvider(name, raw=True).fetch(http, _root()))
            timings.append({"service": name, "records": count, "network_requests": http.network_requests,
                            "seconds": round(time.perf_counter() - started, 1)})
    _write_json(_root() / "service_timings.json", timings)
    provider = wd.WikidataProvider("v2", raw=True)
    with _http("wd-structure") as http:
        query = lambda text: provider._query(http, text, ttl=references.FOREVER)  # noqa: E731
        ids = sorted(SourceStore(data_dir() / "sources", "wikidata").load())
        _write_json(_root() / "series_links.json", structure.fetch_series_links(query, ids))
        pairs = [(b["i"]["value"].rsplit("/", 1)[-1], b["v"]["value"]) for b in query(SYOBOI_ID_QUERY)]
    _write_json(_root() / "wikidata_tids.json", sorted(pairs))


def collect_history() -> None:
    """Sampled items as they are now and as they were N days before the snapshot."""
    population = sorted(SourceStore(data_dir() / "sources", "wikidata").load())
    ids = random.Random(HISTORY_SEED).sample(population, HISTORY_SAMPLE)
    with _http("wd-history", 0.65) as http:
        now = wikidata_entities.fetch_entities(http, ids, ttl=references.FOREVER)
        _write_json(_root() / "history-0.json", now)
        for days in HISTORY_DAYS:
            when = (SNAPSHOT - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
            past = {}
            for qid in ids:
                params = {"action": "query", "format": "json", "formatversion": "2", "titles": qid,
                          "prop": "revisions", "rvstart": when, "rvlimit": "1", "rvprop": "ids|timestamp|content",
                          "rvslots": "main"}
                page = http.fetch_json(wikidata_entities.API, params=params, ttl=references.FOREVER,
                                       valid=mediawiki_ok)["query"]["pages"][0]
                revisions = page.get("revisions")
                past[qid] = json.loads(revisions[0]["slots"]["main"]["content"]) if revisions else None
            _write_json(_root() / f"history-{days}.json", past)


def collect_fallback() -> None:
    """The road without SPARQL (names and scope), and the repair of the new service's damaged text."""
    now = _read_json("history-0.json")
    named = {v["id"] for e in now.values() for p in wd.ENTITY_PROPERTIES for v in wikidata_entities.best_values(e, p)}
    v2 = SourceStore(_root() / "wikidata-v2", "wikidata").load()
    with _http("wd-search") as http:
        names = wikidata_entities.fetch_entities(http, named, props="labels", ttl=references.FOREVER)
        scope = wikidata_entities.search_scope(http, ttl=references.FOREVER)
        damaged = sorted(wikidata_entities.damaged(v2))
        repaired = wikidata_entities.repair(http, v2, ttl=references.FOREVER)
    SourceStore(_root() / "wikidata-v2-repaired", "wikidata").replace_all(v2.values())
    _write_json(_root() / "fallback.json", {
        "names": names, "scope": sorted(set().union(*scope.values())), "damaged": damaged,
        "repaired": sorted(repaired)})


def collect_madb() -> None:
    provider = MadbProvider()
    with _http("madb") as http:
        for version in MADB_VERSIONS:
            assets = {f"metadata{d}_json.zip": MADB_URL.format(version, d) for d in DATASETS}
            rows = [provider.parse_production(row, fmt, version, "-") for d, fmt in DATASETS.items()
                    for row in provider._load(http, _root() / "madb", assets, version, d)]
            SourceStore(_root() / f"madb-{version}", "madb").replace_all(rows)


def collect_transition() -> None:
    _write_json(_root() / "transition_timings.json", transition.collect(_root() / "transition"))


STEPS = {"lists": collect_reference_lists, "wikidata": collect_wikidata, "history": collect_history,
         "fallback": collect_fallback, "madb": collect_madb, "transition": collect_transition}


# --- evaluate ------------------------------------------------------------------------------------

def coverage(records: Records) -> tuple[list[dict], list[dict]]:
    tids = defaultdict(set)
    for qid, tid in _read_json("wikidata_tids.json"):
        tids[qid].add(tid)
    listings = references.load_listings(_root() / "syoboi.json")
    ids = references.load_id_map(_root() / "arm.json")
    baseline = {p: records[p] for p in ("madb", "wikidata")}
    table = season_coverage.season_table(listings, baseline, tids, ids)
    rivals = season_coverage.rival_coverage(references.load_rivals(_root() / "rivals.json"), baseline, ids)
    return table, rivals


def format_tables(records: Records, annict: Records | None = None) -> dict[str, list[dict]]:
    """Closing of E2. ``other_formats.csv`` keeps the first measurement, over the same entries."""
    entries = formats.load_entries(_root() / "rivals.json")
    formats.classify(entries)
    real = {"mal": {i for r in annict.values() for i in annict_quality.ids_of(r, "myanimelist")}} if annict else None
    formats.mark_presence(entries, records, references.load_id_map(_root() / "arm.json"), real)
    truth = {r["mal_id"]: r["true_origin"] for r in read_csv(LABELS / "format_origin_labels.csv")}
    judged = Counter((e.origin, truth[i]) for e in formats.universe(entries) for i in e.mal if i in truth)
    return {
        "formats_refined": formats.coverage(entries), "formats_gap_causes": formats.gap_causes(entries),
        "formats_origin_evidence": formats.evidence_table(entries),
        "formats_origin_check": [
            *({"checked_against": "blind_labels_ai_agent", "origin": a, "truth": b, "entries": n}
              for (a, b), n in sorted(judged.items())),
            *({"checked_against": "wikidata_country", "origin": x["origin"], "truth": x["wikidata_country"],
               "entries": x["entries"]} for x in formats.country_check(entries, records))]}


def review_tables(records: Records, table: list[dict], rows: list[dict], who: str) -> dict[str, list[dict]]:
    """The four separate results of the season review: identification, errors, coverage and time."""
    classes = {r["tid"]: r["class"] for r in season_coverage.review_sample(table)}
    if found := review.problems(rows, classes):
        raise ValueError("the review sheet needs corrections:\n" + "\n".join(found))
    rows = review.answered(rows)
    known = set().union(*(records[p].keys() for p in ("wikidata", "madb")))
    other = lambda r: (r.get("other_record") or "").rsplit("/", 1)[-1].strip()  # noqa: E731
    population = Counter(r["class"] for r in table if r["year"] >= 2020)
    parts = {"identification": review.identification(rows, classes), "errors": review.errors(rows, classes),
             "coverage": review.effective_coverage(rows, classes, population,
                                                   lambda r: not other(r) or other(r) in known),
             "times": review.times(rows, classes)}
    return {f"review_{name}": [{"reviewer": who, **x} for x in part] for name, part in parts.items()}


def label_check(table: list[dict], labels: list[dict]) -> tuple[list[dict], dict]:
    """Accuracy per class in the labelled sample, and the season share corrected by those errors."""
    current = {r["tid"]: r["class"] for r in table}
    rows, share_low, share, share_high = [], 0.0, 0.0, 0.0
    recent = Counter(r["class"] for r in table if r["year"] >= 2020)
    total = sum(recent.values())
    for kind in TRUE_CLASS.values():
        sample = [x for x in labels if current.get(x["tid"]) == kind]
        right = sum(TRUE_CLASS[x["true_class"]] == kind for x in sample)
        own = sum(x["true_class"] == "A" for x in sample)
        rows.append(ratio_row(f"correct_{kind}", right, len(sample)))
        low, high = wilson(own, len(sample))
        weight = recent[kind] / total
        share, share_low, share_high = (share + weight * own / len(sample), share_low + weight * low,
                                        share_high + weight * high)
    return rows, {"season_share_corrected": round(share, 4), "low": round(share_low, 4), "high": round(share_high, 4)}


def change_rates() -> list[dict]:
    now = wikidata_entities.records_of(_read_json("history-0.json"))
    out = []
    for days in HISTORY_DAYS:
        raw = _read_json(f"history-{days}.json")
        old = wikidata_entities.records_of(raw)
        delta = sync.compare(old, now)
        n = len(old.keys() & now.keys())

        def replaced(change) -> bool:
            before, after = (set(map(tuple, side)) for side in change)
            return bool(before - after)

        attributes = Counter(name for c in delta.changed.values() for name in c)
        lost = Counter(name for c in delta.changed.values() for name, change in c.items() if replaced(change))
        beyond_ids = sum(bool(c.keys() - {"external_id"}) for c in delta.changed.values())
        rows = [("created_since", len(raw) - sum(v is not None for v in raw.values()), len(raw)),
                ("any_used_value_changed", len(delta.changed), n),
                ("changed_beyond_external_ids", beyond_ids, n),
                ("some_value_replaced_or_lost",
                 sum(any(map(replaced, c.values())) for c in delta.changed.values()), n)]
        rows += [(f"changed:{a}", k, n) for a, k in attributes.most_common()]
        rows += [(f"replaced_or_lost:{a}", k, n) for a, k in lost.most_common()]
        out += [{"days": days, **ratio_row(*row)} for row in rows]
    return out


def service_comparison() -> list[dict]:
    root = _root()
    stores = {n: SourceStore(root / f"wikidata-{n}", "wikidata").load() for n in ("v1", "v2", "v2-repaired")}
    fallback = _read_json("fallback.json")
    sample = wikidata_entities.records_of(_read_json("history-0.json"), fallback["names"])
    pairs = [("new_service", stores["v1"], stores["v2"]), ("new_service_repaired", stores["v1"], stores["v2-repaired"]),
             ("entity_api_on_sample", {q: r for q, r in stores["v1"].items() if q in sample}, sample)]
    madb = {v: SourceStore(root / f"madb-{v}", "madb").load() for v in MADB_VERSIONS}
    current = {k: r for k, r in SourceStore(data_dir() / "sources", "madb").load().items() if r.level != BROADCAST}
    pairs += [("madb_1.2.6_to_1.2.7", *madb.values()), ("madb_1.2.7_to_current", madb["1.2.7"], current)]
    out = []
    for name, a, b in pairs:
        left, right = ({(sid, n, v) for sid, r in side.items() for n, vs in sync.values_of(r).items() for v in vs}
                       for side in (a, b))
        delta = sync.compare(a, b)
        out.append({"comparison": name, "records_a": len(a), "records_b": len(b), "added": len(delta.added),
                    "removed": len(delta.removed), "changed": len(delta.changed),
                    "values_equal": round(len(left & right) / len(left | right), 6)})
    scope, known = set(fallback["scope"]), stores["v1"].keys()
    out.append({"comparison": "scope_from_search_index", "records_a": len(known), "records_b": len(scope),
                "added": len(scope - known), "removed": len(known - scope), "changed": 0,
                "values_equal": round(len(scope & known) / len(scope | known), 6)})
    return out


def volumes(records: Records, table: list[dict], rates: list[dict], placed: Counter) -> costs.Volumes:
    """2020-2025: complete years only."""
    years = range(2020, 2026)
    seasons = sum(r["year"] in years for r in table) / len(years)
    others = sum(e["year"] in years and bool(e["mal"] and e["anilist"]) and e["type"] in ("MOVIE", "OVA", "ONA", "SPECIAL")
                 for e in references.load_rivals(_root() / "rivals.json")) / len(years)
    replaced = next(r["value"] for r in rates if r["days"] == 365 and r["metric"] == "some_value_replaced_or_lost")
    first = json.loads((RESULTS_DIR / "summary.json").read_text(encoding="utf-8"))
    return costs.Volumes(round(seasons, 1), round(others, 1), sum(len(records[p]) for p in ("wikidata", "madb")),
                         replaced, round(1 - placed["clear"] / sum(placed.values()), 4),
                         first["no_tvmaze"]["review_links"])


def tvmaze_images(records: Records) -> list[dict]:
    """How many works since 2020 are linked to a TVmaze show that has an image. Only its presence is read."""
    has_image = {}
    for path in (data_dir() / "cache" / "tvmaze").rglob("*"):
        if path.is_file():
            try:
                answer = json.loads(path.read_bytes())
            except ValueError:
                continue
            for show in answer if isinstance(answer, list) else [answer]:
                if isinstance(show, dict) and "image" in show and "id" in show:
                    has_image[str(show["id"])] = bool(show["image"])
    linked = {}
    for link in link_all(records):
        ends = dict((link.a, link.b))
        if link.status == AUTO and ends.keys() == {"wikidata", "tvmaze"}:
            linked[ends["wikidata"]] = ends["tvmaze"]
    counts = defaultdict(Counter)
    for qid, r in records["wikidata"].items():
        start = r.first("start_date")
        if r.level == WORK and start and start.value >= "2020" and r.format != "unknown":
            counts[r.format].update(n=1, image=has_image.get(linked.get(qid), False))
    return [{"format": f, **ratio_row("wikidata_works_since_2020_with_tvmaze_image", c["image"], c["n"])}
            for f, c in sorted(counts.items())]


def review_packet(records: Records) -> Path:
    """Blind sheet for a specialist, written outside the repository because it contains titles."""
    path = _root() / "review_packet_v2.csv"
    if path.exists() and review.answered(read_csv(path)):
        raise SystemExit(f"{path} already has answers: move it before making a new sheet")
    table, _ = coverage(records)
    listings = {x.tid: x for x in references.load_listings(_root() / "syoboi.json")}
    rows = []
    for row in season_coverage.review_sample(table):
        x = listings[row["tid"]]
        found = records[row["provider"]][row["source_id"]] if row["source_id"] else None
        value = lambda name: (a.value if found and (a := found.first(name)) else "")  # noqa: E731
        titles = found.values("title_ja") + found.values("title_intl") if found else []
        rows.append({"tid": x.tid, "url": f"https://cal.syoboi.jp/tid/{x.tid}", "title": x.title,
                     "broadcast_start": f"{x.year}-{x.month:02d}", "channel": x.channel, "episodes": x.episodes,
                     "candidate": found.url if found else "", "candidate_title": titles[0] if titles else "",
                     "candidate_start": value("start_date"), "candidate_end": value("end_date"),
                     "candidate_episodes": value("episode_count"), **dict.fromkeys(review.ANSWERS, "")})
    random.Random(0).shuffle(rows)
    write_csv(path, rows)
    return path


def human_review(records: Records) -> dict:
    """Measure the specialist's sheet. Titles, links and notes stay outside the repository."""
    table, _ = coverage(records)
    rows = read_csv(_root() / "review_packet_v2.csv")
    tables = review_tables(records, table, rows, "human")
    done = review.answered(rows)
    if not done:
        return {"answered": 0, "pending": len(rows)}
    tables["review_agreement"] = review.agreement(read_csv(LABELS / "season_labels_v2.csv"), done)
    for name, part in tables.items():
        if part:
            write_csv(OUT / "human" / f"{name}.csv", part)
    return {"answered": len(done), "pending": len(rows) - len(done), "written": str(OUT / "human")}


def audit_packet() -> dict:
    """Blind package for two AI reviewers, made from the sheet that was prepared for the specialist."""
    root = _root() / "ai_audit"
    return {"folder": str(root), "sha256": blind_audit.prepare(root, _root() / "review_packet_v2.csv")}


def ai_audit(records: Records) -> dict:
    """Apply docs/poc2/AUDIT_CRITERIA.md. Only statistics reach the repository."""
    table, _ = coverage(records)
    classes = {r["tid"]: r["class"] for r in season_coverage.review_sample(table)}
    tables, answers, passed = blind_audit.compare(_root() / "ai_audit", classes)
    for who, rows in answers.items():
        for name, part in review_tables(records, table, rows, f"ai_{who}").items():
            tables.setdefault(name, []).extend(part)
    for name, part in tables.items():
        if part:
            write_csv(OUT / "ai_audit" / f"{name}.csv", part)
    return {"passed": passed, "human_validation": False, "criteria": tables["criteria"]}


def ai_audit_closing(records: Records) -> dict:
    """One audit instead of two. It publishes statistics apart from ``ai_audit`` and never approves anything."""
    root, who = _root() / "ai_audit", "claude"
    table, _ = coverage(records)
    classes = {r["tid"]: r["class"] for r in season_coverage.review_sample(table)}
    original, audit, _ = audit_closing.load(root, who, classes, audit_closing.FROZEN.read_text(encoding="utf-8"))
    resolutions = read_csv(root / "private" / "resolutions.csv")
    if faults := audit_closing.check_resolutions(resolutions, audit_closing.disagreements(original, audit)):
        raise SystemExit("the resolutions need corrections:\n" + "\n".join(faults))
    first = {r["tid"]: r for r in original}
    checks = blind_audit.criteria(who, original, audit)
    known = set().union(*(records[p].keys() for p in ("wikidata", "madb")))
    tables = {"criteria": checks, "agreement": audit_closing.agreement_by(original, audit, {
        "all": dict.fromkeys(classes, "all"), "class": classes, "confidence": {r["tid"]: r["confidence"] for r in audit},
        "original_proposal": {t: r["proposal"] for t, r in first.items()},
        "original_coverage": {t: r["coverage"] for t, r in first.items()}})}
    tables["causes"] = [{"supported": s, "cause": c, "impact": i, "rows": n} for (s, c, i), n in
                        sorted(Counter((r["supported"], r["cause"], r["impact"]) for r in resolutions).items())]
    for name, rows in audit_closing.scenarios(original, audit, resolutions).items():
        parts = review_tables(records, table, rows, name)
        inner = review_tables(records, table, audit_closing.seen_from_our_data(rows, known), name)["review_coverage"]
        parts["review_coverage"] = [next(x for x in inner if x["metric"] == "work_known") if r["metric"] == "work_known" else r
                                    for r in parts["review_coverage"]]
        parts["hidden_records"] = [{"reviewer": name, **audit_closing.hidden_records(rows, classes, known)}]
        for key, part in parts.items():
            tables.setdefault(key, []).extend(part)
    for name, part in tables.items():
        if part:
            write_csv(OUT / "ai_audit_closing" / f"{name}.csv", part)
    return {"audits": 1, "audits_required_by_the_frozen_criteria": len(blind_audit.REVIEWERS), "approved": False,
            "human_validation": False, "criteria_met": {r["criterion"]: bool(r["met"]) for r in checks}}


def annict_report(records: Records, only_annict: Records) -> dict:
    """First condition of DECISION.md. Writes counts: no value of Annict leaves the data folder."""
    if "annict" not in only_annict:
        raise SystemExit("no data of Annict yet: run `ingest annict` with a token (docs/poc2/SOURCES.md)")
    annict = only_annict["annict"]
    table, _ = coverage(records)
    rows, verdict = annict_quality.measure(references.load_listings(_root() / "syoboi.json"), table, annict,
                                           references.load_id_map(_root() / "arm.json"), (SNAPSHOT.year, SNAPSHOT.month))
    write_csv(OUT / "annict_quality.csv", rows)
    write_csv(OUT / "formats_refined_with_annict.csv", format_tables(records, annict)["formats_refined"])
    (OUT / "annict_summary.json").write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
    return verdict


def transition_tables(records: Records) -> dict[str, list[dict]]:
    """Closing of E5, plus the published coverage repeated with the data of each road."""
    stores = transition.load(_root() / "transition")
    rows = []
    for name, wikidata in {"published_baseline": records["wikidata"], **stores}.items():
        table, _ = coverage({**records, "wikidata": wikidata})
        recent = [r["class"] for r in table if r["year"] >= 2020]
        rows.append({"wikidata_read_from": name,
                     **ratio_row("baseline_season_2020_2026", recent.count(season_coverage.OWN), len(recent))})
    return {"services_final": transition.compare(stores, records["wikidata"]), "services_effect": rows,
            "services_timings": _read_json("transition_timings.json")}


def model_results() -> list[dict]:
    cases = json.loads((LABELS / "model_cases.json").read_text(encoding="utf-8"))["cases"]
    return [{"case": c["id"], "questions": len(c["expected"]), "problems": len(model.check_case(c))} for c in cases]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(records: Records, with_tvmaze: Records) -> dict:
    """``with_tvmaze`` is used only for the count of images: no other figure depends on TVmaze."""
    started = time.perf_counter()
    root = _root()
    table, rivals = coverage(records)
    summary_rows = season_coverage.coverage_summary(table)
    checked, corrected = label_check(table, read_csv(LABELS / "season_labels.csv"))
    links = _read_json("series_links.json")
    placed = structure.placement(records["wikidata"], links)
    rates, services, cases = change_rates(), service_comparison(), model_results()
    v = volumes(records, table, rates, placed)
    estimates = {name: costs.estimate(v, a) for name, a in costs.SCENARIOS.items()}
    write_csv(OUT / "season_table.csv", table)
    write_csv(OUT / "season_coverage.csv", summary_rows)
    write_csv(OUT / "season_labels_check.csv", checked)
    write_csv(OUT / "other_formats.csv", rivals)
    write_csv(OUT / "wikidata_structure.csv", structure.structure_table(records["wikidata"], links))
    write_csv(OUT / "wikidata_changes.csv", rates)
    write_csv(OUT / "services.csv", services)
    write_csv(OUT / "model_cases.csv", cases)
    write_csv(OUT / "cost_scenarios.csv", [{"line": k, **{s: e[k] for s, e in estimates.items()}}
                                           for k in estimates["central"]])
    write_csv(OUT / "cost_sensitivity.csv", costs.sensitivity(v))
    closing = {**format_tables(records),
               **review_tables(records, table, read_csv(LABELS / "season_labels_v2.csv"), "ai_agent"),
               **transition_tables(records)}
    for name, rows in closing.items():
        if rows:
            write_csv(OUT / f"{name}.csv", rows)
    if "tvmaze" in with_tvmaze:
        write_csv(OUT / "tvmaze_images.csv", tvmaze_images(with_tvmaze))
    inputs = [p for p in sorted(root.glob("*.json")) if p.name != "season_table.json"]
    summary = {
        "season_share_2020_2026": corrected, "season_placement": dict(placed),
        "volumes": {n: getattr(v, n) for n in costs.Volumes.__slots__},
        "weekly_hours": {n: {"total": e["hours_week_total"], "verdict": costs.verdict(e["hours_week_total"])}
                         for n, e in estimates.items()},
        "model": {"cases": len(cases), "questions": sum(c["questions"] for c in cases),
                  "cases_with_problems": sum(c["problems"] > 0 for c in cases)},
        "service_timings": _read_json("service_timings.json"),
        "damaged_records_new_service": len(_read_json("fallback.json")["damaged"]),
        "inputs_sha256": {p.name: sha256(p) for p in inputs},
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({**{k: x for k, x in summary.items() if k != "inputs_sha256"},
                      "seconds": round(time.perf_counter() - started, 1)}, indent=1))
    return summary
