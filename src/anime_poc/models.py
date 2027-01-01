"""Provider-neutral data model. See docs/DATA_MODEL.md."""

from __future__ import annotations

from dataclasses import dataclass, field

# Level: what the record describes. Records of different levels are never merged.
WORK = "work"
SEASON = "season"
FRANCHISE = "franchise"
BROADCAST = "broadcast"  # titles observed in TV listings; evidence, not a production
LEVELS = frozenset({WORK, SEASON, FRANCHISE, BROADCAST})

FORMATS = frozenset({"tv", "movie", "ova", "ona", "special", "short", "unknown"})

ATTRIBUTES = frozenset(
    {
        "title_ja",
        "title_kana",
        "title_romaji",
        "title_intl",
        "title_alt",
        "start_date",
        "end_date",
        "format",
        "season_count",
        "season_number",  # ordinal qualified by its parent series
        "franchise_title",  # label qualified by the franchise id
        "episode_count",
        "studio",
        "genre",
        "synopsis",
        "status",
        "relation",
        "external_id",
        "country",
        "broadcaster",
        "note_flag",
    }
)
TITLE_ATTRIBUTES = ("title_ja", "title_kana", "title_romaji", "title_intl", "title_alt")


@dataclass(frozen=True, slots=True)
class Attribute:
    """One value, always traceable to a provider field and a licence."""

    name: str
    value: str
    lang: str | None = None
    qualifier: str | None = None  # date precision, id scheme or relation type
    source_field: str = ""
    derived: bool = False  # True when the PoC computed it instead of copying it
    license_id: str = ""

    def __post_init__(self) -> None:
        if self.name not in ATTRIBUTES:
            raise ValueError(f"unknown attribute {self.name!r}")
        if not self.value:
            raise ValueError(f"empty value for {self.name}: omit the attribute instead")


@dataclass(slots=True)
class SourceRecord:
    provider: str
    source_id: str
    level: str
    format: str
    url: str
    dataset_version: str
    retrieved_at: str
    attributes: list[Attribute] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.level not in LEVELS:
            raise ValueError(f"unknown level {self.level!r}")
        if self.format not in FORMATS:
            raise ValueError(f"unknown format {self.format!r}")

    def values(self, name: str) -> list[str]:
        return [a.value for a in self.attributes if a.name == name]

    def first(self, name: str) -> Attribute | None:
        return next((a for a in self.attributes if a.name == name), None)
