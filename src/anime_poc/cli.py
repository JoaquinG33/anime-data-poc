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
from .guard import UnsafeUpdate, inspect
from .http_client import HttpClient
from .models import WORK
from .providers import BASELINE, PROVIDERS
from .providers.base import utc_now
from .providers.annict import AnnictProvider, Paused
from .providers.tvmaze import TvmazeProvider
from .providers.wikidata import DEFAULT_SERVICE, VERSIONS, WikidataProvider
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


def ingest(name: str, tvmaze_details: set[str] | None = None, service: str = DEFAULT_SERVICE,
           pages: int | None = None, accept_changes: bool = False) -> dict:
    provider = (TvmazeProvider(tvmaze_details) if name == "tvmaze" else
                WikidataProvider(service) if name == "wikidata" else
                AnnictProvider(pages) if name == "annict" else PROVIDERS[name])
    root, started = data_dir(), time.perf_counter()
    with HttpClient(root / "cache" / name, min_interval=provider.min_interval) as http:
        store = SourceStore(root / "sources", name)
        try:
            records = list(provider.fetch(http, root / "downloads" / name))
        except Paused as pause:
            return {"provider": name, "paused": str(pause), "network_requests": http.network_requests}
        try:
            stored = save(store, records, accept_changes)
        except UnsafeUpdate as refused:
            return {"provider": name, "refused": str(refused), "stored_data": "unchanged",
                    "next_step": "look at the source; repeat with --accept-changes if the difference is right"}
        return {"provider": name, **stored, "network_requests": http.network_requests,
                "seconds": round(time.perf_counter() - started, 1)}


def save(store: SourceStore, records: list, accept_changes: bool = False) -> dict:
    """First load in one go; later ones as a checked difference, with the previous copy archived."""
    from .poc2 import sync

    old = store.load() if store.exists() else {}
    if not old:
        report = inspect({}, {r.source_id: r for r in records})
        if report.refused and not accept_changes:
            raise UnsafeUpdate("; ".join(report.refused))
        return {"records": store.replace_all(r for r in records if r.source_id not in report.quarantine),
                "quarantined": len(report.quarantine)}
    store.archive()
    delta = sync.update(store, records, utc_now(), allow_loss=accept_changes)
    return {"records": delta.stored + len(delta.added) - len(delta.removed), "added": len(delta.added),
            "removed": len(delta.removed), "changed": len(delta.changed), "quarantined": len(delta.quarantine)}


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
        print(json.dumps(ingest(name, details, args.service, args.pages, args.accept_changes)))


def sample_related_shows() -> set[str]:
    path = data_dir() / "work" / "tvmaze_details.json"
    return set(json.loads(path.read_text())) if path.exists() else set()


def cmd_restore(args) -> None:
    """Without a file, list the archived copies of the provider."""
    store = SourceStore(data_dir() / "sources", args.provider)
    copies = sorted((store.path.parent / "archive").glob(f"{args.provider}-*.sqlite"), key=lambda p: p.stat().st_mtime)
    if not args.copy:
        print("\n".join(p.name for p in copies) or "no archived copies")
        return
    chosen = next((p for p in copies if p.name == args.copy), None)
    if chosen is None:
        raise SystemExit(f"unknown copy {args.copy!r}: run it without a file to see the list")
    undo = store.restore(chosen)
    print(json.dumps({"provider": args.provider, "restored": chosen.name, "undo_with": undo and undo.name}))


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
    if args.action == "extension":
        from .poc2 import extension

        print(json.dumps(extension.execute(load({"tvmaze"}), args.step), indent=1))
        return
    if args.action == "audit-packet":
        print(json.dumps(run.audit_packet(), indent=1))
        return
    if args.action in ("packet", "review", "annict", "audit", "audit-closing"):
        records = load(set(PROVIDERS) - {"wikidata", "madb"})
        if args.action == "annict":
            result = run.annict_report(records, load(set(PROVIDERS) - {"annict"}))
        elif args.action == "audit":
            result = run.ai_audit(records)
        elif args.action == "audit-closing":
            result = run.ai_audit_closing(records)
        else:
            result = run.review_packet(records) if args.action == "packet" else run.human_review(records)
        print(result if isinstance(result, Path) else json.dumps(result, indent=1))
        return
    if args.step and args.step not in run.STEPS:
        raise SystemExit(f"unknown step {args.step!r}: choose one of {', '.join(run.STEPS)}")
    for step in [args.step] if args.step else run.STEPS:
        started = time.perf_counter()
        run.STEPS[step]()
        print(json.dumps({"step": step, "seconds": round(time.perf_counter() - started, 1)}), flush=True)


def cmd_poc21(args) -> None:
    from .poc21 import run

    print(json.dumps(run.ACTIONS[args.action](*([args.auditor] if args.auditor else [])), indent=1, ensure_ascii=False))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="anime-poc", description=__doc__)
    sub = parser.add_subparsers(required=True)
    p = sub.add_parser("ingest", help="download one provider, or all of them")
    p.add_argument("provider", nargs="?", choices=list(PROVIDERS))
    p.add_argument("--details", action="store_true", help="add TVmaze detail calls for the sampled shows")
    p.add_argument("--pages", type=int, help="Annict only: stop after this many requests; repeat to continue")
    p.add_argument("--service", choices=list(VERSIONS), default=DEFAULT_SERVICE,
                   help="Wikidata only: v2 (default), v1 (old service, until 2027-06-30) or api (without SPARQL)")
    p.add_argument("--accept-changes", action="store_true",
                   help="apply a difference that was refused for its size, once somebody has looked at it")
    p.set_defaults(func=cmd_ingest)
    p = sub.add_parser("restore", help="go back to an archived copy of one source")
    p.add_argument("provider", choices=list(PROVIDERS))
    p.add_argument("copy", nargs="?", help="name of the copy; all of them are listed when omitted")
    p.set_defaults(func=cmd_restore)
    sub.add_parser("sample", help="draw the validation sample").set_defaults(func=cmd_sample)
    p = sub.add_parser("build", help="build the derived catalogue")
    p.add_argument("--exclude", action="append", default=[], choices=list(PROVIDERS))
    p.set_defaults(func=cmd_build)
    sub.add_parser("evaluate", help="run every experiment").set_defaults(func=cmd_evaluate)
    p = sub.add_parser("poc2", help="second PoC: collect its inputs or regenerate results/poc2")
    p.add_argument("action", choices=["collect", "evaluate", "packet", "review", "annict", "extension", "audit-packet", "audit",
                                      "audit-closing"])
    p.add_argument("step", nargs="?", help="one step of collect or of extension; all of them when omitted")
    p.set_defaults(func=cmd_poc2)
    p = sub.add_parser("poc21", help="PoC 2.1: identity of seasons. Regenerate results/poc2_1 or run the blind audit")
    p.add_argument("action", choices=["enrich", "evaluate", "freeze", "packet", "check", "arbiter", "score"])
    p.add_argument("auditor", nargs="?", choices=["claude", "gpt", "gemini"], help="check only: whose answers")
    p.set_defaults(func=cmd_poc21)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
