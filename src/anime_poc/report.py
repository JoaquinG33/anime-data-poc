"""Run every experiment and write reproducible tables to results/."""

from __future__ import annotations

import csv
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

from . import evaluation as ev
from .catalog import Records, build_catalog, cluster, link_all
from .config import data_dir
from .http_client import HttpClient
from .matching import AUTO, SAME
from .models import BROADCAST, WORK
from .reference_frame import fetch_classes, fetch_frame, frame_coverage, gap_reason
from .sampling import draw_merges, era_of, year_of

PROFILES = {"all": (), "no_tvmaze": ("tvmaze",), "wikidata_only": ("tvmaze", "madb")}
CORE = ("title_ja", "start_date", "format")
FRAME_PRIORITY = ("wikidata", "madb", "tvmaze")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def subset(records: Records, excluded: tuple[str, ...]) -> Records:
    return {p: rs for p, rs in records.items() if p not in excluded}


def detailed_shows(records: Records) -> set[str]:
    """Random shows with a detail call. Sample-related shows are left out: they are not random."""
    from .cli import random_details

    return {i for i in random_details(records) if records["tvmaze"][i].first("season_count")}


def entity_completeness(records: Records, clusters) -> list[dict]:
    """Completeness of the integrated catalogue. A single source with the value is enough."""
    groups: dict[tuple[str, str], list[list]] = defaultdict(list)
    for nodes in clusters:
        members = [records[p][i] for p, i in nodes]
        if members[0].level != WORK:
            continue
        years = [y for m in members if (y := year_of(m))]
        era = era_of(min(years) if years else None)
        fmt = next((m.format for m in members if m.format != "unknown"), "unknown")
        for key in {("all", "all"), (fmt, "all"), ("all", era), (fmt, era)}:
            groups[key].append(members)
    rows = []
    for (fmt, era), entities in sorted(groups.items()):
        counts = Counter()
        for members in entities:
            present = {n for n in ev.COMPLETENESS if any(ev.has_attribute(m, n) for m in members)}
            counts.update(present)
            counts["core_title_ja+start_date+format"] += set(CORE) <= present
        for name in (*ev.COMPLETENESS, "core_title_ja+start_date+format"):
            rows.append({"format": fmt, "era": era, "attribute": name, "entities": len(entities),
                         "with_value": counts[name], "share": round(counts[name] / len(entities), 4)})
    return rows


def cross_coverage(records: Records, links) -> list[dict]:
    """For each source's productions: share that every other source, or any of them, also has.

    'auto' is a lower bound (only merged pairs); 'any_link' adds pairs waiting for review.
    """
    auto, loose = defaultdict(set), defaultdict(set)
    for link in links:
        for mine, theirs in ((link.a, link.b), (link.b, link.a)):
            loose[mine].add(theirs[0])
            if link.status == AUTO and link.relation == SAME:
                auto[mine].add(theirs[0])
    rows = []
    for provider, items in sorted(records.items()):
        groups = defaultdict(list)
        for r in items.values():
            if r.level in (WORK, BROADCAST):
                for key in {("all", "all"), (r.format, "all"), ("all", era_of(year_of(r))), (r.format, era_of(year_of(r)))}:
                    groups[(r.level, *key)].append((provider, r.source_id))
        for (level, fmt, era), nodes in sorted(groups.items()):
            for other in [*sorted(set(records) - {provider}), "any_other"]:
                def hit(index, node, other=other):
                    return bool(index[node]) if other == "any_other" else other in index[node]
                rows.append({"frame": provider, "level": level, "format": fmt, "era": era, "covered_by": other,
                             "records": len(nodes),
                             "auto_share": round(sum(hit(auto, n) for n in nodes) / len(nodes), 4),
                             "any_link_share": round(sum(hit(loose, n) for n in nodes) / len(nodes), 4)})
    return rows


def reference_coverage(records: Records, links) -> tuple[list[dict], list[dict]]:
    """Coverage table, and the titles that no source covers with the reason."""
    with HttpClient(data_dir() / "cache" / "wikipedia", min_interval=0.5) as http:
        frame = fetch_frame(http)
    covered = frame_coverage(frame, records, links)
    groups = defaultdict(list)
    for row in covered:
        for key in {("all", "all"), (row["format"], "all"), ("all", era_of(row["year"])),
                    (row["format"], era_of(row["year"])), ("all", str(row["year"]))}:
            groups[key].append(row)
    combos = {"wikidata": ("wikidata",), "tvmaze": ("tvmaze",), "wikidata+madb": ("wikidata", "madb"),
              "wikidata+madb+tvmaze": FRAME_PRIORITY}
    rows = []
    for (fmt, period), members in sorted(groups.items()):
        for name, providers in combos.items():
            ok = sum(any(m.get(p) for p in providers) for m in members)
            rows.append({"format": fmt, "period": period, "sources": name, **ev.ratio_row("covered", ok, len(members))})
    missing = [row for row in covered if not any(row.get(p) for p in FRAME_PRIORITY)]
    with HttpClient(data_dir() / "cache" / "wd-gaps", min_interval=1.0) as http:
        classes = fetch_classes(http, sorted({row["qid"] for row in missing if row["qid"]}))
    gaps = [{"year": row["year"], "format": row["format"], "wikidata_id": row["qid"],
             "reason": gap_reason(row["qid"], classes)} for row in missing]
    return rows, sorted(gaps, key=lambda g: tuple(map(str, g.values())))


def label_metrics(records: Records, links, labels: list[dict], sample: list[dict]) -> list[dict]:
    """Matcher decisions against the manual labels of the stratified sample."""
    auto, loose = defaultdict(set), defaultdict(set)
    for link in links:
        for mine, theirs in ((link.a, link.b), (link.b, link.a)):
            loose[mine].add(theirs)
            if link.status == AUTO and link.relation == SAME:
                auto[mine].add(theirs)
    strata = {(s["provider"], s["source_id"]): s["stratum"] for s in sample}
    tally: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for row in labels:
        if row["verdict"] == "unsure":
            continue
        node = (row["provider"], row["source_id"])
        truth = {(row["other"], i) for i in row["match_ids"].split()} if row["verdict"] == "match" else set()
        predicted = {n for n in auto[node] if n[0] == row["other"]}
        reviewed = {n for n in loose[node] if n[0] == row["other"]}
        stratum = strata[node]
        era, fmt = stratum.split("|") if "|" in stratum else ("curated", "curated")
        pair = "-".join(sorted((row["provider"], row["other"])))
        for key in {("all", "all"), ("part", "curated" if era == "curated" else "stratified"), ("era", era),
                    ("format", fmt), ("pair", pair), ("seed_source", row["provider"])}:
            t = tally[key]
            t["judged"] += 1
            t["predicted"] += len(predicted)
            t["correct"] += len(predicted & truth)
            t["present"] += bool(truth)
            t["found"] += bool(predicted & truth)
            t["found_or_review"] += bool(reviewed & truth)
            t["present_or_part"] += row["verdict"] in ("match", "part")
    rows = []
    for (kind, value), t in sorted(tally.items()):
        base = {"slice": kind, "value_of_slice": value}
        rows.append({**base, **ev.ratio_row("auto_precision", t["correct"], t["predicted"])})
        rows.append({**base, **ev.ratio_row("auto_recall", t["found"], t["present"])})
        rows.append({**base, **ev.ratio_row("auto_or_review_recall", t["found_or_review"], t["present"])})
        rows.append({**base, **ev.ratio_row("present_in_other_source", t["present_or_part"], t["judged"])})
    return rows


def review_metrics(merges: list[dict], broadcasts: list[dict]) -> list[dict]:
    """Summaries of the manual reviews. Round 1 only stores its problem cases, so it is left out."""
    rows = []
    for name in sorted({m["round"] for m in merges} - {"1-tuning"}):
        verdicts = Counter(m["verdict"] for m in merges if m["round"] == name)
        total = verdicts.total()
        rows.append({"review": f"merges {name}", **ev.ratio_row("right_work", total - verdicts["wrong"], total)})
        rows.append({"review": f"merges {name}", **ev.ratio_row("right_work_and_scope", verdicts["correct"], total)})
    seen = Counter(b["verdict"] for b in broadcasts)
    japanese = seen["in_wikidata"] + seen["series_only"] + seen["missing"]
    rows.append({"review": "broadcasts since 2020", **ev.ratio_row("is_a_production", seen.total() - seen["not_a_production"], seen.total())})
    rows.append({"review": "broadcasts since 2020", **ev.ratio_row("in_wikidata", japanese - seen["missing"], japanese)})
    return rows


def merge_sample_check(links, merges: list[dict], sample: list[dict]) -> dict:
    """Redraw round 3 and compare it with the reviewed pairs. It stops matching if rules or data change."""
    def pairs(rows):
        return {frozenset((m["record_a"], m["record_b"])) for m in rows}

    drawn, population = draw_merges(links, pairs(m for m in merges if m["round"] != "3-random"),
                                    {s["source_id"] for s in sample})
    same = {frozenset((l.a[1], l.b[1])) for l in drawn} == pairs(m for m in merges if m["round"] == "3-random")
    return {"population": population, "sample": len(drawn), "matches_reviewed_pairs": same}


def yearly_completeness(records: Records, detailed: set[str]) -> list[dict]:
    names = ("title_ja", "start_date", "end_date", "episode_count", "studio", "genre", "synopsis")
    rows = []
    for provider, items in sorted(records.items()):
        groups = defaultdict(list)
        for r in ev.productions(items):
            if year_of(r) and (provider != "tvmaze" or r.source_id in detailed):
                groups[year_of(r)].append(r)
        for year, members in sorted(groups.items()):
            rows.append({"provider": provider, "year": year, "records": len(members),
                         **{n: round(sum(ev.has_attribute(r, n) for r in members) / len(members), 4) for n in names}})
    return rows


def run_all(records: Records, labels_path: Path, sample_path: Path, out: Path) -> None:
    started = time.perf_counter()
    detailed = detailed_shows(records)
    links = link_all(records)
    clusters, _ = cluster(records, links)
    write_csv(out / "catalogue_size.csv", ev.catalogue_size(records))
    write_csv(out / "catalogue_size_by_year.csv", ev.yearly_size(records))
    write_csv(out / "completeness_by_source.csv", ev.completeness(records, detailed))
    write_csv(out / "completeness_by_source_and_year.csv", yearly_completeness(records, detailed))
    write_csv(out / "agreement.csv", ev.agreement(records, links))
    write_csv(out / "duplicates.csv", ev.duplicates(records))
    write_csv(out / "coverage_between_sources.csv", cross_coverage(records, links))
    coverage, gaps = reference_coverage(records, links)
    write_csv(out / "coverage_vs_wikipedia.csv", coverage)
    write_csv(out / "coverage_gaps.csv", gaps)
    reasons = Counter()
    status = Counter()
    for l in links:
        status[(f"{l.a[0]}-{l.b[0]}", l.relation, l.status)] += 1
        if l.status != AUTO and l.relation == SAME:
            reasons.update({re.sub(r"\d+", "N", r) for r in l.reasons})
    write_csv(out / "links.csv", [{"pair": p, "relation": r, "status": s, "links": n}
                                  for (p, r, s), n in sorted(status.items())])
    write_csv(out / "review_reasons.csv", [{"reason": r, "links": n} for r, n in reasons.most_common()])
    silver, contradictions = [], []
    for right in ("tvmaze", "madb"):
        rows, wrong = ev.silver_evaluation(records, "wikidata", right)
        silver += rows
        contradictions += [{"split": s, "wikidata_id": q, "other": right, "matched_id": v} for s, q, v in wrong]
    write_csv(out / "silver_matching.csv", silver)
    write_csv(out / "silver_contradictions.csv", contradictions)
    if labels_path.exists():
        write_csv(out / "label_metrics.csv",
                  label_metrics(records, links, read_csv(labels_path), read_csv(sample_path)))
    reviews = labels_path.parent
    merges = read_csv(reviews / "merge_review.csv")
    write_csv(out / "manual_reviews.csv", review_metrics(merges,
                                                         read_csv(reviews / "broadcast_review.csv")))
    evidence, risky = ev.scope_risk(records, links, merges)
    write_csv(out / "scope_evidence.csv", evidence)
    write_csv(out / "scope_risk_links.csv", risky)
    manifest = ev.input_manifest(records)
    (out / "inputs.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    summary, merged = {}, []
    for name, excluded in PROFILES.items():
        part = subset(records, excluded)
        t = time.perf_counter()
        info = build_catalog(part, data_dir() / f"catalog-{name}.sqlite")
        info["build_seconds"] = round(time.perf_counter() - t, 1)
        summary[name] = info
        groups, _ = cluster(part, link_all(part))
        merged += [{"profile": name, **row} for row in entity_completeness(part, groups)]
    write_csv(out / "completeness_integrated.csv", merged)
    write_csv(out / "query_performance.csv", ev.query_performance(data_dir() / "catalog-all.sqlite"))
    summary["evaluation_seconds"] = round(time.perf_counter() - started, 1)
    summary["round3_merge_sample"] = merge_sample_check(links, merges, read_csv(sample_path))
    summary["tvmaze_shows_with_random_detail"] = len(detailed)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
