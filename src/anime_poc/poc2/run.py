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
from ..providers.madb import DATASETS, MadbProvider
from ..report import read_csv, write_csv
from ..store import SourceStore
from . import costs, model, references, season_coverage, structure, sync, wikidata_entities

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
    for name, endpoint in (("v1", wd.ENDPOINT), ("v2", wd.ENDPOINT_V2)):
        started = time.perf_counter()
        with _http(f"wd-{name}") as http:
            store = SourceStore(_root() / f"wikidata-{name}", "wikidata")
            count = store.replace_all(wd.WikidataProvider(endpoint).fetch(http, _root()))
            timings.append({"service": name, "records": count, "network_requests": http.network_requests,
                            "seconds": round(time.perf_counter() - started, 1)})
    _write_json(_root() / "service_timings.json", timings)
    provider = wd.WikidataProvider(wd.ENDPOINT_V2)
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


STEPS = {"lists": collect_reference_lists, "wikidata": collect_wikidata, "history": collect_history,
         "fallback": collect_fallback, "madb": collect_madb}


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
    table, _ = coverage(records)
    listings = {x.tid: x for x in references.load_listings(_root() / "syoboi.json")}
    rows = []
    for row in season_coverage.review_sample(table):
        x = listings[row["tid"]]
        found = records[row["provider"]][row["source_id"]] if row["source_id"] else None
        start = found.first("start_date") if found else None
        titles = found.values("title_ja") + found.values("title_intl") if found else []
        rows.append({"tid": x.tid, "url": f"https://cal.syoboi.jp/tid/{x.tid}", "title": x.title,
                     "broadcast_start": f"{x.year}-{x.month:02d}", "channel": x.channel, "episodes": x.episodes,
                     "candidate": found.url if found else "", "candidate_title": titles[0] if titles else "",
                     "candidate_start": start.value if start else "", "verdict": "", "minutes": "", "notes": ""})
    random.Random(0).shuffle(rows)
    path = _root() / "review_packet.csv"
    write_csv(path, rows)
    return path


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
