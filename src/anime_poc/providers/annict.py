"""Annict adapter (GraphQL). Needs a personal token in ANNICT_TOKEN; without it nothing is fetched.

Terms in force since 2026-11-25 (https://annict.com/terms/api): commercial use allowed; works may be
stored without limit; bulk data must never be exposed to third parties; images are not licensed;
commercial AI/ML use needs permission. Only works are read, never user data.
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
query Works($after: String, $first: Int!) {
  searchWorks(first: $first, after: $after, orderBy: {field: CREATED_AT, direction: ASC}) {
    pageInfo { hasNextPage endCursor }
    nodes {
      annictId title titleKana titleRo titleEn media seasonYear seasonName
      episodesCount noEpisodes malAnimeId syobocalTid
      programs(first: 1, orderBy: {field: STARTED_AT, direction: ASC}) { nodes { startedAt } }
      seriesList(first: 5) { nodes { annictId name } }
    }
  }
}
"""


def _japanese_day(moment: str | None) -> tuple[str, str] | None:
    """Times come in UTC; the premiere date is the one in Japan."""
    if not moment:
        return None
    return datetime.fromisoformat(moment).astimezone(JAPAN).date().isoformat(), "day"


class AnnictProvider:
    name = "annict"
    license_id = "annict-api-terms-2026"
    min_interval = 1.0  # documented limit with a token: 600 per minute; bulk reads should be spread out

    def _attr(self, name: str, value: str, field: str, **kw) -> Attribute:
        return Attribute(name, value, source_field=field, license_id=self.license_id, **kw)

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        token = os.environ.get(TOKEN_VARIABLE)
        if not token:
            raise FetchError(f"Annict needs a personal access token in {TOKEN_VARIABLE}")
        now, cursor = utc_now(), None
        while True:
            body = json.dumps({"query": QUERY, "variables": {"after": cursor, "first": PAGE}})
            answer = http.post_json(ENDPOINT, body, headers={"Authorization": f"Bearer {token}"})
            if answer.get("errors") or not answer.get("data"):
                raise FetchError(f"Annict rejected the query: {str(answer.get('errors'))[:200]}")
            page = answer["data"]["searchWorks"]
            for work in page["nodes"]:
                if work:
                    yield self.parse_work(work, now)
            if not page["pageInfo"]["hasNextPage"]:
                return
            cursor = page["pageInfo"]["endCursor"]

    def parse_work(self, work: dict, now: str) -> SourceRecord:
        attr, sid = self._attr, str(work["annictId"])
        out = [attr("title_ja" if has_japanese(work["title"]) else "title_alt", work["title"], "title")]
        for name, field, lang in (("title_kana", "titleKana", "ja-Hrkt"), ("title_romaji", "titleRo", "ja-Latn"),
                                  ("title_intl", "titleEn", "en")):
            if value := (work.get(field) or "").strip():
                out.append(attr(name, value, field, lang=lang))
        programs = (work.get("programs") or {}).get("nodes") or []
        start = _japanese_day(programs[0].get("startedAt")) if programs else None
        if start:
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
