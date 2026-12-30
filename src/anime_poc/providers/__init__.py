"""Provider registry: the only place that lists the available sources."""

from .base import Provider
from .madb import MadbProvider
from .tvmaze import TvmazeProvider
from .wikidata import WikidataProvider

PROVIDERS: dict[str, Provider] = {
    p.name: p for p in (WikidataProvider(), MadbProvider(), TvmazeProvider())
}

__all__ = ["PROVIDERS", "Provider"]
