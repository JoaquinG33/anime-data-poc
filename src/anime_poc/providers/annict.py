"""Annict adapter (GraphQL). Needs a personal token in ANNICT_TOKEN; without it nothing is fetched.

Terms in force since 2026-11-25 (https://annict.com/terms/api): commercial use allowed; works may be
stored without limit; bulk data must never be exposed to third parties; images are not licensed;
commercial AI/ML use needs permission. Only works are read, never user data.

Annict asks bulk readers to send one request at a time and to spread a full copy over hours or days
(https://wikino.app/s/annict/pages/419): hence the long interval and the sessions that can be resumed.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ..http_client import FetchError, HttpClient
from ..models import WORK, Attribute, SourceRecord
from ..normalize import has_japanese
from .base import utc_now

ENDPOINT = "https://api.annict.com/graphql"
TOKEN_VARIABLE = "ANNICT_TOKEN"
PAGE = 50
JAPAN = timezone(timedelta(hours=9))
MEDIA = {"TV": "tv", "MOVIE": "movie", "OVA": "ova", "WEB": "ona", "OTHER": "unknown"}
QUARTER = {"WINTER": "01", "SPRING": "04", "SUMMER": "07", "AUTUMN": "10"}

# Field names checked against the public schema of the service on 2026-12-30.
QUERY = """
query Works($ids: [Int!], $first: Int!) {
  searchWorks(first: $first, annictIds: $ids) {
    pageInfo { hasNextPage }
    nodes {
      annictId title titleKana titleRo titleEn media seasonYear seasonName
      episodesCount noEpisodes malAnimeId syobocalTid
      programs(first: 1, orderBy: {field: STARTED_AT, direction: ASC}) { nodes { startedAt rebroadcast } }
      seriesList(first: 5) { nodes { annictId name } }
    }
  }
}
"""

NEWEST = """
query Newest($first: Int!) {
  searchWorks(first: $first, orderBy: {field: CREATED_AT, direction: DESC}) { nodes { annictId } }
}
"""


class Paused(FetchError):
    """The session reached its limit of pages. What was read is cached: the next session continues."""


def is_premiere(day: str, work: dict) -> bool:
    """The first programme that Annict lists for an old work is often a rerun: its own quarter tells them apart."""
    year, quarter = work.get("seasonYear"), QUARTER.get(work.get("seasonName") or "")
    if not year:
        return False
    month = int(day[:4]) * 12 + int(day[5:7])
    first = year * 12 + int(quarter or 1)
    return first - 1 <= month <= first + (3 if quarter else 12)


def _japanese_day(moment: str | None) -> tuple[str, str] | None:
    """Times come in UTC; the premiere date is the one in Japan."""
    if not moment:
        return None
    return datetime.fromisoformat(moment).astimezone(JAPAN).date().isoformat(), "day"


class AnnictProvider:
    name = "annict"
    license_id = "annict-api-terms-2026"
    min_interval = 20.0  # the limit is 600 per minute, but a full copy (about 370 pages) must take hours
    cache_days = 7  # time to finish a copy split into sessions

    def __init__(self, pages: int | None = None) -> None:
        self.pages = pages  # most requests to send in this session

    def _attr(self, name: str, value: str, field: str, **kw) -> Attribute:
        return Attribute(name, value, source_field=field, license_id=self.license_id, **kw)

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        """Read the works by ranges of ids.

        The cursors of Annict are plain offsets and many works share their creation time, so following them
        repeats some works and silently skips others (32 of the first 300 on 2026-12-30).
        """
        token = os.environ.get(TOKEN_VARIABLE, "").strip()
        if not token:
            raise FetchError(f"Annict needs a personal access token in {TOKEN_VARIABLE}")
        now, read = utc_now(), 0

        def ask(query: str, **variables) -> dict:
            if self.pages is not None and http.network_requests >= self.pages:
                raise Paused(f"{read} works read so far; run the same command again to continue")
            answer = http.post_json(ENDPOINT, json.dumps({"query": query, "variables": variables}),
                                    headers={"Authorization": f"Bearer {token}"}, ttl=self.cache_days * 86400)
            if answer.get("errors") or not answer.get("data"):
                raise FetchError(f"Annict rejected the query: {str(answer.get('errors'))[:200]}")
            return answer["data"]["searchWorks"]

        last = max((w["annictId"] for w in ask(NEWEST, first=PAGE)["nodes"] if w), default=0)
        for start in range(1, last + 1, PAGE):
            ids = list(range(start, start + PAGE))
            page = ask(QUERY, ids=ids, first=PAGE)
            works = {w["annictId"]: w for w in page["nodes"] if w}
            if page["pageInfo"]["hasNextPage"] or len(works) != len(page["nodes"]) or not works.keys() <= set(ids):
                raise FetchError(f"Annict gave an incomplete or unexpected answer for the ids from {start}")
            for sid in sorted(works):
                read += 1
                yield self.parse_work(works[sid], now)

    def parse_work(self, work: dict, now: str) -> SourceRecord:
        attr, sid = self._attr, str(work["annictId"])
        out = [attr("title_ja" if has_japanese(work["title"]) else "title_alt", work["title"], "title")]
        for name, field, lang in (("title_kana", "titleKana", "ja-Hrkt"), ("title_romaji", "titleRo", "ja-Latn"),
                                  ("title_intl", "titleEn", "en")):
            if value := (work.get(field) or "").strip():
                out.append(attr(name, value, field, lang=lang))
        programs = (work.get("programs") or {}).get("nodes") or []
        first = programs[0] if programs else {}
        start = None if first.get("rebroadcast") else _japanese_day(first.get("startedAt"))
        if start and is_premiere(start[0], work):
            out.append(attr("start_date", start[0], "programs.startedAt", qualifier=start[1], derived=True))
        elif work.get("seasonYear"):
            # A broadcast quarter only bounds the premiere: keep the year and never invent the month.
            out.append(attr("start_date", str(work["seasonYear"]), "seasonYear", qualifier="year"))
        if work.get("seasonYear") and work.get("seasonName") in QUARTER:
            out.append(attr("note_flag", f"{work['seasonYear']}-{work['seasonName'].lower()}", "seasonName",
                            qualifier="broadcast_quarter"))
        fmt = MEDIA.get(work.get("media") or "", "unknown")
        if fmt != "unknown":
            out.append(attr("format", fmt, "media"))
        if fmt == "tv":  # one entry per season
            out.append(attr("note_flag", "single_run", "media", derived=True))
        if work.get("episodesCount") and not work.get("noEpisodes"):
            out.append(attr("episode_count", str(work["episodesCount"]), "episodesCount"))
        for field, scheme in (("malAnimeId", "myanimelist"), ("syobocalTid", "syobocal")):
            if work.get(field):
                out.append(attr("external_id", str(work[field]), field, qualifier=scheme))
        for series in (work.get("seriesList") or {}).get("nodes") or []:
            if series:
                out.append(attr("relation", str(series["annictId"]), "seriesList", qualifier="part_of_series"))
        return SourceRecord(self.name, sid, WORK, fmt, f"https://annict.com/works/{sid}", "live-api", now, out)
