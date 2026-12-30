"""Reference list for coverage, from English Wikipedia year categories (titles and QIDs only).

Used only to measure coverage. It never feeds the catalogue. It is NOT independent of Wikidata:
every Wikipedia article has an item, so for Wikidata it measures how well the items are typed.
"""

from __future__ import annotations

import re

from .http_client import FetchError, HttpClient, mediawiki_ok
from .models import TITLE_ATTRIBUTES
from .normalize import title_key

API = "https://en.wikipedia.org/w/api.php"
YEARS = (1980, 1990, 1998, 2004, 2008, 2012, 2016, 2019, 2021, 2023, 2024, 2025)
CATEGORIES = {
    "tv": "Category:{} anime television series debuts",
    "movie": "Category:{} anime films",
    "ova": "Category:{} anime OVAs",
    "ona": "Category:{} anime ONAs",
}


WIKIDATA_API = "https://www.wikidata.org/w/api.php"
FILM = "Q11424"


def _checked(answer: dict) -> dict:
    """MediaWiki reports errors with HTTP 200; without this, a failure looks like an empty category."""
    if "error" in answer:
        raise FetchError(f"MediaWiki error {answer['error'].get('code')}: clear the cache folder and retry")
    return answer


def fetch_frame(http: HttpClient) -> list[dict]:
    rows = []
    for year in YEARS:
        for fmt, pattern in CATEGORIES.items():
            params = {
                "action": "query", "format": "json", "formatversion": "2", "generator": "categorymembers",
                "gcmtitle": pattern.format(year), "gcmtype": "page", "gcmlimit": "500",
                "prop": "pageprops", "ppprop": "wikibase_item", "maxlag": "5",
            }
            while True:
                answer = _checked(http.fetch_json(API, params=params, ttl=30 * 86400, valid=mediawiki_ok))
                for page in answer.get("query", {}).get("pages", []):
                    if page.get("ns") == 0:
                        rows.append({"year": year, "format": fmt, "title": page["title"],
                                     "qid": page.get("pageprops", {}).get("wikibase_item", "")})
                if "continue" not in answer:
                    break
                params = {**params, **answer["continue"]}
    return rows


def frame_coverage(frame: list[dict], records: dict[str, dict], links=()) -> list[dict]:
    """Classify every reference title by how, if at all, each source covers it that year.

    direct   the article's own item is an anime item of our Wikidata scope
    related  an anime item starting that year (+-1) is linked to the article's item
    title    a production starting that year (+-1) has the same title
    linked   (MADB, TVmaze) automatically linked to the article's own Wikidata item. Needed because
             those sources seldom carry the English title used by Wikipedia.
    """
    neighbours: dict[str, set[str]] = {}
    for link in links:
        if link.status == "auto":
            for mine, theirs in ((link.a, link.b), (link.b, link.a)):
                if mine[0] == "wikidata":
                    neighbours.setdefault(mine[1], set()).add(theirs[0])
    linked: dict[str, dict[str, set[int]]] = {p: {} for p in records}
    titled: dict[str, dict[str, set[int]]] = {p: {} for p in records}
    for provider, items in records.items():
        for r in items.values():
            start = r.first("start_date")
            if r.level == "broadcast" or not start:
                continue
            year = int(start.value[:4])
            for a in r.attributes:
                if a.name == "relation" and provider == "wikidata":
                    linked[provider].setdefault(a.value, set()).add(year)
                elif a.name in TITLE_ATTRIBUTES:
                    titled[provider].setdefault(title_key(a.value), set()).add(year)
    out = []
    for row in frame:
        key = title_key(re.sub(r"\s*\([^)]*\)\s*$", "", row["title"]))
        near = {row["year"] - 1, row["year"], row["year"] + 1}
        result = dict(row)
        for provider, items in records.items():
            if provider == "wikidata" and row["qid"] in items:
                how = "direct"
            elif linked[provider].get(row["qid"], set()) & near and row["qid"]:
                how = "related"
            elif titled[provider].get(key, set()) & near:
                how = "title"
            elif provider in neighbours.get(row["qid"], ()):
                how = "linked"
            else:
                how = ""
            result[provider] = how
        out.append(result)
    return out


def fetch_classes(http: HttpClient, qids: list[str]) -> dict[str, list[str]]:
    """Classes (P31) of each item."""
    classes = {}
    for i in range(0, len(qids), 50):
        params = {"action": "wbgetentities", "format": "json", "ids": "|".join(qids[i:i + 50]),
                  "props": "claims", "maxlag": "5"}
        for qid, item in _checked(http.fetch_json(WIKIDATA_API, params=params, ttl=100 * 86400,
                                                             valid=mediawiki_ok))["entities"].items():
            classes[qid] = [c["mainsnak"]["datavalue"]["value"]["id"] for c in item.get("claims", {}).get("P31", [])
                            if "datavalue" in c["mainsnak"]]
    return classes


def gap_reason(qid: str, classes: dict[str, list[str]]) -> str:
    """Why no source covers a reference title."""
    if not qid:
        return "article_without_item"
    found = classes.get(qid, [])
    if not found:
        return "item_without_class"
    return "item_typed_only_as_film" if found == [FILM] else "item_about_something_else"
