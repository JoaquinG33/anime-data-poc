"""Measurement-only sources. None of them feeds the catalogue.

Syoboi Calendar   Japanese TV listings, one entry per season. Its commercial terms are not stated.
arm, AnimeAPI     public maps between catalogue ids. They reveal which works Annict holds.
anime-offline-database   size of the rival catalogues, by year and type (archived in July 2026).
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from ..http_client import FetchError, HttpClient

SYOBOI = "https://cal.syoboi.jp/db.php"
SYOBOI_INTERVAL = 1.5  # documented minimum: 1 s, one request at a time
SYOBOI_FIELDS = ("TID,LastUpdate,Title,ShortTitle,TitleYomi,TitleEN,Cat,FirstCh,FirstYear,FirstMonth,"
                 "FirstEndYear,FirstEndMonth,SubTitles")
TV_CATEGORIES = {"1", "10"}  # anime on air, and anime ended or rerun
ARM = "https://raw.githubusercontent.com/kawaiioverflow/arm/master/arm.json"
OFFLINE_DB = ("https://github.com/manami-project/anime-offline-database/releases/download/2026-27/"
              "anime-offline-database-minified.json")
FOREVER = 3650 * 86400


@dataclass(slots=True)
class Listing:
    """One Syoboi Calendar title: normally one season."""

    tid: str
    title: str
    kana: str
    category: str
    year: int | None
    month: int | None
    end_year: int | None
    end_month: int | None
    channel: str
    episodes: int
    updated: str


def _int(text: str | None) -> int | None:
    return int(text) if text and text.isdigit() and int(text) else None


def parse_listings(xml: bytes) -> list[Listing]:
    # The feed contains control characters that XML 1.0 forbids.
    root = ET.fromstring(re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]", b"", xml))
    code = root.findtext("Result/Code")
    if code != "200":
        raise FetchError(f"Syoboi Calendar answered {code}")
    out = []
    for item in root.iter("TitleItem"):
        get = lambda name: (item.findtext(name) or "").strip()  # noqa: E731
        numbers = re.findall(r"^\*(\d+)\*", get("SubTitles"), re.M)
        out.append(Listing(get("TID"), get("Title"), get("TitleYomi"), get("Cat"), _int(get("FirstYear")),
                           _int(get("FirstMonth")), _int(get("FirstEndYear")), _int(get("FirstEndMonth")),
                           get("FirstCh"), len(set(numbers)), get("LastUpdate")))
    return out


def fetch_listings(http: HttpClient) -> list[Listing]:
    index = http.fetch(SYOBOI, params={"Command": "TitleLookup", "TID": "*", "Fields": "TID"}, ttl=FOREVER)
    tids = sorted({int(t) for t in re.findall(rb"<TID>(\d+)</TID>", index)})
    out = []
    for start in range(0, len(tids), 100):
        batch = ",".join(map(str, tids[start:start + 100]))
        out += parse_listings(http.fetch(
            SYOBOI, params={"Command": "TitleLookup", "TID": batch, "Fields": SYOBOI_FIELDS}, ttl=FOREVER))
    return out


def save_listings(rows: list[Listing], path: Path) -> None:
    path.write_text(json.dumps([asdict(r) for r in rows], ensure_ascii=False), encoding="utf-8")


def load_listings(path: Path) -> list[Listing]:
    return [Listing(**r) for r in json.loads(path.read_text(encoding="utf-8"))]


@dataclass(slots=True)
class IdMap:
    """Ids known to belong to the same season, from arm."""

    annict: set[str]
    by_tid: dict[str, list[dict]]
    by_mal: dict[str, dict]
    by_anilist: dict[str, dict]

    def annict_for_tid(self, tid: str) -> bool:
        return any(row.get("annict_id") for row in self.by_tid.get(tid, ()))


def load_id_map(path: Path) -> IdMap:
    rows = json.loads(path.read_text(encoding="utf-8"))
    by_tid, by_mal, by_anilist = defaultdict(list), {}, {}
    for row in rows:
        if tid := row.get("syobocal_tid"):
            by_tid[str(tid)].append(row)
        if mal := row.get("mal_id"):
            by_mal[str(mal)] = row
        if anilist := row.get("anilist_id"):
            by_anilist[str(anilist)] = row
    return IdMap({str(r["annict_id"]) for r in rows if r.get("annict_id")}, dict(by_tid), by_mal, by_anilist)


def load_rivals(path: Path) -> list[dict]:
    """Rival universe: type, year and MyAnimeList/AniList ids of every entry."""
    out = []
    for entry in json.loads(path.read_text(encoding="utf-8"))["data"]:
        ids = {"mal": set(), "anilist": set()}
        for url in entry["sources"]:
            if m := re.match(r"https://(myanimelist\.net|anilist\.co)/anime/(\d+)", url):
                ids["mal" if m.group(1).startswith("my") else "anilist"].add(m.group(2))
        out.append({"type": entry["type"], "year": entry.get("animeSeason", {}).get("year"), **ids,
                    "tags": set(entry.get("tags") or ())})
    return out
