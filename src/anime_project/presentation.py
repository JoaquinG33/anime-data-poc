"""Spanish display helpers. Raw labels and date precision remain in the catalogue."""

from __future__ import annotations

import sqlite3
from datetime import date

from anime_poc.normalize import has_japanese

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
    "external_id": "Identificador en otro sitio",
}
SITES = {"myanimelist": "MyAnimeList", "anilist": "AniList", "anime-project": "Anime Project"}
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


# Why a work of an imported file is still without an entry.
REASONS = {
    "not_found": "No hay ninguna ficha con ese identificador ni con ese título.",
    "only_id": "Coincide el identificador, pero no el título ni los episodios.",
    "only_title": "Coincide el título, pero no hay otro dato que lo confirme.",
    "contradiction": "Hay una ficha parecida con otro formato, temporada o número de episodios.",
    "several": "Hay varias fichas posibles.",
    "several_for_one": "Varias obras del archivo corresponden a una misma ficha, por ejemplo dos mitades de una temporada.",
    "moved": "La ficha ya no describe la misma temporada.",
    "too_many": "El archivo dice más episodios vistos de los que tiene la ficha.",
    "unknown_state": "El archivo no dice un estado conocido.",
    "waiting_before": "Ya estaba sin identificar en la lista que exportaste.",
}
ADJUSTMENTS = {
    "planned_with_episodes": "Por ver con episodios vistos: se guarda En pausa.",
    "completed_count": "Completado: se cuentan todos los episodios.",
    "watching_to_the_end": "Viendo con todos los episodios vistos: se guarda Completado.",
    "reversed_dates": "El final es anterior al inicio: las fechas no se copian.",
    "unknown_state": "Estado desconocido en el archivo.",
    "unreadable_count": "El número de episodios vistos no se pudo leer.",
    "unreadable_date": "Una fecha no se pudo leer.",
    "unreadable_score": "La nota no se pudo leer.",
}
RESOLVED = {
    "linked": "Añadida a tu lista.",
    "kept": "Vinculada. Tu registro anterior no cambió.",
    "ignored": "Descartada. Puedes recuperarla en Descartadas.",
    "pending": "Vuelve a estar pendiente.",
}


def imported(done: dict[str, int]) -> str:
    parts = [
        (done["add"], "añadida", "añadidas"),
        (done["update"] + done["conflict"], "actualizada", "actualizadas"),
        (done["kept"], "sin tocar por tus cambios", "sin tocar por tus cambios"),
        (done["same"], "sin novedades", "sin novedades"),
        (done["pending"], "por identificar", "por identificar"),
    ]
    told = [f"{number(n)} {one if n == 1 else many}" for n, one, many in parts if n]
    return f"Importación terminada: {', '.join(told) or 'sin cambios'}."


def score(value: int | None) -> str:
    """Hundredths to the scale of ten that the viewer uses."""
    return f"{value / 10:g}" if value else ""


def spine(row: sqlite3.Row) -> dict:
    """What a shelf would show of this work: its name on the back, filled up to where the viewer is."""
    total, state = row["episodes"], row["state"]
    part = 100 if state == "completed" else 0
    if state in ("watching", "paused", "dropped") and total and row["seen"]:
        part = max(4, min(100, round(100 * row["seen"] / total)))
    name = row["japanese"] or (row["title"] if has_japanese(row["title"]) else None)
    return {"text": name or glyph(row), "japanese": bool(name), "part": part, "state": state or ""}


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
    if fact["name"] == "external_id":
        return f"{SITES.get(fact['qualifier'], fact['qualifier'])} {fact['value']}"
    return fact["value"]
