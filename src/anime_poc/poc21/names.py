"""What a title says about its place in a work, in any language that Wikidata uses for its season items.

'Segunda temporada de X', 'X/Staffel 2', 'saison 2 de X', 'X 第二季' and 'X 2기' all say: the work is X and this is its
season 2. The frozen rule reads Japanese and English numbering only, and takes 十二期 (twelfth) for the second.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..normalize import title_key
from ..poc2 import identify as idf

_KANJI = {c: n for n, c in enumerate("〇一二三四五六七八九")} | {"壱": 1, "弐": 2, "参": 3}
_ROMAN = {"ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8}
_EN = {w: n for n, w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth".split(), 1)}
# Ordinals before 'temporada' and 'stagione'. Beyond the tenth they are composed, and the catalogue of forms ends.
_ORDINALS = {}
for _words in (
    "primera segunda tercera cuarta quinta sexta séptima octava novena décima undécima duodécima",  # Spanish
    "primera segona tercera quarta cinquena sisena setena vuitena novena desena onzena dotzena tretzena catorzena quinzena setzena",  # Catalan
    "prima seconda terza quarta quinta sesta settima ottava nona decima undicesima dodicesima tredicesima quattordicesima quindicesima sedicesima",
    "primeira segunda terceira quarta quinta sexta sétima oitava nona décima",  # Portuguese
):
    _ORDINALS |= {w: n for n, w in enumerate(_words.split(), 1)}
_WORDS = "|".join(sorted(map(re.escape, _ORDINALS), key=len, reverse=True))
_J = r"([0-9]+|[〇一二三四五六七八九十壱弐参]+)"
_R = r"(viii|vii|vi|iv|v|iii|ii)"
_LIST = re.compile(r"^(?:anexo:|liste? (?:des épisodes de|of)|lista (?:de episódios de|odcinków)|episodi (?:di|de)|список (?:серий|епізодів)(?: аниме)?"
                   r"|danh sách tập phim|รายชื่อตอนใน|stagione d(?:i|e))\s*|\s+(?:episodes|bölüm listesi|bölümleri listesi)$")
# (pattern, which group is the number, which one is the name). The name is what is left when it is None.
_SEASON = [re.compile(p) for p in (
    rf"第\s*{_J}\s*(?:期|季|シリーズ|シーズン|シリ[ー-]ズ)", rf"{_J}\s*(?:期|さつめ|時間目|作目)(?![間待])", r"([0-9]+)\s*기",
    r"([0-9]+)(?:st|nd|rd|th)\s*(?:season|series|シーズン|シリーズ|stage)",
    r"(?:season|seizoen|staffel|saison|säsong|sæson|sezon|seria|musim|mùa|сезон|الموسم|시즌|シーズン|シリーズ|series|ฤดูกาลที่)\s*(\d+)(?!\d|年|学期)", r"第\s*(\d+)$",
    r"([0-9]+)\s*(?:-?[йя]|\.?[ªa]|\.)?\s*(?:сезон|sezon|temporada|seizoen|staffel|season|series)(?!\w)")]
_ORDINAL_NAME = re.compile(rf"^(?:{_WORDS}|[0-9]+[.ªa]*)\s+(?:temporada|stagione)\s+(?:de |di |del |della |d['’]|do |da )?(.+)$")
_ORDINAL_WORD = re.compile(rf"^({_WORDS}|[0-9]+)")
_EN_WORD = re.compile(rf"\b({'|'.join(_EN)})\s+(?:season|series)\b")
_OF = re.compile(r"^(?:season|saison|säsong|temporada)\s+([0-9]+)\s+(?:of|de|av|d['’])\s*(.+)$")
_TAIL = re.compile(rf"(?:(?:(?<=[^\W0-9])\s*|(?<=[!?♪☆★)\]])\s*)([2-9])|(?:(?<=\s)|(?<=[ぁ-んァ-ヶ一-龠々])){_R}|\s([弐参]))$")
_MIDDLE = re.compile(rf"(?<=\S)\s*(?:(?<=[\sぁ-んァ-ヶ一-龠々ー]){_R}|(?<=[ぁ-んァ-ヶ一-龠々ー])([2-9]))\s*(?=-[^-]{{2}})")  # 'X II ~subtitle~'
_HALVES = [re.compile(r"([0-9]+)(?:st|nd|rd|th)\s*クール"), *idf._HALF]
_HALF_WORD = re.compile(r"[\s(（\[-]*(?:(前編|前半|上巻)|(後編|後半|完結編|下巻))(?:クール)?[)）\]]*$")
_RANGE = re.compile(r"[0-9]\s*(?:และ|&|and|y|e|und|-)\s*[0-9]+\s*\)?$")
_NOTE = re.compile(r"\s*[(\[（](?:tv|tvアニメ|アニメ|ova|oad|ona|web|(?:19|20)[0-9]{2}(?:年版?)?)[)\]）]$")  # 'X (TV)', 'X (2018年)'
_PLACE = re.compile(r"[\s,/:(（)）\[\]・\-~]+$")


def number(token: str) -> int | None:
    token = token.strip()
    if token.isdigit():
        return int(token)
    if token in _ROMAN:
        return _ROMAN[token]
    if "十" in token:  # 十二 = 12, 二十 = 20, 二十三 = 23
        tens, _, units = token.partition("十")
        if (tens and tens not in _KANJI) or (units and units not in _KANJI):
            return None
        return (_KANJI[tens] if tens else 1) * 10 + (_KANJI[units] if units else 0)
    return _KANJI.get(token)


def heads(title: str) -> list[str]:
    """Beginnings of a title up to a space or a sign, when they are too short to be recognised without one: 'K' is not."""
    text = idf.folded(title)
    return [k for m in re.finditer(r"(?<=\w)(?=[^\w])", text) if 2 <= len(k := title_key(text[:m.start()])) <= 3]


def tails(title: str) -> list[str]:
    """What follows each space: 'BRAND own title'."""
    text = idf.folded(title)
    return [k for m in re.finditer(r"\s+", text) if len(k := title_key(text[m.end():])) >= 6]


@dataclass(frozen=True, slots=True)
class Name:
    """``base``: key of the title without its place in the work. ``numbered``: did the title state a place?"""

    base: str
    season: int | None = None
    half: int | None = None
    side: bool = False

    @property
    def numbered(self) -> bool:
        return self.season is not None or self.half is not None


def _half(text: str) -> tuple[int | None, str]:
    """Which part of a season, and the title before that mark."""
    for pattern in _HALVES:
        if (m := pattern.search(text)) and (n := number(m[1])):
            return n, _PLACE.sub("", text[:m.start()])
    if m := _HALF_WORD.search(text):
        return 1 if m[1] else 2, _PLACE.sub("", text[:m.start()])
    return None, text


def parse(title: str) -> Name:
    text = _LIST.sub("", idf.folded(title)).strip()
    if title_key(plain := _NOTE.sub("", text)):  # who writes the note only wants to tell two records of its own apart
        text = plain
    season = base = None
    if _RANGE.search(text) and re.search(r"season|ฤดูกาล|temporada|staffel|сезон", text):
        return Name(title_key(text))  # an item for several seasons says nothing about one
    if m := _ORDINAL_NAME.match(text):
        word = _ORDINAL_WORD.match(text)[1]
        season, base = _ORDINALS.get(word) or number(word), m[1]
    elif m := _OF.match(text):
        season, base = int(m[1]), m[2]
    elif m := _EN_WORD.search(text):
        season, base = _EN[m[1]], text[:m.start()]
    else:
        for pattern in _SEASON:
            if m := pattern.search(text):
                season, base = number(m[1]), text[:m.start()]
                break
        else:
            if (m := _TAIL.search(text)) and not _half(text)[0]:
                season, base = number(m[1] or m[2] or m[3]), text[:m.start()]
    if season is None and (m := _MIDDLE.search(base or text)):
        season, base = number(m[1] or m[2]), (base or text)[:m.start()] + " " + (base or text)[m.end():]
    side = idf.marks(text).side
    half, before = _half(text)
    if half and base is None:  # 'X Part 2', without a season number
        base = before
        if m := _TAIL.search(base):  # 'X II 前編'
            season, base = number(m[1] or m[2] or m[3]), base[:m.start()]
    if half and half > 2 and season is None and re.search(r"part\.?\s*[0-9]", text):
        season, half = half, None  # nobody cuts one season in so many halves: 'PART6' is the sixth series
    if base is not None and half:  # the half may stand before the season number
        for pattern in _HALVES:
            base = pattern.sub("", base)
    key = title_key(_PLACE.sub("", base)) if base else ""
    if len(key) < 2:  # '第2期' alone, or a title that is itself a number
        return Name(title_key(text), None, half, side)
    return Name(key, season if season and season < 100 else None, half, side)
