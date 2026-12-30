"""MADB adapter: monthly JSON-LD releases published on GitHub.

Datasets used
  207 regular TV series, 208 TV specials, 210 films -> productions
  201 TV programmes aired since 2020 -> broadcast evidence only (no series link exists)
Dataset 209 is excluded: its rows are DVD/VHS volumes, not productions.
"""

from __future__ import annotations

import json
import re
import zipfile
from collections.abc import Iterator
from pathlib import Path

from ..http_client import HttpClient
from ..models import BROADCAST, WORK, Attribute, SourceRecord
from ..normalize import has_japanese, parse_date, title_key
from .base import utc_now

RELEASES_URL = "https://api.github.com/repos/mediaarts-db/dataset/releases/latest"
DATASETS = {"207": "tv", "208": "special", "210": "movie"}
BROADCAST_DATASET = "201"
BROADCAST_SINCE = "2020-01-01"
MIN_AIRINGS = 3  # single airings are mostly episode titles or listings noise

_STUDIO_ROLE = re.compile(r"\[[^\]]*アニメーション制作[^\]]*\]\s*([^／\[]+)")
_LISTING_NOISE = re.compile(r"【[^】]*】|\[[^\]]*\]|▽.*$|[＃♯#]\s*[0-9０-９]+.*$|第[0-9０-９]+話.*$")


def as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def plain(value) -> str:
    """First plain string of a JSON-LD value (language-tagged values are skipped)."""
    return next((v.strip() for v in as_list(value) if isinstance(v, str) and v.strip()), "")


def tagged(value, lang: str) -> list[str]:
    return [
        v["@value"].strip()
        for v in as_list(value)
        if isinstance(v, dict) and v.get("@language") == lang and v.get("@value", "").strip()
    ]


def clean_listing_title(title: str) -> str:
    return re.sub(r"\s+", " ", _LISTING_NOISE.sub("", title)).strip()


class MadbProvider:
    name = "madb"
    license_id = "madb-terms-2024"
    min_interval = 1.0

    def _attr(self, name: str, value: str, field: str, **kw) -> Attribute:
        return Attribute(name, value, source_field=field, license_id=self.license_id, **kw)

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        release = http.fetch_json(RELEASES_URL, ttl=86400)
        version = release["tag_name"]
        assets = {a["name"]: a["browser_download_url"] for a in release["assets"]}
        now = utc_now()
        for number, fmt in DATASETS.items():
            for row in self._load(http, work_dir, assets, version, number):
                yield self.parse_production(row, fmt, version, now)
        rows = self._load(http, work_dir, assets, version, BROADCAST_DATASET)
        yield from self.parse_broadcasts(rows, version, now)

    def _load(self, http, work_dir, assets, version, number) -> list[dict]:
        name = f"metadata{number}_json.zip"
        path = http.download(assets[name], work_dir / version / name)
        with zipfile.ZipFile(path) as archive:
            member = next(n for n in archive.namelist() if n.endswith(".json"))
            return json.loads(archive.read(member))["@graph"]

    def parse_production(self, row: dict, fmt: str, version: str, now: str) -> SourceRecord:
        attr = self._attr
        out: list[Attribute] = []
        name = row.get("schema:name")
        main = plain(name) or plain(row.get("rdfs:label"))
        if main:
            field = "title_ja" if has_japanese(main) else "title_alt"
            out.append(attr(field, main, "schema:name", lang="ja" if field == "title_ja" else None))
        out += [attr("title_kana", v, "schema:name@ja-hrkt", lang="ja-Hrkt") for v in tagged(name, "ja-hrkt")]
        out += [attr("title_romaji", v, "schema:name@ja-latn", lang="ja-Latn") for v in tagged(name, "ja-latn")]
        out += [attr("title_intl", v, "schema:name@en", lang="en") for v in tagged(name, "en")]
        for target, fields in (
            ("start_date", ("schema:startDate", "schema:datePublished")),
            ("end_date", ("schema:endDate",)),
        ):
            for field in fields:
                if parsed := parse_date(plain(row.get(field))):
                    out.append(attr(target, parsed[0], field, qualifier=parsed[1]))
                    break
        out.append(attr("format", fmt, "@type"))
        if fmt == "tv":  # each MADB series is one broadcast run, usually a single season
            out.append(attr("note_flag", "single_run", "@type", derived=True))
        for field in ("schema:numberOfEpisodes", "ma:numberOfPrograms"):
            count = plain(row.get(field))
            if count.isdigit() and int(count) > 0:
                out.append(attr("episode_count", count, field))
                break
        seen: set[str] = set()
        for field in ("schema:productionCompany", "schema:contributor"):
            for match in _STUDIO_ROLE.finditer(plain(row.get(field))):
                studio = match.group(1).strip()
                if studio and studio not in seen:
                    seen.add(studio)
                    out.append(attr("studio", studio, field, lang="ja"))
        for parent in as_list(row.get("schema:isPartOf")):
            out.append(attr("relation", parent["@id"].rsplit("/", 1)[-1], "schema:isPartOf", qualifier="part_of"))
        return SourceRecord(
            self.name, row["schema:identifier"], WORK, fmt, row["@id"], version, now, out
        )

    def parse_broadcasts(self, rows: list[dict], version: str, now: str) -> Iterator[SourceRecord]:
        """Group recent airings by title. Dates are first/last airing observed, not a premiere."""
        groups: dict[str, dict] = {}
        for row in rows:
            aired = plain(row.get("schema:datePublished"))
            if aired < BROADCAST_SINCE or row.get("schema:isPartOf"):
                continue
            title = clean_listing_title(plain(row.get("schema:name")))
            key = title_key(title)
            if not key:
                continue
            group = groups.setdefault(key, {"title": title, "dates": set(), "url": row["@id"], "tv": set()})
            group["dates"].add(aired)
            if station := plain(row.get("schema:publisher")):
                group["tv"].add(station)
        for key, group in groups.items():
            if len(group["dates"]) < MIN_AIRINGS:
                continue
            first = parse_date(min(group["dates"]))
            out = [
                self._attr("title_ja", group["title"], "schema:name", lang="ja", derived=True),
                self._attr("format", "tv", "@type"),
                self._attr("note_flag", "airing_dates_observed", "schema:datePublished",
                           qualifier=str(len(group["dates"])), derived=True),
            ]
            if first:
                out.append(self._attr("start_date", first[0], "min(schema:datePublished)",
                                      qualifier="first_observed", derived=True))
            out += [self._attr("broadcaster", s, "schema:publisher") for s in sorted(group["tv"])[:5]]
            yield SourceRecord(self.name, f"broadcast:{key}", BROADCAST, "tv", group["url"], version, now, out)
