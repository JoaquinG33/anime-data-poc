"""Spanish display helpers. Raw labels and date precision remain in the catalogue."""

from __future__ import annotations

import sqlite3
from datetime import date

from .queries import KINDS

MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)
FIELDS = {
    "title_intl": "Título internacional",
    "title_ja": "Título japonés",
    "title_alt": "Otro título",
    "title_kana": "Lectura",
    "title_romaji": "Romanización",
    "start_date": "Estreno",
    "end_date": "Final",
    "format": "Formato",
    "season_count": "Temporadas declaradas",
    "episode_count": "Episodios",
    "season_number": "Número de temporada",
    "studio": "Estudio",
    "genre": "Género",
    "relation": "Relación",
    "franchise_title": "Franquicia",
    "note_flag": "Observación",
}
NOTES = {
    "episode_count": "La fuente da varios totales de episodios. Puedes registrar los que viste sin un límite.",
    "season_count": "La fuente da varios totales de temporadas. Aquí solo ves las identificadas.",
    "ordinal_over_total": "La serie declara menos temporadas que las que existen: el total no está al día.",
    "season_after_end": "Hay temporadas posteriores al final declarado de la serie.",
    "series_end_outdated": "El final que declara la serie es el de una temporada anterior.",
    "season_before_start": "Una temporada figura con fecha anterior al estreno de la serie.",
    "season_order": "Las fechas de dos temporadas contradicen su numeración.",
    "season_episode_sum": "Las temporadas suman más episodios que el total declarado de la serie.",
    "series_episodes_outdated": "El total de episodios de la serie solo cuenta las primeras temporadas.",
    "same_title_date": "Otra ficha tiene el mismo título, formato y estreno. Comprueba cuál es la tuya antes de guardar.",
    "twin_season": "La fuente tiene otra ficha de esta misma temporada. Se muestra una sola.",
    "ordinal_from_title": "La fuente no declara un número válido. Se leyó del título.",
    "series_from_title": "La fuente no declara a qué serie pertenece. Se leyó del título.",
}


def readable_date(value: str | None) -> str:
    if not value:
        return "Sin fecha"
    parts = value.split("-")
    if len(parts) == 1:
        return value
    month_year = f"{MONTHS[int(parts[1]) - 1]} de {parts[0]}"
    return f"{int(parts[2])} de {month_year}" if len(parts) == 3 else month_year


def future(value: str | None) -> bool:
    return bool(value and value > date.today().isoformat()[: len(value)])


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def glyph(row: sqlite3.Row) -> str:
    """A visual initial from an existing name. Never a replacement title or a search key."""
    for name in (row["japanese"], row["title"]):
        if name:
            for char in name:
                if char.isalnum():
                    return char.upper()[0]
    return row["title"][0]


def display_title(row: sqlite3.Row) -> str:
    if row["parent"]:
        return f"{row['series']} · Temporada {row['ordinal']}"
    return row["title"]


def describe(facts: list[sqlite3.Row], item: sqlite3.Row) -> dict:
    aliases, studios, genres = {}, {}, {}
    for f in facts:
        if f["name"].startswith("title_") and f["value"] not in (item["title"], item["japanese"]):
            aliases.setdefault(f["value"], f["lang"])
        if f["name"] in ("studio", "genre"):
            target = studios if f["name"] == "studio" else genres
            target.setdefault(f["qualifier"] or f["value"], f)
    return {"aliases": aliases, "studios": list(studios.values()), "genres": list(genres.values())}


def fact_value(fact: sqlite3.Row) -> str:
    if fact["name"] == "format":
        return KINDS.get(fact["value"], fact["value"])
    if fact["name"] in ("start_date", "end_date"):
        return readable_date(fact["value"])
    return fact["value"]
