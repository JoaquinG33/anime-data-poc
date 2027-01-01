"""Wikidata adapter: list the items in scope, then read them in small SPARQL batches.

Three roads give the same records: the current query service (``v2``, the default), the old one
(``v1``, which closes on 2027-06-30 and is kept only to repeat the first PoCs) and the entity API
(``api``, without SPARQL). When ``v2`` fails completely the entity API takes over.
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from pathlib import Path

from ..http_client import FetchError, HttpClient, json_ok
from ..models import FRANCHISE, SEASON, WORK, Attribute, SourceRecord
from ..normalize import has_japanese, parse_date
from .base import utc_now

ENDPOINTS = {"v1": "https://query.wikidata.org/sparql", "v2": "https://query-next.wikidata.org/sparql"}
VERSIONS = {"v1": "live-wdqs", "v2": "live-wdqs-v2", "api": "live-entity-api"}  # stored in every record
DEFAULT_SERVICE = "v2"

# class -> (level, format). Order matters: the first class an item has wins.
CLASSES: dict[str, tuple[str, str]] = {
    "Q100269041": (SEASON, "tv"),  # anime television series season
    "Q104775758": (WORK, "special"),  # anime television special
    "Q113687694": (WORK, "ova"),  # OVA series
    "Q220898": (WORK, "ova"),
    "Q113671041": (WORK, "ona"),  # ONA series
    "Q1047299": (WORK, "ona"),
    "Q117717390": (WORK, "movie"),
    "Q20650540": (WORK, "movie"),  # anime film
    "Q117209498": (WORK, "short"),
    "Q63952888": (WORK, "tv"),  # anime television series
    "Q11086742": (WORK, "tv"),
    "Q2983424": (WORK, "tv"),
    "Q29982285": (FRANCHISE, "movie"),  # anime film series
    "Q117467261": (WORK, "unknown"),
    "Q1107": (WORK, "unknown"),
}
# Generic animation classes, accepted only when the country of origin (P495) is Japan.
JAPAN_CLASSES: dict[str, tuple[str, str]] = {
    "Q117467246": (WORK, "tv"),
    "Q202866": (WORK, "movie"),
    "Q17517379": (WORK, "short"),
}
# Classes showing that one item mixes the anime with its franchise or source material.
HYBRID_CLASSES = {
    "Q196600", "Q21198342", "Q8274", "Q104213567", "Q747381", "Q7889", "Q23739", "Q1667921",
}

ID_PROPERTIES = {
    "P7886": "madb",
    "P8600": "tvmaze",
    "P4835": "tvdb_series",
    "P345": "imdb",
    "P4086": "myanimelist",
    "P8729": "anilist",
    "P5646": "anidb",
    "P1985": "ann",
}
ENTITY_PROPERTIES = {"P272": "studio", "P136": "genre", "P495": "country"}
RELATION_PROPERTIES = {
    "P179": "part_of_series", "P155": "follows", "P156": "followed_by", "P144": "based_on",
    "P8345": "franchise", "P361": "part_of", "P4969": "derivative_work",
}
DATE_PROPERTIES = {"P580": "start_date", "P577": "start_date", "P582": "end_date"}
COUNT_PROPERTIES = {"P1113": "episode_count", "P2437": "season_count"}
PRECISION = {"9": "year", "10": "month", "11": "day"}


BATCH = 400  # items per query; keeps every query far below the 60 s service limit
DATES_BATCH = {"v1": BATCH, "v2": 3000}  # v2 needs about 8 s for the dates of 400 or of 3000 items
MIN_BATCH = 50
_PREDICATES = [
    *(f"wdt:{p}" for p in (*COUNT_PROPERTIES, *ID_PROPERTIES, *RELATION_PROPERTIES, *ENTITY_PROPERTIES)),
    "wdt:P31", "wdt:P1476", "rdfs:label", "skos:altLabel",
]


def _values(ids) -> str:
    return " ".join(f"wd:{i}" for i in ids)


def scope_queries() -> list[str]:
    """Two light queries that list the items in scope."""
    return [
        f"SELECT DISTINCT ?i ?v WHERE {{ VALUES ?v {{ {_values(CLASSES)} }} ?i wdt:P31 ?v }}",
        f"SELECT DISTINCT ?i ?v WHERE {{ VALUES ?v {{ {_values(JAPAN_CLASSES)} }} "
        "?i wdt:P31 ?v; wdt:P495 wd:Q17 }",
    ]


def statements_query(ids: list[str]) -> str:
    return (
        f"SELECT ?i ?p ?v WHERE {{ VALUES ?i {{ {_values(ids)} }} VALUES ?p {{ {' '.join(_PREDICATES)} }} "
        "?i ?p ?v FILTER(!isLiteral(?v) || LANG(?v) IN ('', 'ja', 'en', 'mul', 'ja-latn')) }"
    )


def dates_query(ids: list[str]) -> str:
    blocks = " UNION ".join(
        f"{{ ?i p:{p} ?s. ?s a wikibase:BestRank; psv:{p} [ wikibase:timeValue ?v; "
        f"wikibase:timePrecision ?x ] BIND('{p}' AS ?p) }}"
        for p in DATE_PROPERTIES
    )
    return f"SELECT ?i ?p ?v ?x WHERE {{ VALUES ?i {{ {_values(ids)} }} {blocks} }}"


def labels_query(ids: list[str]) -> str:
    return (
        f"SELECT ?i ?v WHERE {{ VALUES ?i {{ {_values(ids)} }} "
        "?i rdfs:label ?v FILTER(LANG(?v) IN ('ja', 'en', 'mul')) }"
    )


def batched(ids: list[str], size: int = BATCH) -> Iterator[list[str]]:
    for start in range(0, len(ids), size):
        yield ids[start : start + size]


def _tail(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


class WikidataProvider:
    name = "wikidata"
    license_id = "cc0-1.0"
    min_interval = 1.0  # sequential queries; documented limit is 5 in parallel and 60 s each

    def __init__(self, service: str = DEFAULT_SERVICE, *, raw: bool = False) -> None:
        """``raw`` keeps the answer of the service as it comes: no repair of text and no fallback."""
        if service not in VERSIONS:
            raise ValueError(f"unknown Wikidata service {service!r}")
        self.service, self.raw = service, raw

    def _attr(self, name: str, value: str, field: str, **kw) -> Attribute:
        return Attribute(name, value, source_field=field, license_id=self.license_id, **kw)

    def _query(self, http: HttpClient, query: str, **kw) -> list[dict]:
        body = http.fetch(ENDPOINTS[self.service], form={"query": query}, accept="application/sparql-results+json",
                          **{"valid": json_ok, **kw})
        return json.loads(body)["results"]["bindings"]

    def _query_items(self, http: HttpClient, build: Callable[[list[str]], str], ids: list[str]) -> list[dict]:
        """Run a batch; when the service stalls or fails, halve it instead of repeating it."""
        try:
            return self._query(http, build(ids), retries=0, timeout=25)
        except FetchError:
            if len(ids) <= MIN_BATCH:
                return self._query(http, build(ids))
            middle = len(ids) // 2
            return self._query_items(http, build, ids[:middle]) + self._query_items(http, build, ids[middle:])

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        from . import wikidata_entities as entities  # it reads the vocabulary of this module

        if self.service == "api":
            yield from entities.fetch_all(http, utc_now()).values()
            return
        try:
            records = {r.source_id: r for r in self._fetch_sparql(http)}
        except FetchError as error:
            if self.raw or self.service == "v1":
                raise
            print(f"Wikidata query service failed ({error}); reading the entity API instead", file=sys.stderr)
            records = entities.fetch_all(http, utc_now())
        else:
            if self.service == "v2" and not self.raw:
                entities.repair(http, records, utc_now())
        yield from records.values()

    def _fetch_sparql(self, http: HttpClient) -> Iterator[SourceRecord]:
        rows: dict[str, dict[str, list[tuple]]] = defaultdict(lambda: defaultdict(list))
        for query in scope_queries():
            for b in self._query(http, query):
                rows[_tail(b["i"]["value"])]["class"].append((b["v"]["value"], None, None))
        ids = sorted(rows)
        for batch in batched(ids):
            for b in self._query_items(http, statements_query, batch):
                key = self._row_key(b["p"]["value"], b["v"].get("xml:lang"))
                rows[_tail(b["i"]["value"])][key].append((b["v"]["value"], b["v"].get("xml:lang"), None))
        for batch in batched(ids, DATES_BATCH[self.service]):
            for b in self._query_items(http, dates_query, batch):
                rows[_tail(b["i"]["value"])][f"date:{b['p']['value']}"].append(
                    (b["v"]["value"], None, b["x"]["value"])
                )
        self._attach_entity_labels(http, rows)
        now = utc_now()
        for qid in ids:
            if record := self.parse_item(qid, rows[qid], now, VERSIONS[self.service]):
                yield record

    @staticmethod
    def _row_key(predicate: str, lang: str | None) -> str:
        name = re.split(r"[/#]", predicate)[-1]
        if name in ("label", "altLabel"):
            return f"{'label' if name == 'label' else 'alias'}:{lang}"
        if name == "P31":
            return "all_classes"
        if name == "P1476":
            return "title:P1476"
        for prefix, group in (("count", COUNT_PROPERTIES), ("id", ID_PROPERTIES),
                              ("relation", RELATION_PROPERTIES), ("ref", ENTITY_PROPERTIES)):
            if name in group:
                return f"{prefix}:{name}"
        raise ValueError(f"unexpected predicate {predicate}")

    def _attach_entity_labels(self, http: HttpClient, rows) -> None:
        """Replace studio/genre/country references with their Japanese and English labels."""
        wanted = {_tail(v) for d in rows.values() for p in ENTITY_PROPERTIES for v, _, _ in d.get(f"ref:{p}", [])}
        labels = defaultdict(list)
        for batch in batched(sorted(q for q in wanted if q.startswith("Q"))):
            for b in self._query_items(http, labels_query, batch):
                labels[_tail(b["i"]["value"])].append((b["v"]["value"], b["v"].get("xml:lang")))
        for data in rows.values():
            for prop in ENTITY_PROPERTIES:
                for uri, _, _ in data.get(f"ref:{prop}", []):
                    data[f"entity:{prop}"] += [(v, lang, uri) for v, lang in labels[_tail(uri)]]

    def parse_item(self, qid: str, data: dict[str, list[tuple]], now: str,
                   version: str = VERSIONS["api"]) -> SourceRecord | None:
        own = {_tail(v) for v, _, _ in data.get("class", [])}
        mapping = {**CLASSES, **JAPAN_CLASSES}
        level, fmt = next((mapping[c] for c in mapping if c in own), (None, None))
        if level is None:
            return None
        attr = self._attr
        out: list[Attribute] = []
        seen: set[tuple] = set()

        def add(name: str, value: str, field: str, **kw) -> None:
            key = (name, value, kw.get("qualifier"), kw.get("lang"))
            if value and key not in seen:
                seen.add(key)
                out.append(attr(name, value, field, **kw))

        for value, lang, _ in data.get("title:P1476", []):
            field = "title_ja" if has_japanese(value) else "title_romaji" if lang == "ja-latn" else "title_alt"
            add(field, value, "P1476", lang=lang)
        for value, _, _ in data.get("label:ja", []):
            add("title_ja" if has_japanese(value) else "title_alt", value, "label@ja", lang="ja")
        for value, _, _ in data.get("label:en", []):
            add("title_intl", value, "label@en", lang="en")
        for value, _, _ in data.get("label:mul", []):
            add("title_alt", value, "label@mul", lang="mul")
        for lang in ("ja", "en"):
            for value, _, _ in data.get(f"alias:{lang}", []):
                add("title_alt", value, f"alias@{lang}", lang=lang)

        # P580 (start of broadcast) is preferred; P577 (publication) covers films and OVAs.
        for props, target in ((("P580", "P577"), "start_date"), (("P582",), "end_date")):
            for prop in props:
                dates = [
                    (p[0], p[1], prop)
                    for v, _, x in data.get(f"date:{prop}", [])
                    if x in PRECISION and (p := self._date(v, PRECISION[x]))
                ]
                if dates:
                    best = min(dates) if target == "start_date" else max(dates)
                    add(target, best[0], prop, qualifier=best[1])
                    break
        if fmt != "unknown":
            add("format", fmt, "P31")
        for prop, target in COUNT_PROPERTIES.items():
            counts = [int(float(v)) for v, _, _ in data.get(f"count:{prop}", []) if float(v) > 0]
            if counts:
                add(target, str(max(counts)), prop)
        for prop, target in ENTITY_PROPERTIES.items():
            for value, lang, entity in data.get(f"entity:{prop}", []):
                add(target, value, prop, lang=lang, qualifier=_tail(entity or ""))
        for prop, scheme in ID_PROPERTIES.items():
            for value, _, _ in data.get(f"id:{prop}", []):
                add("external_id", value, prop, qualifier=scheme)
        for prop, relation in RELATION_PROPERTIES.items():
            for value, _, _ in data.get(f"relation:{prop}", []):
                add("relation", _tail(value), prop, qualifier=relation)
        everything = {_tail(v) for v, _, _ in data.get("all_classes", [])}
        if everything & HYBRID_CLASSES:
            add("note_flag", "hybrid_item", "P31", derived=True)
        return SourceRecord(
            self.name, qid, level, fmt, f"https://www.wikidata.org/wiki/{qid}", version, now, out
        )

    @staticmethod
    def _date(value: str, precision: str) -> tuple[str, str] | None:
        """Wikidata pads unknown months/days with 01: cut the text to its real precision."""
        length = {"year": 4, "month": 7, "day": 10}[precision]
        return parse_date(value[:length])
