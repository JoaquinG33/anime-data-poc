"""Command line: ingest -> sample -> (manual labels) -> evaluate. See README.md."""

from __future__ import annotations

import argparse
import csv
import json
import random
import time
from pathlib import Path

from . import evaluation as ev
from .catalog import Records, build_catalog, link_all
from .config import RESULTS_DIR, VALIDATION_DIR, data_dir
from .http_client import HttpClient
from .models import WORK
from .providers import BASELINE, PROVIDERS
from .providers.tvmaze import TvmazeProvider
from .sampling import SEED, candidate_table, curated, draw
from .store import SourceStore

SAMPLE_CSV = VALIDATION_DIR / "sample.csv"
LABELS_CSV = VALIDATION_DIR / "labels.csv"
DETAIL_RANDOM = 500  # random shows with detail calls, for unbiased TVmaze completeness


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["empty"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def load(exclude: set[str] = frozenset()) -> Records:
    root = data_dir() / "sources"
    return {name: SourceStore(root, name).load() for name in PROVIDERS
            if name not in exclude and SourceStore(root, name).exists()}


def ingest(name: str, tvmaze_details: set[str] | None = None) -> dict:
    provider = TvmazeProvider(tvmaze_details) if name == "tvmaze" else PROVIDERS[name]
    root, started = data_dir(), time.perf_counter()
    with HttpClient(root / "cache" / name, min_interval=provider.min_interval) as http:
        count = SourceStore(root / "sources", name).replace_all(
            provider.fetch(http, root / "downloads" / name))
        return {"provider": name, "records": count, "network_requests": http.network_requests,
                "seconds": round(time.perf_counter() - started, 1)}


def random_details(records: Records) -> set[str]:
    ids = sorted(records["tvmaze"], key=int)
    return set(random.Random(SEED).sample(ids, min(DETAIL_RANDOM, len(ids))))


def cmd_ingest(args) -> None:
    names = [args.provider] if args.provider else list(BASELINE)
    for name in names:
        details = set()
        if name == "tvmaze" and args.details:
            records = load()
            details = random_details(records) | sample_related_shows()
        print(json.dumps(ingest(name, details)))


def sample_related_shows() -> set[str]:
    path = data_dir() / "work" / "tvmaze_details.json"
    return set(json.loads(path.read_text())) if path.exists() else set()


def cmd_sample(args) -> None:
    """Draw the sample and write the blind candidate sheet (outside the repository)."""
    records = load(set(PROVIDERS) - set(BASELINE))
    if SAMPLE_CSV.exists():  # the sample is frozen once drawn, so labels keep their meaning
        seeds = [(r["stratum"], r["provider"], r["source_id"]) for r in read_csv(SAMPLE_CSV)]
    else:
        drawn = draw(records)
        known = {(p, i) for _, p, i in drawn}
        seeds = drawn + [s for s in curated(records) if (s[1], s[2]) not in known]
        write_csv(SAMPLE_CSV, [{"stratum": s, "provider": p, "source_id": i} for s, p, i in seeds])
    shows = {i for _, p, i in seeds if p == "tvmaze"}
    searched: dict[tuple[str, str], list[str]] = {}
    provider = PROVIDERS["tvmaze"]
    with HttpClient(data_dir() / "cache" / "tvmaze", min_interval=provider.min_interval) as http:
        for _, p, i in seeds:  # TVmaze search also covers its Japanese aliases
            title = records[p][i].first("title_ja")
            if p != "tvmaze" and title:
                hits = [str(s["id"]) for s in provider.search(http, title.value)[:3]]
                searched[p, i] = [h for h in hits if h in records["tvmaze"]]
                shows.update(searched[p, i])
    lines = []

    def describe(provider: str, sid: str) -> str:
        r = records[provider][sid]
        titles = list(dict.fromkeys(v for n in ("title_ja", "title_romaji", "title_intl", "title_alt", "title_kana")
                                    for v in r.values(n)))
        start, end, eps = (r.first(n) for n in ("start_date", "end_date", "episode_count"))
        return (f"{sid} [{r.format}] {start.value if start else '?'}..{end.value if end else ''} "
                f"ep={eps.value if eps else '?'} {' / '.join(titles[:3])}")

    for n, (stratum, provider, sid, other, found) in enumerate(candidate_table(records, seeds)):
        lines.append(f"#{n} {stratum} {provider}: {describe(provider, sid)}\n  -> {other}:")
        extra = searched.get((provider, sid), []) if other == "tvmaze" else []
        found += [(i, 0.0) for i in extra if i not in dict(found)]
        lines += [f"     {describe(other, i)}" for i, _ in found]
        if other == "tvmaze":
            shows |= {i for i, _ in found}
    work = data_dir() / "work"
    work.mkdir(parents=True, exist_ok=True)
    (work / "candidates.txt").write_text("\n".join(lines), encoding="utf-8")
    (work / "tvmaze_details.json").write_text(json.dumps(sorted(shows, key=int)))
    print(json.dumps({"seeds": len(seeds), "detail_shows": len(shows), "sheet": str(work / "candidates.txt")}))


def cmd_build(args) -> None:
    started = time.perf_counter()
    records = load(set(args.exclude))
    path = data_dir() / f"catalog{'-no-' + '-'.join(sorted(args.exclude)) if args.exclude else ''}.sqlite"
    summary = build_catalog(records, path)
    print(json.dumps({**summary, "seconds": round(time.perf_counter() - started, 1), "path": str(path)}))


def cmd_evaluate(args) -> None:
    from .report import run_all

    run_all(load(set(PROVIDERS) - set(BASELINE)), LABELS_CSV, SAMPLE_CSV, RESULTS_DIR)


def cmd_poc2(args) -> None:
    from .poc2 import run

    if args.action == "evaluate":
        run.evaluate(load(set(PROVIDERS) - {"wikidata", "madb"}), load(set(PROVIDERS) - set(BASELINE)))
        return
    if args.action == "packet":
        print(run.review_packet(load(set(PROVIDERS) - {"wikidata", "madb"})))
        return
    for step in [args.step] if args.step else run.STEPS:
        started = time.perf_counter()
        run.STEPS[step]()
        print(json.dumps({"step": step, "seconds": round(time.perf_counter() - started, 1)}), flush=True)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="anime-poc", description=__doc__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("ingest", help="download one provider, or all of them")
    p.add_argument("provider", nargs="?", choices=list(PROVIDERS))
    p.add_argument("--details", action="store_true", help="add TVmaze detail calls for the sampled shows")
    p.set_defaults(func=cmd_ingest)
    sub.add_parser("sample", help="draw the validation sample").set_defaults(func=cmd_sample)
    p = sub.add_parser("build", help="build the derived catalogue")
    p.add_argument("--exclude", action="append", default=[], choices=list(PROVIDERS))
    p.set_defaults(func=cmd_build)
    sub.add_parser("evaluate", help="run every experiment").set_defaults(func=cmd_evaluate)
    p = sub.add_parser("poc2", help="second PoC: collect its inputs or regenerate results/poc2")
    p.add_argument("action", choices=["collect", "evaluate", "packet"])
    p.add_argument("step", nargs="?", choices=["lists", "wikidata", "history", "fallback", "madb"])
    p.set_defaults(func=cmd_poc2)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
