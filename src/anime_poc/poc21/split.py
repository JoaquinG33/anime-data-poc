"""Development and evaluation never share a family of works. Written before the rule, see docs/poc2_1/PROTOCOL.md.

A split by record would leak: the second season of a work tells how its third one is written. The family is the title
without its numbering, so that all the seasons of a work fall on the same side in every source.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable

from ..models import SEASON, SourceRecord
from ..normalize import title_key
from ..poc2.season_coverage import base_title

SALT = "poc2.1:"
DEVELOPMENT, RESERVE = "development", "reserve"
Node = tuple[str, str]


def main_title(r: SourceRecord) -> str:
    return next((v for name in ("title_ja", "title_alt", "title_intl", "title_romaji") for v in r.values(name)), "")


def family_key(r: SourceRecord, items: dict[str, SourceRecord] | None = None) -> str:
    """``items``: records of the same source, to name a season after the series that it belongs to."""
    if r.level == SEASON and items:
        parents = sorted(a.value for a in r.attributes if a.name == "relation" and a.qualifier == "part_of_series")
        for parent in parents:
            if parent in items and (title := main_title(items[parent])):
                return title_key(base_title(title))
    title = main_title(r)
    return title_key(base_title(title)) if title else f"{r.provider}:{r.source_id}"


def side(key: str) -> str:
    return RESERVE if hashlib.sha256((SALT + key).encode()).hexdigest()[0] in "89abcdef" else DEVELOPMENT


def reserved(records: dict[str, SourceRecord], seen_families: Iterable[str]) -> set[str]:
    """Ids whose family is in the reserve and was never looked at."""
    seen = set(seen_families)
    return {sid for sid, r in records.items() if side(k := family_key(r, records)) == RESERVE and k not in seen}
