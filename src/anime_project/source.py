"""Private Wikidata snapshot. Reuse the PoC batches, date precision and Unicode repair."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal, InvalidOperation
from functools import partial
from pathlib import Path

from anime_poc.config import CONTACT_URL
from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import SEASON, Attribute, SourceRecord
from anime_poc.poc2.sync import UnsafeUpdate
from anime_poc.providers import wikidata as wd
from anime_poc.providers import wikidata_entities
from anime_poc.providers.base import utc_now

PROVIDER = wd.WikidataProvider("v2")
CONTACT = "https://github.com/JoaquinG33/anime-data-poc"
QID = re.compile(r"Q[1-9][0-9]*")
Records = dict[str, SourceRecord]


def _values(ids: list[str]) -> str:
    if not all(QID.fullmatch(q) for q in ids):
        raise ValueError("Unexpected entity identifier")
    return " ".join(f"wd:{q}" for q in ids)


def spanish_query(ids: list[str], *, predicate: str) -> str:
    # Separate predicates keep WDQS v2 from scanning the full label set.
    return (
        f"SELECT ?i ?v WHERE {{ VALUES ?i {{ {_values(ids)} }} ?i {predicate} ?v FILTER(LANG(?v) = 'es') }}"
    )


def order_query(ids: list[str]) -> str:
    return (
        f"SELECT ?i ?parent ?n WHERE {{ VALUES ?i {{ {_values(ids)} }} "
        "?i p:P179 ?s. ?s a wikibase:BestRank; ps:P179 ?parent; pq:P1545 ?n. }"
    )


def related_labels_query(ids: list[str]) -> str:
    return (
        f"SELECT ?i ?v WHERE {{ VALUES ?i {{ {_values(ids)} }} "
        "?i rdfs:label ?v FILTER(LANG(?v) IN ('es','en','ja','mul')) }"
    )


def _sparql_ok(response) -> bool:
    # A rate limit must stop the job, not cause the batch splitter to send smaller queries.
    if response.status_code == 429 or response.status_code >= 400 and "Retry-After" in response.headers:
        delay = response.headers.get("Retry-After", "")
        hint = f"Espera al menos {delay} segundos." if delay.isdigit() else "Inténtalo más tarde."
        raise UnsafeUpdate(f"Wikidata ha pedido una pausa. {hint} Se conserva la caché.")
    if response.status_code in (400, 401, 403):
        raise UnsafeUpdate(
            f"Wikidata rechazó la consulta (HTTP {response.status_code}). Se detuvo la descarga."
        )
    try:
        return isinstance(response.json()["results"]["bindings"], list)
    except (ValueError, KeyError, TypeError):
        return False


class ProjectProvider(wd.WikidataProvider):
    """Also reject malformed HTTP 200 responses before they can enter the cache."""

    def _query(self, http: HttpClient, query: str, **kwargs) -> list[dict]:
        return super()._query(http, query, valid=_sparql_ok, **kwargs)

    def parse_item(self, qid: str, data: dict, now: str, *version: str) -> SourceRecord | None:
        # Handle counts directly so even invalid or fractional values are never rounded.
        rest = {k: v for k, v in data.items() if not k.startswith("count:")}
        record = super().parse_item(qid, rest, now, *version)
        if record is None:
            return None
        # The baseline keeps the largest count. For tracking, preserve conflicting claims
        # but do not turn one of them into an upper bound on the viewer's progress.
        for prop, name in wd.COUNT_PROPERTIES.items():
            counts = set()
            for raw, _, _ in data.get(f"count:{prop}", []):
                try:
                    n = Decimal(raw)
                except (InvalidOperation, TypeError):
                    continue
                if n.is_finite() and 0 < n <= 999_999 and n == int(n):
                    counts.add(int(n))
            for n in sorted(counts):
                record.attributes.append(_attribute(name, str(n), prop, derived=True))
        return record


def repair_text(http: HttpClient, records: Records) -> set[str]:
    # The PoC entity fallback chooses a single maximum. Keep our original numeric claims
    # (unaffected by the Unicode bug), including any disagreement between them.
    names = set(wd.COUNT_PROPERTIES.values())
    counts = {
        sid: [a for a in records[sid].attributes if a.name in names]
        for sid in wikidata_entities.damaged(records)
    }
    repaired = wikidata_entities.repair(http, records, utc_now())
    for sid in repaired:
        r = records[sid]
        r.attributes = [a for a in r.attributes if a.name not in names] + counts[sid]
    if wikidata_entities.damaged(records):
        raise FetchError("Hay caracteres dañados incluso después de releer las entidades.")
    return repaired


def _id(row: dict, name: str = "i") -> str:
    value = row[name]["value"].rsplit("/", 1)[-1]
    if not QID.fullmatch(value):
        raise FetchError("Wikidata devolvió un identificador inválido.")
    return value


def _attribute(name: str, value: str, field: str, **kwargs) -> Attribute:
    return Attribute(name, value, source_field=field, license_id=PROVIDER.license_id, **kwargs)


def enrich(records: Records, query: Callable) -> None:
    """Attach labels and explicit ordinal qualifiers. Never infer order from titles or dates."""
    seasons, related = [], set()
    for qid, record in records.items():
        if record.level == SEASON:
            seasons.append(qid)
        for a in record.attributes:
            if a.name == "relation" and a.qualifier == "franchise" and QID.fullmatch(a.value):
                related.add(a.value)
            if a.name in {"studio", "genre"} and QID.fullmatch(a.qualifier or ""):
                related.add(a.qualifier)
    for ids in wd.batched(sorted(seasons)):
        for binding in query(order_query, ids):
            sid, parent, n = _id(binding), _id(binding, "parent"), binding["n"]["value"]
            if n.strip():
                records[sid].attributes.append(_attribute("season_number", n, "P179/P1545", qualifier=parent))
    for predicate, field in (("rdfs:label", "label@es"), ("skos:altLabel", "alias@es")):
        for ids in wd.batched(sorted(records)):
            for binding in query(partial(spanish_query, predicate=predicate), ids):
                text = binding["v"]["value"]
                if text.strip() and "\ufffd" not in text:
                    records[_id(binding)].attributes.append(_attribute("title_alt", text, field, lang="es"))
    labels = defaultdict(dict)
    for ids in wd.batched(sorted(related)):
        for binding in query(related_labels_query, ids):
            text = binding["v"]["value"]
            if text.strip() and "\ufffd" not in text:
                labels[_id(binding)][binding["v"]["xml:lang"]] = text
    for record in records.values():
        extra = set()
        for a in record.attributes:
            if a.name == "relation" and a.qualifier == "franchise":
                for lang, text in labels[a.value].items():
                    extra.add(
                        _attribute(
                            "franchise_title",
                            text,
                            f"P8345/label@{lang}",
                            qualifier=a.value,
                            lang=lang,
                            derived=True,
                        )
                    )
            if a.name in {"studio", "genre"} and (text := labels[a.qualifier].get("es")):
                extra.add(
                    _attribute(
                        a.name,
                        text,
                        f"{a.source_field}/label@es",
                        qualifier=a.qualifier,
                        lang="es",
                        derived=True,
                    )
                )
        record.attributes.extend(sorted(extra, key=lambda a: (a.name, a.qualifier, a.lang, a.value)))


def collect(root: Path, log: Callable[[str], None] = print) -> Records:
    if CONTACT_URL != CONTACT:
        raise ValueError("Quita ANIME_POC_CONTACT para usar el contacto del repositorio.")
    # raw: repair_text below does the repair, because the one in the adapter would lose conflicting counts.
    provider = ProjectProvider("v2", raw=True)
    with HttpClient(root / "cache" / provider.name, min_interval=provider.min_interval) as http:
        log("Leyendo el catálogo de Wikidata por lotes. La caché permite reanudar la descarga.")
        records = {r.source_id: r for r in provider.fetch(http, root)}
        if not records or any(not QID.fullmatch(q) for q in records):
            raise FetchError("La lista de elementos de Wikidata está vacía o dañada.")
        repaired = repair_text(http, records)
        log(
            f"{len(records)} elementos. Se repararon {len(repaired)}. Leyendo el orden y los títulos en español."
        )
        enrich(records, lambda build, ids: provider._query_items(http, build, ids))
        log(f"Descarga completa. {http.network_requests} solicitudes de red.")
    return records


def product_records(records: Records) -> Records:
    """Isolate the local profile. No external database identifiers are used in the app."""
    allowed = {
        "start_date",
        "end_date",
        "format",
        "episode_count",
        "season_count",
        "studio",
        "genre",
        "relation",
        "season_number",
        "franchise_title",
        "note_flag",
    }
    out = {}
    for qid, r in sorted(records.items()):
        if r.provider != PROVIDER.name or r.source_id != qid or not QID.fullmatch(qid):
            raise ValueError("Fuente de catálogo inesperada.")
        keep = []
        for a in r.attributes:
            if a.name not in allowed and not a.name.startswith("title_"):
                continue
            if not a.value.strip():
                continue
            if not a.source_field.strip() or a.license_id != PROVIDER.license_id or "\ufffd" in a.value:
                raise ValueError(f"Valor sin procedencia o dañado en {qid}.")
            if a.name in {"format", "start_date", "end_date", "season_count", "episode_count"}:
                a = replace(a, derived=True)
            keep.append(a)
        out[qid] = replace(r, attributes=keep)
    return out
