"""Provider registry: the only place that lists the available sources."""

from .annict import AnnictProvider
from .base import Provider
from .madb import MadbProvider
from .tvmaze import TvmazeProvider
from .wikidata import WikidataProvider

PROVIDERS: dict[str, Provider] = {
    p.name: p for p in (WikidataProvider(), MadbProvider(), TvmazeProvider(), AnnictProvider())
}
# Sources of the first PoC: its published results must not change when a source is added.
BASELINE = ("wikidata", "madb", "tvmaze")

__all__ = ["BASELINE", "PROVIDERS", "Provider"]
