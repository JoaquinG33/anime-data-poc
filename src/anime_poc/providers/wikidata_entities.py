"""Wikidata without SPARQL: search lists the items, the entity API (or an old revision) gives their content.

Fallback for a failure of the query service, and the way to compare an item with its own past. The
result goes through the same parser as the SPARQL answers, so both roads must give the same record.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable

from ..http_client import HttpClient, mediawiki_ok
from ..models import SourceRecord
from . import wikidata as wd

API = "https://www.wikidata.org/w/api.php"
PER_REQUEST = 50
SEARCH_LIMIT = 10_000  # the search index does not page beyond this
LANGUAGES = {"ja", "en", "mul"}
_GROUPS = (("count", wd.COUNT_PROPERTIES), ("id", wd.ID_PROPERTIES), ("relation", wd.RELATION_PROPERTIES),
           ("ref", wd.ENTITY_PROPERTIES))


def best_values(entity: dict, prop: str) -> list:
    """Values of the best rank, like the wdt: prefix: preferred ones if any, never deprecated ones."""
    claims = [c for c in (entity.get("claims") or {}).get(prop, []) if c["mainsnak"]["snaktype"] == "value"]
    ranks = {c["rank"] for c in (entity.get("claims") or {}).get(prop, [])}
    rank = "preferred" if "preferred" in ranks else "normal"
    return [c["mainsnak"]["datavalue"]["value"] for c in claims if c["rank"] == rank]


def _text(value) -> str:
    if isinstance(value, dict):
        return value.get("id") or value.get("amount", "").lstrip("+")
    return value


def rows_of(entity: dict) -> dict[str, list[tuple]]:
    """Same intermediate rows that the SPARQL adapter builds."""
    data: dict[str, list[tuple]] = defaultdict(list)
    classes = [_text(v) for v in best_values(entity, "P31")]
    japanese = "Q17" in [_text(v) for v in best_values(entity, "P495")]
    data["class"] = [(c, None, None) for c in classes if c in wd.CLASSES or (c in wd.JAPAN_CLASSES and japanese)]
    data["all_classes"] = [(c, None, None) for c in classes]
    for v in best_values(entity, "P1476"):
        if v["language"] in LANGUAGES | {"ja-latn"}:
            data["title:P1476"].append((v["text"], v["language"], None))
    for lang in LANGUAGES:
        if label := (entity.get("labels") or {}).get(lang):
            data[f"label:{lang}"].append((label["value"], lang, None))
        for alias in (entity.get("aliases") or {}).get(lang, []):
            data[f"alias:{lang}"].append((alias["value"], lang, None))
    for prefix, group in _GROUPS:
        for prop in group:
            data[f"{prefix}:{prop}"] += [(_text(v), None, None) for v in best_values(entity, prop)]
    for prop in wd.DATE_PROPERTIES:
        data[f"date:{prop}"] += [(v["time"].lstrip("+"), None, str(v["precision"])) for v in best_values(entity, prop)]
    return data


def attach_names(rows: dict[str, dict], names: dict[str, dict]) -> None:
    """Studio, genre and country names. Without ``names`` the bare id is used, enough to detect changes."""
    for data in rows.values():
        for prop in wd.ENTITY_PROPERTIES:
            for qid, _, _ in data.get(f"ref:{prop}", []):
                labels = (names.get(qid) or {}).get("labels") or {} if names else {"": {"value": qid}}
                data[f"entity:{prop}"] += [(v["value"], lang or None, qid) for lang, v in labels.items()
                                           if lang in LANGUAGES | {""}]


def usable(entity: dict | None) -> bool:
    return bool(entity) and "missing" not in entity and "redirect" not in entity


def records_of(entities: dict[str, dict], names: dict[str, dict] | None = None, at: str = "") -> dict:
    rows = {q: rows_of(e) for q, e in entities.items() if usable(e)}
    attach_names(rows, names or {})
    return parse_rows(rows, at)


def parse_rows(rows: dict[str, dict], at: str) -> dict[str, SourceRecord]:
    provider = wd.WikidataProvider("api")
    parsed = ((q, provider.parse_item(q, data, at)) for q, data in rows.items())
    return {q: record for q, record in parsed if record}


def fetch_entities(http: HttpClient, ids: Iterable[str], props: str = "labels|aliases|claims|info",
                   **kw) -> dict[str, dict]:
    ordered, out = sorted(ids), {}
    for i in range(0, len(ordered), PER_REQUEST):
        params = {"action": "wbgetentities", "format": "json", "ids": "|".join(ordered[i:i + PER_REQUEST]),
                  "props": props}
        out |= http.fetch_json(API, params=params, valid=mediawiki_ok, **kw)["entities"]
    return out


def fetch_all(http: HttpClient, at: str = "", **kw) -> dict[str, SourceRecord]:
    """The whole source without SPARQL. Entities are large: only the used rows are kept in memory."""
    rows: dict[str, dict] = {}
    for batch in wd.batched(sorted(set().union(*search_scope(http, **kw).values())), PER_REQUEST):
        rows |= {q: rows_of(e) for q, e in fetch_entities(http, batch, **kw).items() if usable(e)}
    named = {q for data in rows.values() for p in wd.ENTITY_PROPERTIES for q, _, _ in data.get(f"ref:{p}", [])}
    attach_names(rows, fetch_entities(http, named, props="labels", **kw))
    return parse_rows(rows, at)


def search_scope(http: HttpClient, **kw) -> dict[str, set[str]]:
    """Items of each class in scope, from the search index."""
    out = {}
    queries = {c: f"haswbstatement:P31={c}" for c in wd.CLASSES} | {
        c: f"haswbstatement:P31={c} haswbstatement:P495=Q17" for c in wd.JAPAN_CLASSES}
    for cls, text in queries.items():
        found: set[str] = set()
        params = {"action": "query", "format": "json", "formatversion": "2", "list": "search", "srsearch": text,
                  "srnamespace": "0", "srlimit": "500", "srinfo": "totalhits", "srprop": "", "srsort": "create_timestamp_asc"}
        while True:
            answer = http.fetch_json(API, params=params, valid=mediawiki_ok, **kw)
            total = answer["query"]["searchinfo"]["totalhits"]
            if total > SEARCH_LIMIT:
                raise ValueError(f"{cls} has {total} items: the search index cannot list them all")
            found |= {hit["title"] for hit in answer["query"]["search"]}
            if "continue" not in answer:
                break
            params = {**params, **answer["continue"]}
        out[cls] = found
    return out


def damaged(records: dict) -> set[str]:
    """Records with text the query service destroyed: v2 turns characters beyond U+FFFF into U+FFFD, in every
    answer format (JSON, XML, TSV and CSV; checked on 2026-12-30)."""
    return {sid for sid, r in records.items() if any("\ufffd" in a.value for a in r.attributes)}


def repair(http: HttpClient, records: dict, at: str = "", **kw) -> set[str]:
    """Read the damaged records again from the entity API. Returns the ids repaired."""
    wanted = damaged(records)
    if not wanted:
        return set()
    entities = fetch_entities(http, wanted, **kw)
    named = {v["id"] for e in entities.values() for p in wd.ENTITY_PROPERTIES for v in best_values(e, p)}
    fresh = records_of(entities, fetch_entities(http, named, props="labels", **kw) if named else None, at)
    records.update(fresh)
    return wanted & fresh.keys()
