"""TVmaze adapter: paginated show index plus one detail call (akas and seasons) per show."""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..http_client import HttpClient, NotFound
from ..models import WORK, Attribute, SourceRecord
from ..normalize import has_japanese, parse_date
from .base import utc_now

API = "https://api.tvmaze.com"
_ID_SCHEMES = {"thetvdb": "tvdb_series", "imdb": "imdb"}


def is_anime(show: dict) -> bool:
    """TVmaze has no anime type: rely on its genre, or on Japanese-language animation."""
    if "Anime" in (show.get("genres") or []):
        return True
    return show.get("type") == "Animation" and show.get("language") == "Japanese"


def strip_html(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", text)).replace("\xa0", " ").strip()


class TvmazeProvider:
    name = "tvmaze"
    license_id = "cc-by-sa-4.0-tvmaze"
    min_interval = 0.5  # documented limit: at least 20 calls every 10 seconds per IP

    def __init__(self, detail_ids: Iterable[str] | None = None) -> None:
        """``detail_ids`` limits the detail calls; None means index data only."""
        self.detail_ids = set(detail_ids or ())

    def _attr(self, name: str, value: str, field: str, **kw) -> Attribute:
        return Attribute(name, value, source_field=field, license_id=self.license_id, **kw)

    def fetch(self, http: HttpClient, work_dir: Path) -> Iterator[SourceRecord]:
        now = utc_now()
        for show in self.iter_index(http):
            if not is_anime(show):
                continue
            if str(show["id"]) in self.detail_ids:
                show = self.fetch_detail(http, str(show["id"])) or show
            yield self.parse_show(show, now)

    def iter_index(self, http: HttpClient) -> Iterator[dict]:
        page = 0
        while True:
            try:
                yield from http.fetch_json(f"{API}/shows", params={"page": str(page)}, ttl=30 * 86400)
            except NotFound:
                return
            page += 1

    def fetch_detail(self, http: HttpClient, show_id: str) -> dict | None:
        try:
            return http.fetch_json(f"{API}/shows/{show_id}?embed[]=akas&embed[]=seasons", ttl=30 * 86400)
        except NotFound:
            return None

    def search(self, http: HttpClient, query: str) -> list[dict]:
        return [r["show"] for r in http.fetch_json(f"{API}/search/shows", params={"q": query}, ttl=30 * 86400)]

    def parse_show(self, show: dict, now: str) -> SourceRecord:
        attr = self._attr
        out: list[Attribute] = [
            attr("title_ja" if has_japanese(show["name"]) else "title_intl", show["name"], "name")
        ]
        embedded = show.get("_embedded") or {}
        seen = {show["name"]}
        for aka in embedded.get("akas") or []:
            name = (aka.get("name") or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            # "country: null" means the show's original country.
            country = (aka.get("country") or {}).get("code")
            from_japan = country == "JP" or (country is None and show.get("language") == "Japanese")
            if from_japan:
                field = "title_ja" if has_japanese(name) else "title_romaji"
                out.append(attr(field, name, "akas.name", lang="ja" if field == "title_ja" else None))
            else:
                out.append(attr("title_alt", name, "akas.name", qualifier=country))
        for target, field in (("start_date", "premiered"), ("end_date", "ended")):
            if parsed := parse_date(show.get(field) or ""):
                out.append(attr(target, parsed[0], field, qualifier=parsed[1]))
        # Not stated by TVmaze: web-only shows are reported as ONA and flagged as derived.
        fmt = "tv" if show.get("network") else "ona" if show.get("webChannel") else "unknown"
        if fmt != "unknown":
            out.append(attr("format", fmt, "network/webChannel", derived=True))
        if status := show.get("status"):
            out.append(attr("status", status, "status"))
        out += [attr("genre", g, "genres", lang="en") for g in show.get("genres") or [] if g != "Anime"]
        if summary := strip_html(show.get("summary") or ""):
            out.append(attr("synopsis", summary, "summary", lang="en"))
        for field, scheme in _ID_SCHEMES.items():
            if value := (show.get("externals") or {}).get(field):
                out.append(attr("external_id", str(value), f"externals.{field}", qualifier=scheme))
        seasons = embedded.get("seasons") or []
        if seasons:
            out.append(attr("season_count", str(len(seasons)), "seasons", derived=True))
            orders = [s.get("episodeOrder") for s in seasons]
            if all(orders):
                out.append(attr("episode_count", str(sum(orders)), "seasons.episodeOrder", derived=True))
        channel = show.get("network") or show.get("webChannel") or {}
        if channel.get("name"):
            out.append(attr("broadcaster", channel["name"], "network/webChannel"))
        return SourceRecord(self.name, str(show["id"]), WORK, fmt, show["url"], "live-api", now, out)
