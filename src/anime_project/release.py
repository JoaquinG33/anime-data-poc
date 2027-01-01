"""Stage and verify a release before switching the local reader to it."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from filelock import FileLock, Timeout

from anime_poc.config import data_dir
from anime_poc.evaluation import input_manifest
from anime_poc.poc2.sync import UnsafeUpdate
from anime_poc.providers.base import utc_now
from anime_poc.store import SourceStore

from . import audit, source
from .projection import build_index

SLOTS = ("a", "b")


def home() -> Path:
    return data_dir() / "mvp"


def active(root: Path) -> Path | None:
    marker = root / "current"
    if not marker.exists():
        return None
    try:
        slot = marker.read_text(encoding="ascii").strip()
    except UnicodeError:
        slot = ""
    if slot not in SLOTS or not (root / slot / "catalog.sqlite").is_file():
        raise UnsafeUpdate("La referencia al catálogo activo está dañada. Revisa la copia de seguridad.")
    return root / slot


def _switch(root: Path, slot: str, stage: Path) -> None:
    marker = stage / "current"
    marker.write_text(slot, encoding="ascii")
    marker.replace(root / "current")


def _stage(root: Path, offline: bool, log: Callable[[str], None]) -> dict:
    previous = active(root)
    name = source.PROVIDER.name
    if offline:
        if previous is None or not SourceStore(previous / "sources", name).exists():
            raise UnsafeUpdate("Faltan los datos de origen. Ejecuta prepare con conexión una primera vez.")
        records = SourceStore(previous / "sources", name).load()
    else:
        records = source.collect(root, log)
    if not records:
        raise UnsafeUpdate("No se recibió ningún dato. Se mantiene el catálogo anterior.")
    records = source.product_records(records)
    slot = SLOTS[1] if previous == root / SLOTS[0] else SLOTS[0]
    with TemporaryDirectory(dir=root, prefix="stage-") as folder:
        stage = Path(folder)
        log("Preparando la copia privada y comprobando las temporadas.")
        store = SourceStore(stage / "sources", name)
        store.replace_all(records.values())
        catalog = stage / "catalog.sqlite"
        build_index(records, catalog, utc_now())
        report = audit.inspect(catalog)
        if not report["passes_local_checks"]:
            raise UnsafeUpdate(
                f"El catálogo no supera la auditoría local. {report['violations']} "
                f"Mínimos sin alcanzar: {report['below_minimum']}."
            )
        if previous:
            audit.guard_loss(previous / "catalog.sqlite", catalog)
        # Two fixed slots bound storage. Only the small pointer changes the active version.
        destination = root / slot
        (destination / "sources").mkdir(parents=True, exist_ok=True)
        store.path.replace(destination / "sources" / store.path.name)
        catalog.replace(destination / catalog.name)
        _switch(root, slot, stage)
    return report


def prepare(root: Path, *, offline: bool = False, log: Callable[[str], None] = print) -> dict:
    root.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(root / "prepare.lock", timeout=0):
            return _stage(root, offline, log)
    except Timeout as exc:
        raise UnsafeUpdate("Hay otra actualización en marcha. Espera a que termine.") from exc


def recover(root: Path, slot: str) -> dict:
    """Explicit operator choice. Check both halves of a slot before changing only the pointer."""
    if slot not in SLOTS or not root.is_dir():
        raise UnsafeUpdate("No existe esa copia del catálogo.")
    try:
        with FileLock(root / "prepare.lock", timeout=0):
            candidate = root / slot
            catalog = candidate / "catalog.sqlite"
            name = source.PROVIDER.name
            store = SourceStore(candidate / "sources", name)
            if not catalog.is_file() or not store.exists():
                raise UnsafeUpdate("La copia está incompleta. Comprueba la otra ubicación.")
            report = audit.inspect(catalog)
            if not report["passes_local_checks"]:
                raise UnsafeUpdate("La copia no supera la auditoría. No se ha activado.")
            records = source.product_records(store.load())
            if (
                not records
                or input_manifest({name: records})["sources"][name]["content_sha256"] != report["fingerprint"]
            ):
                raise UnsafeUpdate("El índice y los datos originales no corresponden a la misma copia.")
            with TemporaryDirectory(dir=root, prefix="recover-") as folder:
                _switch(root, slot, Path(folder))
            return report
    except Timeout as exc:
        raise UnsafeUpdate("Hay otra actualización en marcha. Espera a que termine.") from exc
