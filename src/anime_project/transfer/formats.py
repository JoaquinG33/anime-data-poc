"""Read the files that other sites give to their members. Hostile input: nothing here trusts a size, a tag or a number.

To add a format, write a class with ``source``, ``label``, ``detect`` and ``read`` and put it in ``FORMATS``. A reader says what
the file says: it never looks at the catalogue and it never guesses. What it cannot express goes to ``raw`` and ``notes``.
"""

from __future__ import annotations

import json
import re
import zlib
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import ClassVar
from xml.parsers import expat

from ..library import PARTIAL_DATE, STATES
from ..queries import KINDS

MAX_FILE = 8 * 1024 * 1024  # as uploaded
MAX_CONTENT = 32 * 1024 * 1024  # after decompression: the whole of MyAnimeList fits
MAX_ITEMS = 50_000
MAX_TEXT = 20_000  # one value
MAX_TITLE = 300  # the longest one in MyAnimeList has 232
MAX_TITLES = 1_500_000  # all of them together: twice the whole of MyAnimeList
MAX_DEPTH = 8


class BadFile(ValueError):
    """The message is for the viewer: what is wrong and what to do."""


@dataclass(frozen=True, slots=True)
class Item:
    external_id: str
    title: str
    kind: str = ""  # one of ours, or empty when the site has no equivalent
    episodes: int | None = None
    state: str = ""  # empty: the file does not say a state that we know
    seen: int = 0
    score: int | None = None  # hundredths
    started: str | None = None
    finished: str | None = None
    rewatches: int = 0
    notes: tuple[str, ...] = ()
    raw: dict = field(default_factory=dict)

    @classmethod
    def load(cls, text: str) -> Item:
        values = json.loads(text)
        return cls(**{**values, "notes": tuple(values["notes"])})

    def dump(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)


@dataclass(frozen=True, slots=True)
class Unresolved:
    """A work of another site that was still waiting for the viewer when they exported."""

    source: str
    status: str
    item: Item


@dataclass(slots=True)
class Listing:
    source: str
    items: list[Item]
    repeated: int = 0  # the file has the same work twice: the first one is used
    unresolved: list[Unresolved] = field(default_factory=list)  # only in our own file


def _count(text: str | None, top: int) -> int | None:
    """A whole number of the file, or None. '12.0' and '１２' are not what an export writes."""
    return int(text) if text and re.fullmatch("[0-9]{1,7}", text) and int(text) <= top else None


def _title(text: str) -> str:
    """One line that can be shown and searched. ``raw`` keeps what the file said."""
    if len(text) > MAX_TITLE:
        raise BadFile("Hay un título demasiado largo para ser de una obra. No se ha leído.")
    return " ".join(re.sub(r"[\x00-\x1f\x7f-\x9f]", " ", text).split())


def _is_date(text: str) -> bool:
    """As much of a date as the viewer knows, and only if it exists."""
    if not PARTIAL_DATE.fullmatch(text):
        return False
    try:
        return len(text) < 10 or bool(date.fromisoformat(text))
    except ValueError:
        return False


class MyAnimeList:
    """``animelist_*.xml`` or ``.xml.gz`` from https://myanimelist.net/panel.php?go=export. Other sites and tools write it too."""

    source, label = "myanimelist", "MyAnimeList (XML)"
    STATES: ClassVar[dict[str, str]] = {
        "watching": "watching", "1": "watching", "completed": "completed", "2": "completed",
        "on-hold": "paused", "onhold": "paused", "3": "paused", "dropped": "dropped", "4": "dropped",
        "plan to watch": "planned", "plantowatch": "planned", "6": "planned",
    }  # fmt: skip
    KINDS: ClassVar[dict[str, str]] = {
        "tv": "tv", "1": "tv", "ova": "ova", "2": "ova", "movie": "movie", "3": "movie", "special": "special",
        "4": "special", "tv special": "special", "ona": "ona", "5": "ona",
    }  # fmt: skip

    @staticmethod
    def detect(head: bytes) -> bool:
        return head.lstrip(b"\xef\xbb\xbf\xff\xfe \t\r\n\0").startswith(b"<")

    def read(self, content: bytes) -> Listing:
        listing, seen = Listing(self.source, []), set()
        for raw in _xml_records(content):
            item = self._item(raw)
            if item.external_id in seen:
                listing.repeated += 1
                continue
            seen.add(item.external_id)
            listing.items.append(item)
        return listing

    def _item(self, raw: dict[str, str]) -> Item:
        title, notes = _title(raw.get("series_title", "")), []
        number = _count(raw.get("series_animedb_id"), 10**7)
        kind = self.KINDS.get(raw.get("series_type", "").casefold(), "")
        state = self.STATES.get(raw.get("my_status", "").casefold(), "")
        if not state:
            notes.append("unknown_state")
        score = _count(raw.get("my_score"), 10)
        if score is None and raw.get("my_score"):
            notes.append("unreadable_score")
        seen = _count(raw.get("my_watched_episodes"), 999_999)
        if seen is None:
            notes.append("unreadable_count")
        dates = {}
        for name, tag in (("started", "my_start_date"), ("finished", "my_finish_date")):
            value = re.sub("(-00)+$", "", raw.get(tag, ""))
            dates[name] = value if _is_date(value) else None
            if value and not dates[name] and not value.startswith("0000"):
                notes.append("unreadable_date")
        return Item(
            # Without a number, the title and the format are the only identity that the file gives.
            external_id=str(number) if number else f"title:{title}|{raw.get('series_type', '')}"[:500],
            title=title or "Sin título",
            kind=kind,
            episodes=_count(raw.get("series_episodes"), 999_999) or None,
            state=state,
            seen=seen or 0,
            score=score * 10 if score else None,
            rewatches=_count(raw.get("my_times_watched"), 9999) or 0,
            notes=tuple(dict.fromkeys(notes)),
            raw={k: v for k, v in raw.items() if v},
            **dates,
        )


def _xml_records(content: bytes) -> Iterator[dict[str, str]]:
    """Stream ``<anime>`` records. A document type is refused before any entity can exist, so there is nothing to expand."""
    records: list[dict[str, str]] = []
    path: list[str] = []
    text: list[str] = []
    size = 0
    manga = False

    def refuse(*_args) -> None:
        raise BadFile(
            "El archivo define entidades o un tipo de documento. Un export normal no las lleva: no se ha leído."
        )

    def start(name: str, _attributes: dict) -> None:
        nonlocal manga, size
        path.append(name)
        if len(path) > MAX_DEPTH:
            raise BadFile("El archivo tiene más niveles de los que usa un export. No se ha leído.")
        if len(path) == 1 and name != "myanimelist":
            raise BadFile("Es un XML, pero no una lista exportada de MyAnimeList.")
        if len(path) == 2 and name == "anime":
            if len(records) >= MAX_ITEMS:
                raise BadFile(f"La lista supera las {MAX_ITEMS} obras que se pueden importar de una vez.")
            records.append({})
        manga = manga or (len(path) == 2 and name == "manga")
        text.clear()
        size = 0

    def characters(data: str) -> None:
        nonlocal size
        size += len(data)
        if size > MAX_TEXT:
            raise BadFile("Hay un texto demasiado largo para ser de una lista. No se ha leído.")
        text.append(data)

    def end(name: str) -> None:
        if len(path) == 3 and path[1] == "anime":
            records[-1].setdefault(name, "".join(text).strip())
        text.clear()
        path.pop()

    parser = expat.ParserCreate()
    parser.buffer_text = True
    parser.StartDoctypeDeclHandler = parser.EntityDeclHandler = parser.ExternalEntityRefHandler = refuse
    parser.StartElementHandler, parser.EndElementHandler = start, end
    parser.CharacterDataHandler = characters
    try:
        parser.Parse(content, True)
    except expat.ExpatError as exc:
        raise BadFile(
            f"El XML está incompleto o dañado en la línea {exc.lineno}. Vuelve a exportar la lista."
        ) from exc
    except (LookupError, ValueError) as exc:
        if isinstance(exc, BadFile):
            raise
        raise BadFile("El archivo usa una codificación de texto que no se reconoce.") from exc
    if not records:
        raise BadFile(
            "Es una lista de manga. Aquí solo se importa anime."
            if manga
            else "El archivo no contiene ninguna obra."
        )
    yield from records


class OwnList:
    """The file that this program exports: docs/phase2/LIBRARY_IMPORT.md describes it."""

    source, label = "anime-project", "Anime Project (JSON)"
    FORMAT, VERSION = "anime-project-list", 1

    @staticmethod
    def detect(head: bytes) -> bool:
        return head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"{")

    def read(self, content: bytes) -> Listing:
        # Millions of empty values fit in a small file and need a thousand times its size once they are read.
        if content.count(b"{") + content.count(b"[") > 8 * MAX_ITEMS or content.count(b",") > 80 * MAX_ITEMS:
            raise BadFile("El archivo tiene demasiados elementos para ser una lista. No se ha leído.")
        try:
            data = json.loads(content.decode("utf-8-sig"), parse_constant=_refuse_number)
            json.dumps(data, ensure_ascii=False).encode()  # half of a character pair cannot be stored
        except (ValueError, RecursionError) as exc:
            raise BadFile("El archivo JSON está incompleto o dañado.") from exc
        if (
            not isinstance(data, dict)
            or data.get("format") != self.FORMAT
            or type(data.get("entries")) is not list
        ):
            raise BadFile("Es un JSON, pero no una lista exportada de Anime Project.")
        if data.get("version") != self.VERSION:
            raise BadFile("La lista se exportó con otra versión del formato. Actualiza el programa.")
        rows = data["entries"]
        if len(rows) > MAX_ITEMS:
            raise BadFile(f"La lista supera las {MAX_ITEMS} obras que se pueden importar de una vez.")
        listing, seen = Listing(self.source, []), set()
        for row in rows:
            item = self._item(row)
            if item.external_id in seen:
                listing.repeated += 1
                continue
            seen.add(item.external_id)
            listing.items.append(item)
        waiting = data.get("unresolved", [])
        if type(waiting) is not list or len(waiting) > MAX_ITEMS:
            raise BadFile("Las obras pendientes del archivo no tienen el formato esperado.")
        listing.unresolved = [self._unresolved(row) for row in waiting]
        if not listing.items and not listing.unresolved:
            raise BadFile("El archivo no contiene ninguna obra.")
        return listing

    @staticmethod
    def _unresolved(row: object) -> Unresolved:
        """Written by ``Item.dump``. Checked field by field, because anybody can edit the file."""
        problem = BadFile("Una de las obras pendientes no tiene el formato esperado. No se ha leído.")
        record = row.get("record") if isinstance(row, dict) else None
        if not isinstance(record, dict) or record.keys() != Item.__dataclass_fields__.keys():
            raise problem
        texts = [record[k] for k in ("external_id", "title", "kind", "state")] + [row.get("source")]
        dates = [record["started"], record["finished"]]
        # An absent value is null. Anything else has to be a number.
        counts = [
            record["seen"],
            record["rewatches"],
            *(1 if record[k] is None else record[k] for k in ("episodes", "score")),
        ]
        raw, notes = record["raw"], record["notes"]
        if (
            any(type(t) is not str or len(t) > MAX_TEXT for t in texts)
            or not record["external_id"]
            or any(d is not None and not (type(d) is str and _is_date(d)) for d in dates)
            or any(type(n) is not int or not 0 <= n <= 999_999 for n in counts)
            or counts[1] > 9999
            or not 1 <= counts[3] <= 100
            or record["state"] not in {"", *STATES}
            or record["kind"] not in {"", *KINDS}
            or row.get("status") not in ("pending", "ignored")
            or row["source"] not in {f.source for f in FORMATS}
            or type(raw) is not dict
            or any(type(v) not in (str, int) or len(str(v)) > MAX_TEXT for v in raw.values())
            or type(notes) is not list
            or any(type(n) is not str or len(n) > 100 for n in notes)
        ):
            raise problem
        values = {**record, "title": _title(record["title"]) or "Sin título", "notes": tuple(notes)}
        return Unresolved(row["source"], row["status"], Item(**values))

    @staticmethod
    def _item(row: object) -> Item:
        problem = BadFile("Una de las obras del archivo no tiene el formato esperado. No se ha leído.")
        if not isinstance(row, dict):
            raise problem
        whole = {k: row.get(k) for k in ("episodes", "seen", "rewatches", "ordinal")}
        texts = {
            k: row.get(k) for k in ("wikidata", "title", "kind", "state", "started", "finished", "series")
        }
        score = row.get("score")
        if (
            any(v is not None and (type(v) is not int or not 0 <= v <= 999_999) for v in whole.values())
            or any(v is not None and (type(v) is not str or len(v) > MAX_TEXT) for v in texts.values())
            or not re.fullmatch("Q[1-9][0-9]{0,15}", texts["wikidata"] or "")
            or texts["state"] not in STATES
            or any(d and not _is_date(d) for d in (texts["started"], texts["finished"]))
            or score is not None
            and (type(score) not in (int, float) or not 0.1 <= score <= 10)
        ):
            raise problem
        return Item(
            external_id=texts["wikidata"],
            title=_title(texts["title"] or "") or texts["wikidata"],
            kind=texts["kind"] or "",
            episodes=whole["episodes"] or None,
            state=texts["state"],
            seen=whole["seen"] or 0,
            score=round(score * 10) if score is not None else None,
            started=texts["started"] or None,
            finished=texts["finished"] or None,
            rewatches=min(whole["rewatches"] or 0, 9999),
            raw={k: row[k] for k in ("series", "ordinal") if row.get(k) is not None},
        )


def _refuse_number(text: str) -> None:
    raise ValueError(text)


FORMATS = (MyAnimeList(), OwnList())


def unpack(data: bytes) -> bytes:
    """Plain or gzip, never more than ``MAX_CONTENT`` in memory: a small file can expand a thousand times."""
    if len(data) > MAX_FILE:
        raise BadFile(f"El archivo supera los {MAX_FILE // 1024**2} MB.")
    if not data.startswith(b"\x1f\x8b"):
        return data
    stream = zlib.decompressobj(wbits=zlib.MAX_WBITS | 16)
    try:
        content = stream.decompress(data, MAX_CONTENT + 1)
    except zlib.error as exc:
        raise BadFile("El archivo comprimido está dañado. Vuelve a descargarlo.") from exc
    if len(content) > MAX_CONTENT:
        raise BadFile("El archivo se expande demasiado para ser una lista. No se ha leído.")
    if not stream.eof:
        raise BadFile("El archivo comprimido está incompleto. Vuelve a descargarlo.")
    return content


def _checked(listing: Listing) -> Listing:
    """Long titles are slow to compare. A few are fine; a file made only of them would block the preview."""
    if sum(len(i.title) for i in (*listing.items, *(u.item for u in listing.unresolved))) > MAX_TITLES:
        raise BadFile("Los títulos son demasiado largos para ser de una lista. No se ha leído.")
    return listing


def read(data: bytes) -> Listing:
    if not data:
        raise BadFile("El archivo está vacío.")
    content = unpack(data)
    for reader in FORMATS:
        if reader.detect(content[:200]):
            return _checked(reader.read(content))
    raise BadFile(
        "No se reconoce el formato. Elige el XML o XML.GZ de MyAnimeList, o una lista de Anime Project."
    )
