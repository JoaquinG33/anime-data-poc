"""Prepare, verify and run the private local edition."""

from __future__ import annotations

import argparse
import json
import math
import random
import sqlite3
import sys
import webbrowser
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter

from anime_poc.http_client import FetchError
from anime_poc.poc2.sync import UnsafeUpdate

from . import audit, inventory, library, queries, release
from .transfer import exporting


def _summary(values: list[float]) -> dict:
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "median_ms": round(median(values) * 1000, 2),
        "p95_ms": round(sorted(values)[math.ceil(0.95 * len(values)) - 1] * 1000, 2),
    }


def _check_titles(db: sqlite3.Connection) -> dict:
    """Regression set, not an estimate of recall. No titles or viewer data leave the process."""
    cases = db.execute("""SELECT DISTINCT value, entity_id FROM fact
                          WHERE name LIKE 'title_%' ORDER BY value, entity_id""")
    times = []
    missing = too_long = 0
    for name, eid in cases:
        if len(name) <= 120 and not queries.SEASON_TERM.fullmatch(name.strip()):
            continue
        if len(name) > queries.MAX_QUERY:
            too_long += 1
            continue
        start = perf_counter()
        hits = queries.browse(db, queries.Filters.parse({"q": name}))
        times.append(perf_counter() - start)
        missing += not any(r["id"] == eid for r in hits.rows)
    return {**_summary(times), "missing_on_page_one": missing, "too_long": too_long}


def benchmark(catalog: Path, rounds: int = 30, *, titles: bool = False) -> dict:
    """Fixed, repeatable query mix. The diagnostic never reads a user's viewing log."""
    samples = {"search": [], "browse": [], "detail": []}
    with closing(sqlite3.connect(":memory:", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.executescript(library.SCHEMA)
        db.execute("ATTACH DATABASE ? AS catalogue", (catalog.resolve().as_uri() + "?mode=ro",))
        entries = db.execute("SELECT id,title,kind,premiere FROM entry ORDER BY id").fetchall()
        if not entries:
            raise UnsafeUpdate("El catálogo está vacío.")
        for item in random.Random(20270101).choices(entries, k=rounds):
            start = perf_counter()
            queries.browse(db, queries.Filters(q=item["title"][:10]))
            samples["search"].append(perf_counter() - start)
            start = perf_counter()
            queries.browse(db, queries.Filters(kind=item["kind"], year=(item["premiere"] or "")[:4]))
            samples["browse"].append(perf_counter() - start)
            start = perf_counter()
            queries.detail(db, queries.get_entry(db, item["id"]))
            samples["detail"].append(perf_counter() - start)
        report = {key: _summary(values) for key, values in samples.items()}
        if titles:
            report["long_or_season_suffix"] = _check_titles(db)
        return report


def _serve(root: Path, port: int, open_browser: bool = False) -> None:
    from waitress import create_server

    from .web import UPLOAD, create_app

    if not release.active(root):
        print("Primera ejecución. Se necesita conexión para preparar el catálogo.", flush=True)
        release.prepare(root, log=lambda s: print(s, flush=True))
    elif release.outdated(root):
        print(
            "El programa es más nuevo que tu copia. Se reconstruye sin conexión; tu lista no cambia.",
            flush=True,
        )
        release.prepare(root, offline=True, log=lambda s: print(s, flush=True))
    app = create_app(root)
    server = create_server(
        app,
        host="127.0.0.1",
        port=port,
        threads=4,
        max_request_body_size=4 * UPLOAD,  # Flask sets the real limits and explains them
        max_request_header_size=16384,
        expose_tracebacks=False,
    )
    address = f"http://127.0.0.1:{server.effective_port}/"
    print(f"Anime Project · {address}  ·  Ctrl+C para cerrar", flush=True)
    try:
        if open_browser:
            try:
                webbrowser.open(address, new=2)
            except (OSError, webbrowser.Error):
                print("Abre el enlace anterior en tu navegador.", file=sys.stderr)
        server.run()
    finally:
        server.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="anime-project", description="Catálogo de anime y lista local")
    parser.set_defaults(port=8765)
    sub = parser.add_subparsers(dest="command")
    prep = sub.add_parser("prepare", help="Actualizar los datos y verificar la copia antes de usarla")
    prep.add_argument(
        "--offline", action="store_true", help="Reconstruir desde la fuente local sin usar la red"
    )
    check = sub.add_parser("audit", help="Comprobar la copia activa sin descargar datos")
    check.add_argument(
        "--details", type=Path, metavar="CARPETA", help="Escribir también cada error, aviso y candidato"
    )
    restore = sub.add_parser(
        "recover", help="Verificar y activar una de las copias existentes sin borrar la otra"
    )
    restore.add_argument("slot", choices=release.SLOTS, help="Copia privada que quieres activar")
    copies = sub.add_parser(
        "restore-list",
        help="Ver las copias de tu lista o recuperar una. La lista actual se aparta, no se borra",
    )
    copies.add_argument("name", nargs="?", help="Nombre de la copia. Sin nombre, solo se enumeran")
    export = sub.add_parser("export", help="Guardar tu lista en un archivo JSON abierto")
    export.add_argument("file", type=Path, help="Archivo nuevo. No se sobrescribe uno existente")
    bench = sub.add_parser("benchmark", help="Medir 30 consultas por operación sin leer tu lista")
    bench.add_argument(
        "--titles", action="store_true", help="Probar también los títulos largos y con sufijo de temporada"
    )
    serve = sub.add_parser("serve", help="Abrir el servicio solo en 127.0.0.1 (por defecto)")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument(
        "--open", action="store_true", dest="open_browser", help="Abrir el navegador al iniciar"
    )
    args = parser.parse_args(argv)
    if not 1024 <= args.port <= 65535:
        parser.error("Elige un puerto entre 1024 y 65535.")
    root = release.home()
    try:
        if args.command == "prepare":
            result = release.prepare(
                root, offline=args.offline, log=lambda s: print(s, file=sys.stderr, flush=True)
            )
        elif args.command == "recover":
            result = release.recover(root, args.slot)
        elif args.command == "restore-list":
            if args.name:
                used, aside = library.restore(root, args.name)
                result = {"restored": used.name, "previous": aside.name if aside else None}
            else:
                result = {"copies": library.copies(root)}
        elif args.command == "export":
            library.initialize(root)
            with (
                closing(library.connect(root)) as db,
                args.file.open("x", encoding="utf-8", newline="\n") as f,
            ):
                f.write(exporting.export(db))
                result = {"file": str(args.file), "works": library.totals(db)["all"]}
        elif args.command in {"audit", "benchmark"}:
            current = release.active(root)
            if current is None:
                raise UnsafeUpdate("Falta el catálogo. Ejecuta python -m anime_project prepare.")
            path = current / "catalog.sqlite"
            result = audit.inspect(path) if args.command == "audit" else benchmark(path, titles=args.titles)
            if getattr(args, "details", None):
                result["inventory"] = inventory.write(path, args.details)["levels"]
        else:
            _serve(root, args.port, getattr(args, "open_browser", False))
            return 0
        print(json.dumps(result, indent=2))
        return 0 if result.get("passes_local_checks", True) else 1
    except KeyboardInterrupt:
        print("Operación interrumpida.", file=sys.stderr)
        return 130
    except FetchError as exc:
        print(
            f"No se pudo leer Wikidata. Reintenta con la misma orden. La caché se conserva. {exc}",
            file=sys.stderr,
        )
    except (OSError, ValueError, KeyError, sqlite3.Error, UnsafeUpdate) as exc:
        print(f"Anime Project · {exc}", file=sys.stderr)
    return 1
