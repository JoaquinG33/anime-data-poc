"""Spanish display helpers. Raw labels and date precision remain in the catalogue."""

from __future__ import annotations

import re
import sqlite3
from datetime import date

from .discovery import GENRES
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


# One character of the language of the screen for each state. The word is always written beside it.
STAMPS = {"watching": "続", "planned": "予", "paused": "休", "completed": "完", "dropped": "止"}
SEASONS = {"1": "冬", "2": "春", "3": "夏", "4": "秋"}
WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def paint(state: str | None, seen: int | None, total: int | None) -> int | None:
    """How much of the drawing has colour. ``None`` if the source gives no total: a part of the unknown is unknown."""
    if state == "completed":
        return 100
    if not state or state == "planned" or not seen:
        return 0
    return max(3, min(99, round(100 * seen / total))) if total else None


def single(row: sqlite3.Row) -> bool:
    """A work that is seen in one go. The viewer says «I saw it», and does not count episodes."""
    return row["episodes"] == 1 or row["kind"] == "movie" and not row["episodes"]


def paint_series(seasons: list[sqlite3.Row]) -> int:
    """A series takes colour from its seasons, and each one counts the same. Whole only when all of them are."""
    if not any(s["state"] for s in seasons):
        return 100  # it is not on the list: the catalogue shows its works in full colour
    parts = [paint(s["state"], s["seen"], s["episodes"]) or 0 for s in seasons]
    return sum(parts) // len(parts)


def cover(row: sqlite3.Row) -> dict | None:
    """Official art of a work: ``{"url", "credit"}``, with a local address. There is no authorised source yet.

    The cards already know how to show it. See docs/poc2/IMAGES.md for what a source has to grant.
    """
    return None


def day_label(value: str) -> dict:
    """The parts of a whole date, to be set apart on a calendar."""
    day = date.fromisoformat(value)
    return {"week": WEEKDAYS[day.weekday()], "day": day.day, "month": MONTHS[day.month - 1]}


def years_ago(value: str) -> str:
    n = date.today().year - int(value[:4])
    return f"Hace {n} {'año' if n == 1 else 'años'}"


def size_of(title: str) -> str:
    """Long names exist: the type gets smaller before the page gets longer."""
    n = len(title)
    word = 0 if re.search("[\u3040-\u9fff]", title) else max(map(len, title.split()), default=0)
    long = next((f" word-{most}" for most in (22, 16, 12, 9) if word > most), "")
    return ("xl" if n <= 16 else "l" if n <= 34 else "m" if n <= 70 else "s") + long


def gaps(seasons: list[sqlite3.Row]) -> dict[int, str]:
    """Numbers missing before each season: a jump in the numbering is shown, never closed."""
    found, last = {}, 0
    for season in seasons:
        first, end = last + 1, season["ordinal"] - 1
        if first <= end:
            found[season["ordinal"]] = str(first) if first == end else f"{first} a {end}"
        last = season["ordinal"]
    return found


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


def display_title(row: sqlite3.Row) -> str:
    if row["parent"]:
        return f"{row['series']} · Temporada {row['ordinal']}"
    return row["title"]


# Our own names for the classes of the source, whose labels mix languages and repeat «anime y manga de» in each one.
# The label as it came is always in the origin of the data.
GENRE_NAMES = {
    "Acción": "Q15637293 Q188473",
    "Aventura": "Q15712918 Q319221",
    "Ciencia ficción": "Q5366020 Q471839 Q24925 Q140472311",
    "Comedia": "Q15286013 Q157443 Q9335576",
    "Comedia dramática": "Q15712927",
    "Comedia romántica": "Q15712145",
    "Chicas mágicas": "Q752321",
    "Crimen": "Q959790",
    "Drama": "Q15637299 Q130232",
    "Familiar": "Q1361932",
    "Fantasía": "Q15637301 Q157394 Q132311",
    "Fantasía oscura": "Q794912",
    "Histórico": "Q101240934",
    "Idols": "Q141911373",
    "Infantil": "Q2143665 Q1273568",
    "Mecha": "Q4292083",
    "Misterio": "Q15637305 Q1200678",
    "Musical": "Q842256",
    "Paso a la edad adulta": "Q135684998 Q102429885",
    "Posapocalíptico": "Q103016666 Q1341051",
    "Psicológico": "Q101240583",
    "Romance": "Q15637310 Q1054574",
    "Sobrenatural": "Q61942616",
    "Suspenso": "Q101240755 Q2484376 Q101240878",
    "Temática LGBT+": "Q85133165 Q85632254",
    "Terror": "Q12767035 Q200092",
    "Vampiros": "Q111019582",
    "Viajes en el tiempo": "Q135937128",
    "Vida cotidiana": "Q15428604 Q2561438",
    "Vida escolar": "Q5366097",
}
NAME_OF_CLASS = {qid: name for name, classes in GENRE_NAMES.items() for qid in classes.split()}
SAYS_NOTHING = {"Q1107", "Q202866", "Q20650540"}  # «anime», «película de animación» and «película de anime»
SHARED_WORDS = re.compile(r"^anime y manga (de )?| anime and manga$", re.IGNORECASE)


def genre_names(facts: list[sqlite3.Row]) -> list[dict]:
    """The genres of a work as a person would say them, once each, with the collection where there are more."""
    found = {}
    for f in facts:
        if f["qualifier"] in SAYS_NOTHING:
            continue
        name = NAME_OF_CLASS.get(f["qualifier"])
        label = SHARED_WORDS.sub("", f["value"])
        via = next((key for key, (_, _, classes) in GENRES.items() if f["qualifier"] in classes), None)
        kept = {
            "name": name or label[:1].upper() + label[1:],
            "lang": None if name else f["lang"],
            "via": via,
        }
        found.setdefault(kept["name"].casefold(), kept)
    return sorted(found.values(), key=lambda g: g["via"] is None)


def describe(facts: list[sqlite3.Row], item: sqlite3.Row) -> dict:
    aliases, studios, genres = {}, {}, {}
    for f in facts:
        if f["name"].startswith("title_") and f["value"] not in (item["title"], item["japanese"]):
            aliases.setdefault(f["value"], f["lang"])
        if f["name"] in ("studio", "genre"):
            target = studios if f["name"] == "studio" else genres
            target.setdefault(f["qualifier"] or f["value"], f)
    return {
        "aliases": aliases,
        "studios": list(studios.values()),
        "genres": genre_names(list(genres.values())),
    }


def fact_value(fact: sqlite3.Row) -> str:
    if fact["name"] == "format":
        return KINDS.get(fact["value"], fact["value"])
    if fact["name"] in ("start_date", "end_date"):
        return readable_date(fact["value"])
    if fact["name"] == "external_id":
        return f"{SITES.get(fact['qualifier'], fact['qualifier'])} {fact['value']}"
    return fact["value"]
