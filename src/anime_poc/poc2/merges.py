"""How often does Wikidata merge two items? Every merge leaves a dated redirect pointing at the surviving item."""

from __future__ import annotations

from collections import Counter

from ..evaluation import ratio_row
from ..http_client import HttpClient, mediawiki_ok
from . import references
from ..providers.wikidata_entities import API

BATCH = 50


def _pages(http: HttpClient, params: dict[str, str]) -> list[dict]:
    """All the pages of one query, following its continuation."""
    out, more = [], {}
    while True:
        answer = http.fetch_json(API, params={"action": "query", "format": "json", "formatversion": "2", **params, **more},
                                 ttl=references.FOREVER, valid=mediawiki_ok)
        out += answer.get("query", {}).get("pages", [])
        if "continue" not in answer:
            return out
        more = answer["continue"]


def fetch(http: HttpClient, ids: list[str]) -> list[dict]:
    """Redirect, destination and date of every item merged into one of ``ids``."""
    into = {}
    for start in range(0, len(ids), BATCH):
        for page in _pages(http, {"titles": "|".join(ids[start:start + BATCH]), "prop": "redirects", "rdlimit": "max"}):
            into |= {r["title"]: page["title"] for r in page.get("redirects", ()) if r["ns"] == 0}
    dates, found = {}, sorted(into)
    for start in range(0, len(found), BATCH):
        for page in _pages(http, {"titles": "|".join(found[start:start + BATCH]), "prop": "revisions", "rvprop": "timestamp"}):
            dates[page["title"]] = page["revisions"][0]["timestamp"]
    return [{"old": q, "into": into[q], "at": dates.get(q, "")} for q in found]


def table(merges: list[dict], records: int) -> list[dict]:
    years = Counter(m["at"][:4] for m in merges)
    return [{"year": y or "unknown", **ratio_row("items_merged_into_one_of_ours", n, records)} for y, n in sorted(years.items())]
