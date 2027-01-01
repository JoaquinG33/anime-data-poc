"""Private PoC 2 follow-up. The running application never imports this module or its output."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median

from anime_poc.config import CONTACT_URL, data_dir
from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import SourceRecord
from anime_poc.normalize import parse_date
from anime_poc.poc2 import references, season_coverage
from anime_poc.poc2.run import TRUE_CLASS
from anime_poc.poc2.sync import UnsafeUpdate
from anime_poc.providers import madb
from anime_poc.providers.annict import AnnictProvider
from anime_poc.store import SourceStore
from anime_project import audit, release
from anime_project.source import CONTACT

REPO = Path(__file__).resolve().parents[1]
TABLE = REPO / "results" / "poc2" / "season_table.csv"
LABELS = REPO / "data" / "validation" / "poc2" / "season_labels.csv"
TABLE_HASH = "c724f14a3f7b9e09b5995c3b2c70ad5e8172bb58b6e0bf5d0be5b2759f4fa7c6"
SAMPLE_HASH = "b4128b916833a4552573bd6b0ac7564abc6fa69b9c6263022fd637cced3672d0"
MADB_VERSION = "1.2.23"
FIELDS = (
    "tid",
    "url",
    "title",
    "broadcast_start",
    "channel",
    "episodes",
    "candidate",
    "candidate_title",
    "candidate_start",
    "verdict",
    "minutes",
    "notes",
)


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        header = stream.readline()
        stream.seek(0)
        return list(csv.DictReader(stream, delimiter=";" if header.count(";") > header.count(",") else ","))


def baseline() -> list[dict]:
    if hashlib.sha256(TABLE.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != TABLE_HASH:
        raise ValueError("La tabla difiere de la publicada el 30-12-2026. Usa una copia de esa revisión.")
    return [dict(row, year=int(row["year"])) for row in read_csv(TABLE) if 2020 <= int(row["year"]) <= 2026]


def selection(rows: list[dict]) -> list[dict]:
    chosen = season_coverage.review_sample(rows)
    tids = ",".join(sorted((r["tid"] for r in chosen), key=int))
    if len(chosen) != 120 or hashlib.sha256(tids.encode()).hexdigest() != SAMPLE_HASH:
        raise ValueError("La selección difiere de la muestra de 120 fichas. No se generó otra.")
    return chosen


def get_listings(folder: Path, tids: set[str]) -> dict:
    existing = data_dir() / "poc2" / "syoboi.json"
    if existing.is_file():
        rows = references.load_listings(existing)
    else:
        rows = []
        ordered = sorted(tids, key=int)
        with HttpClient(folder / "cache" / "syoboi", min_interval=references.SYOBOI_INTERVAL) as http:
            for start in range(0, len(ordered), 100):
                params = {
                    "Command": "TitleLookup",
                    "TID": ",".join(ordered[start : start + 100]),
                    "Fields": references.SYOBOI_FIELDS,
                }
                rows.extend(
                    references.parse_listings(
                        http.fetch(references.SYOBOI, params=params, ttl=references.FOREVER)
                    )
                )
    found = {r.tid: r for r in rows if r.tid in tids}
    if set(found) != tids:
        raise ValueError(f"Faltan {len(tids - set(found))} fichas de emisión de la muestra.")
    return found


def get_madb(folder: Path, ids: set[str]) -> dict[str, SourceRecord]:
    provider = madb.MadbProvider()
    records = {}
    url = madb.RELEASES_URL.removesuffix("latest") + "tags/" + MADB_VERSION
    with HttpClient(folder / "cache" / provider.name, min_interval=provider.min_interval) as http:
        details = http.fetch_json(url, ttl=references.FOREVER)
        if details["tag_name"] != MADB_VERSION:
            raise ValueError("Versión de MADB inesperada.")
        assets = {a["name"]: a["browser_download_url"] for a in details["assets"]}
        for number, kind in madb.DATASETS.items():
            if ids <= records.keys():
                break
            data = provider._load(http, folder / provider.name, assets, MADB_VERSION, number)
            for row in data:
                key = row["schema:identifier"]
                if key in ids:
                    records[key] = provider.parse_production(
                        row, kind, MADB_VERSION, datetime.now(UTC).isoformat()
                    )
    if ids != records.keys():
        raise ValueError("No se pudieron recuperar todas las candidatas MADB originales.")
    return records


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
        return "'" + value
    return value


def packet_rows(chosen, listings, sources):
    rows = []
    for row in chosen:
        x = listings[row["tid"]]
        if not x.title or not x.month or x.year != row["year"] or x.category not in references.TV_CATEGORIES:
            raise ValueError("Una ficha de emisión ha cambiado de alcance o carece de título o fecha.")
        found = sources[row["provider"]][row["source_id"]] if row["source_id"] else None
        start = found.first("start_date") if found else None
        names = found.values("title_ja") + found.values("title_intl") if found else []
        values = (
            x.tid,
            f"https://cal.syoboi.jp/tid/{x.tid}",
            x.title,
            f"{x.year}-{x.month:02d}",
            x.channel,
            x.episodes or "",
            found.url if found else "",
            names[0] if names else "",
            start.value if start else "",
            "",
            "",
            "",
        )
        rows.append(dict(zip(FIELDS, map(safe_cell, values), strict=True)))
    random.Random(0).shuffle(rows)
    return rows


def write_packet(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)


def packet(chosen: list[dict]) -> dict:
    folder = data_dir() / "mvp-validation"
    target = folder / "review_packet.csv"
    if target.exists():
        raise ValueError(f"Ya existe {target}. Se conserva sin cambios.")
    if CONTACT_URL != CONTACT:
        raise ValueError("Quita ANIME_POC_CONTACT para usar el contacto del repositorio.")
    current = release.active(release.home())
    if not current:
        raise ValueError("Falta la copia de Wikidata. Ejecuta python -m anime_project prepare.")
    snapshot = audit.inspect(current / "catalog.sqlite")
    if not snapshot["passes_local_checks"]:
        raise ValueError("La copia local no superó la auditoría.")
    sources = {"wikidata": SourceStore(current / "sources", "wikidata").load()}
    sources["madb"] = get_madb(folder, {r["source_id"] for r in chosen if r["provider"] == "madb"})
    listings = get_listings(folder, {r["tid"] for r in chosen})
    rows = packet_rows(chosen, listings, sources)
    write_packet(target, rows)
    return {
        "file": str(target),
        "blank_rows": len(rows),
        "sample_ids_sha256": SAMPLE_HASH,
        "madb_release": MADB_VERSION,
        "wikidata_fingerprint": snapshot["fingerprint"],
        "candidate_counts": dict(Counter(r["provider"] or "none" for r in chosen)),
        "human_review": "pending",
    }


def read_answers(chosen: list[dict], sheet: Path) -> dict:
    """Do not open the agent labels before receiving a complete independent sheet."""
    expected = {row["tid"] for row in chosen}
    rows = read_csv(sheet)
    if len(rows) != len(expected) or {r["tid"] for r in rows} != expected:
        raise ValueError("La hoja debe contener una sola vez cada identificador de la muestra original.")
    answers = {}
    for row in rows:
        verdict = (row["verdict"] or "").strip().upper()
        if verdict not in {*TRUE_CLASS, "?"}:
            raise ValueError("Revisión pendiente. Falta un veredicto válido (A, B, C o ?).")
        try:
            minutes = float((row["minutes"] or "").strip().replace(",", "."))
        except ValueError:
            minutes = 0
        if not math.isfinite(minutes) or minutes <= 0:
            raise ValueError("Falta un tiempo real y positivo en minutos.")
        answers[row["tid"]] = (verdict, minutes, bool((row["notes"] or "").strip()))
    return answers


def score(chosen: list[dict], answers: dict, labels: list[dict]) -> dict:
    """Report agreement with the agent separately from the class-wise rule check."""
    agent = {row["tid"]: row["true_class"] for row in labels}
    if len(labels) != len(answers) or agent.keys() != answers.keys():
        raise ValueError("Los identificadores de las etiquetas no corresponden a la hoja.")
    per_class = {}
    for verdict, kind in TRUE_CLASS.items():
        group = [answers[row["tid"]] for row in chosen if row["class"] == kind]
        hits = sum(v == verdict for v, _, _ in group)
        per_class[verdict] = {
            "correct": hits,
            "n": len(group),
            "undecided": sum(v == "?" for v, _, _ in group),
            "at_least_95_percent": 100 * hits >= 95 * len(group),
        }
    times = [t for _, t, _ in answers.values()]
    agree = sum(v == agent[tid] and v != "?" for tid, (v, _, _) in answers.items())
    unresolved = sum(v == "?" for v, _, _ in answers.values())
    return {
        "n": len(answers),
        "undecided": unresolved,
        "matches_agent": agree,
        "agent_agreement_at_least_95_percent": 100 * agree >= 95 * len(answers),
        "by_predicted_class": per_class,
        "missing_notes": sum(not note for _, _, note in answers.values()),
        "minutes": {
            "mean": round(mean(times), 2),
            "median": round(median(times), 2),
            "total": round(sum(times), 2),
        },
    }


def measure_annict(frame: list[dict], records: dict[str, SourceRecord]) -> dict:
    """Direct references only. A missing or ambiguous link never proves absence."""
    tids = {row["tid"] for row in frame}
    if not tids or len(tids) != len(frame) or not records:
        raise ValueError("Falta la lista o la ingesta completa de Annict.")
    candidates = defaultdict(list)
    ambiguous = set()
    for record in records.values():
        if record.provider != "annict" or record.dataset_version != "live-api":
            raise ValueError("La medición requiere una copia de la API de Annict.")
        links = {
            a.value
            for a in record.attributes
            if a.name == "external_id" and a.qualifier == "syobocal" and a.source_field == "syobocalTid"
        }
        for tid in links & tids:
            candidates[tid].append(record)
            if len(links) > 1:
                ambiguous.add(tid)
    ambiguous |= {tid for tid, matches in candidates.items() if len(matches) > 1}
    direct = {tid: items[0] for tid, items in candidates.items() if tid not in ambiguous}
    counts = Counter(
        {
            "direct": len(direct),
            "unlinked": len(tids - candidates.keys()),
            "ambiguous": len(ambiguous),
            "title": 0,
            "format": 0,
            "date": 0,
            "all_three": 0,
            "all_three_day": 0,
            "tv_all_three": 0,
        }
    )
    for record in direct.values():
        title = any(
            a.source_field == "title" and a.name in {"title_ja", "title_alt"} and a.value.strip()
            for a in record.attributes
        )
        kind = any(
            a.name == "format"
            and a.source_field == "media"
            and record.format == a.value
            and a.value != "unknown"
            for a in record.attributes
        )
        date = record.first("start_date")
        dated = bool(
            date
            and (date.source_field, date.qualifier) in {("programs.startedAt", "day"), ("seasonYear", "year")}
            and parse_date(date.value) == (date.value, date.qualifier)
        )
        complete = title and kind and dated
        counts.update(
            title=title,
            format=kind,
            date=dated,
            all_three=complete,
            all_three_day=complete and date.qualifier == "day",
            tv_all_three=complete and record.format == "tv",
        )
    return {
        "reference_seasons": len(tids),
        "api_records": len(records),
        "counts": dict(counts),
        "percent_of_reference": {k: round(n * 100 / len(tids), 2) for k, n in counts.items()},
        "at_least_95_percent": {
            k: counts[k] * 100 >= 95 * len(tids)
            for k in ("direct", "all_three", "all_three_day", "tv_all_three")
        },
        "requires_identity_review": True,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Comprobaciones privadas pendientes de la PoC 2")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("packet", help="Preparar la hoja ciega original fuera del repositorio")
    review = sub.add_parser("review", help="Comparar una copia completada por una persona experta")
    review.add_argument("sheet", type=Path, help="CSV con identificadores, respuestas y tiempos reales")
    sub.add_parser("annict", help="Medir la copia local tras una ingesta autorizada por API")
    args = parser.parse_args(argv)
    try:
        frame = baseline()
        if args.command == "packet":
            report = packet(selection(frame))
        elif args.command == "review":
            chosen = selection(frame)
            answers = read_answers(chosen, args.sheet)
            report = score(chosen, answers, read_csv(LABELS))
        else:
            store = SourceStore(data_dir() / "sources", AnnictProvider.name)
            if not store.exists():
                raise ValueError(
                    "Pendiente de la API. Con ANNICT_TOKEN, ejecuta python -m anime_poc.cli ingest annict."
                )
            report = measure_annict(frame, store.load())
    except (OSError, ValueError, KeyError, csv.Error, sqlite3.Error, UnsafeUpdate, FetchError) as exc:
        print(f"No se completó la comprobación. {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
