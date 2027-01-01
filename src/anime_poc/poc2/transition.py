"""E5, closing: the three roads to Wikidata read in the same minutes and compared with each other.

The entity API is the reference: it answers from the database that editors write to, while both query
services answer from copies. Differences with it are errors or delays of the query service.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..http_client import HttpClient
from ..models import SourceRecord
from ..providers.wikidata import WikidataProvider
from ..providers.wikidata_entities import damaged
from ..store import SourceStore
from . import sync

ROUNDS = 3  # timings only: the content compared is that of the first round
INTERVAL = {"v1": 1.0, "v2": 1.0, "api": 0.65}


def _read(root: Path, service: str, number: int) -> dict:
    started = time.perf_counter()
    with HttpClient(root / "cache" / f"{service}-{number}", min_interval=INTERVAL[service]) as http:
        records = list(WikidataProvider(service).fetch(http, root))
        row = {"service": service, "round": number, "records": len(records), "network_requests": http.network_requests,
               "seconds": round(time.perf_counter() - started, 1),
               "answered_by": "|".join(sorted({r.dataset_version for r in records}))}
    if number == 1:
        SourceStore(root / service, "wikidata").replace_all(records)
    return row


def collect(root: Path) -> list[dict]:
    """Each service has its own server, so the three are read at once; inside each one, one request at a time."""
    def rounds(service: str) -> list[dict]:
        return [_read(root, service, n) for n in range(1, (1 if service == "api" else ROUNDS) + 1)]

    with ThreadPoolExecutor(3) as pool:
        return [row for rows in pool.map(rounds, INTERVAL) for row in rows]


def load(root: Path) -> dict[str, dict[str, SourceRecord]]:
    return {name: SourceStore(root / name, "wikidata").load() for name in INTERVAL}


def _values(records: dict[str, SourceRecord]) -> set[tuple]:
    return {(sid, name, v) for sid, r in records.items() for name, vs in sync.values_of(r).items() for v in vs}


def compare(stores: dict[str, dict[str, SourceRecord]], baseline: dict[str, SourceRecord]) -> list[dict]:
    pairs = [("old_service_vs_entity_api", stores["v1"], stores["api"]),
             ("new_service_repaired_vs_entity_api", stores["v2"], stores["api"]),
             ("new_service_repaired_vs_old_service", stores["v2"], stores["v1"]),
             ("published_baseline_vs_new_service", baseline, stores["v2"])]
    out = []
    for name, a, b in pairs:
        delta, left, right = sync.compare(a, b), _values(a), _values(b)
        out.append({"comparison": name, "records_a": len(a), "records_b": len(b), "only_in_a": len(delta.removed),
                    "only_in_b": len(delta.added), "changed": len(delta.changed),
                    "values_equal": round(len(left & right) / len(left | right), 6),
                    "attributes_changed": "|".join(f"{k}:{n}" for k, n in sorted(delta.by_attribute().items())),
                    "damaged_in_a": len(damaged(a)), "damaged_in_b": len(damaged(b))})
    return out
