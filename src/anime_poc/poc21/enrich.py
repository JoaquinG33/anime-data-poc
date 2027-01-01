"""What Wikidata states and the first adapter leaves out: names in every language, order and relations, and the origin
that each value declares. Everything is CC0 and comes from the entity API, with the scope of the adapter unchanged.

The published stores stay as they are: this content lives apart and is attached to the records in memory.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from ..http_client import HttpClient
from ..models import Attribute, SourceRecord
from ..providers import wikidata as wd
from ..providers import wikidata_entities as api

FOREVER = 3650 * 86400
READ_BEFORE = {"ja", "en", "mul"}
TRACED = {"P580": "start_date", "P577": "start_date", "P4086": "myanimelist", "P11648": "syobocal"}
# Origins that copy from each other count as one: see docs/poc2_1/CRITERIA.md.
UPSTREAM = {"Q4044680": "mal", "myanimelist.net": "mal", "P4086": "mal", "Q86470198": "mal", "anilist.co": "mal", "P8729": "mal",
            "cal.syoboi.jp": "syoboi", "P11648": "syoboi", "annict.com": "syoboi",
            "Q56193019": "anidb", "anidb.net": "anidb", "P5646": "anidb", "Q37312": "imdb", "www.imdb.com": "imdb"}
UNSTATED = "unstated"


def origins(claim: dict) -> set[str]:
    """Where a statement says that it comes from. Without references nothing can be said."""
    out = set()
    for reference in claim.get("references") or []:
        for prop, snaks in reference["snaks"].items():
            for snak in snaks:
                value = (snak.get("datavalue") or {}).get("value")
                if prop in ("P248", "P143"):
                    out.add(UPSTREAM.get(value["id"], value["id"]))
                elif prop in ("P854", "P4656") and "//" in str(value):
                    host = str(value).split("/")[2].removeprefix("www.")
                    out.add("wikipedia" if host.endswith("wikipedia.org") else UPSTREAM.get(host, UPSTREAM.get("www." + host, host)))
                elif prop in UPSTREAM:
                    out.add(UPSTREAM[prop])
    return out


def _qualifier(claim: dict, prop: str) -> str:
    for snak in (claim.get("qualifiers") or {}).get(prop, []):
        value = (snak.get("datavalue") or {}).get("value")
        if value:
            return value["id"] if isinstance(value, dict) else str(value)
    return ""


def _links(entity: dict, prop: str) -> list[dict]:
    claims = [c for c in (entity.get("claims") or {}).get(prop, []) if c["mainsnak"]["snaktype"] == "value" and c["rank"] != "deprecated"]
    return [{"id": c["mainsnak"]["datavalue"]["value"]["id"], "ordinal": _qualifier(c, "P1545"),
             "before": _qualifier(c, "P155"), "after": _qualifier(c, "P156")} for c in claims]


def extra_of(entity: dict) -> dict:
    traced = defaultdict(set)
    for prop, name in TRACED.items():
        for claim in (entity.get("claims") or {}).get(prop, []):
            traced[name] |= origins(claim) or {UNSTATED}
    return {
        "labels": {lang: v["value"] for lang, v in sorted((entity.get("labels") or {}).items())},
        "aliases": {lang: [a["value"] for a in v] for lang, v in sorted((entity.get("aliases") or {}).items())},
        "series": _links(entity, "P179"), "parts": _links(entity, "P527"), "whole": _links(entity, "P361"),
        "before": [x["id"] for x in _links(entity, "P155")], "after": [x["id"] for x in _links(entity, "P156")],
        "origin": {name: sorted(found) for name, found in sorted(traced.items())}}


def collect(cache: Path, target: Path) -> dict:
    """Read every item in scope. With the cache of the last complete reading there are no requests."""
    with HttpClient(cache, min_interval=0.65) as http:
        ids = sorted(set().union(*api.search_scope(http, ttl=FOREVER).values()))
        out = {}
        for batch in wd.batched(ids, api.PER_REQUEST):
            out |= {q: extra_of(e) for q, e in api.fetch_entities(http, batch, ttl=FOREVER).items() if api.usable(e)}
        requests = http.network_requests
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False), encoding="utf-8")
    return {"items": len(out), "network_requests": requests}


def load(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def with_names(records: dict[str, SourceRecord], extra: dict[str, dict]) -> dict[str, SourceRecord]:
    """Copies of the Wikidata records with the names in the languages that the adapter does not read."""
    out = {}
    for sid, r in records.items():
        found = extra.get(sid, {})
        names = [(f"label@{lang}", lang, v) for lang, v in found.get("labels", {}).items() if lang not in READ_BEFORE]
        names += [(f"alias@{lang}", lang, v) for lang, vs in found.get("aliases", {}).items() if lang not in READ_BEFORE for v in vs]
        added = [Attribute("title_alt", v, lang=lang, source_field=field, license_id="cc0-1.0") for field, lang, v in names if v]
        out[sid] = SourceRecord(r.provider, r.source_id, r.level, r.format, r.url, r.dataset_version, r.retrieved_at,
                                [*r.attributes, *added]) if added else r
    return out
