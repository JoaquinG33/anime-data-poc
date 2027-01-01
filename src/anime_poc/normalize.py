"""Pure text and date normalisation helpers used by adapters and matching."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from functools import lru_cache

_ROMAN = {"ii": 2, "iii": 3, "iv": 4}
_KANJI = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_ORDINAL = {"second": 2, "third": 3, "fourth": 4, "fifth": 5, "セカンド": 2, "サード": 3}
_SEASON_PATTERNS = (
    re.compile(r"第\s*([0-9一二三四五六七八九]+)\s*(?:期|シリーズ|シーズン)"),
    re.compile(r"([0-9]+)\s*期(?![間待])"),
    re.compile(r"(?:season|シーズン|series)\s*([0-9]+)"),
    re.compile(r"\b([0-9]+)(?:st|nd|rd|th)\s+(?:season|series)"),
    re.compile(r"\b(second|third|fourth|fifth)\s+(?:season|series)"),
    re.compile(r"(セカンド|サード)\s*シーズン"),
    re.compile(r"\bs([0-9]{1,2})\b"),
)
_TRAILING = re.compile(r"(?<=[^\W\d_])[\s\-:!?.]*\b(ii|iii|iv|[2-9])$")
_SIDE = {
    "movie": re.compile(r"劇場版|映画|\bmovie\b|\bthe movie\b|\bfilm\b|\bgekijo\w*"),
    "ova": re.compile(r"\bo[va]a\b|\bovas\b|\boad\b"),
    "special": re.compile(r"スペシャル|\bspecials?\b|総集編|\brecap\b|特別編|番外編"),
}


def fold(text: str) -> str:
    """NFKC, lower case, unified dashes and single spaces."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[‐‑‒–—―−~〜]", "-", text)
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=300_000)  # pure, and called for the same titles again and again
def title_key(text: str) -> str:
    """Comparison key: letters and digits only (any script), accents removed from Latin."""
    folded = unicodedata.normalize("NFKC", text).casefold()
    out = []
    for ch in folded:
        if ord(ch) < 0x250 and ord(ch) > 0x7F:
            ch = unicodedata.normalize("NFD", ch)[0]
        if ch.isalnum() and ch != "ー":
            out.append(ch)
    return "".join(out)


def has_japanese(text: str) -> bool:
    return any("\u3040" <= c <= "\u30ff" or "\u4e00" <= c <= "\u9fff" or c == "々" for c in text)


def has_kana(text: str) -> bool:
    return any("\u3040" <= c <= "\u30ff" for c in text)


def season_number(title: str) -> int | None:
    """Explicit sequel marker in a title, or None when the title has none."""
    text = fold(title)
    for pattern in _SEASON_PATTERNS:
        if m := pattern.search(text):
            token = m.group(1)
            if token.isdigit():
                return int(token)
            return _KANJI.get(token) or _ORDINAL.get(token)
    if m := _TRAILING.search(text):
        token = m.group(1)
        return int(token) if token.isdigit() else _ROMAN[token]
    return None


def side_markers(title: str) -> frozenset[str]:
    """Movie/OVA/special words that distinguish a side production from the main series."""
    text = fold(title)
    return frozenset(k for k, p in _SIDE.items() if p.search(text))


# --- kana -> loose romaji -------------------------------------------------------------------
_BASE = dict(
    zip(
        "アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲン"
        "ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ",
        (
            "a i u e o ka ki ku ke ko sa shi su se so ta chi tsu te to na ni nu ne no ha hi fu he ho "
            "ma mi mu me mo ya yu yo ra ri ru re ro wa o n ga gi gu ge go za ji zu ze zo da ji zu de "
            "do ba bi bu be bo pa pi pu pe po vu"
        ).split(),
        strict=True,
    )
)
_SMALL_Y = {"ャ": "a", "ュ": "u", "ョ": "o"}
_SMALL_V = {"ァ": "a", "ィ": "i", "ゥ": "u", "ェ": "e", "ォ": "o"}


@lru_cache(maxsize=300_000)  # pure, and called for the same titles again and again
def kana_to_romaji(text: str) -> str:
    chars = [
        chr(ord(c) + 0x60) if "\u3041" <= c <= "\u3096" else c
        for c in unicodedata.normalize("NFKC", text)
    ]
    out: list[str] = []
    double = False
    for c in chars:
        if c == "ッ":
            double = True
            continue
        if c in _SMALL_Y and out and out[-1].endswith("i"):
            stem = out[-1][:-1]
            glide = "" if stem in ("sh", "ch", "j") else "y"
            out[-1] = stem + glide + _SMALL_Y[c]
            continue
        if c in _SMALL_V and out and out[-1][-1:] in "aiueo":
            out[-1] = out[-1][:-1] + _SMALL_V[c]
            continue
        syllable = _BASE.get(c, "" if c == "ー" else c)
        if double and syllable[:1].isalpha():
            syllable = ("t" if syllable.startswith("ch") else syllable[0]) + syllable
        double = False
        out.append(syllable)
    return "".join(out)


@lru_cache(maxsize=300_000)  # pure, and called for the same titles again and again
def romaji_key(text: str) -> str:
    """Romaji key tolerant to long vowels and to the particles wa/ha, o/wo, e/he."""
    folded = unicodedata.normalize("NFD", text.casefold())
    words = re.findall(r"[a-z0-9]+", "".join(c for c in folded if not unicodedata.combining(c)))
    words = [{"wo": "o", "ha": "wa", "he": "e"}.get(w, w) for w in words]
    key = "".join(words)
    key = key.replace("ou", "o").replace("oo", "o").replace("uu", "u")
    return key.replace("mb", "nb").replace("mp", "np").replace("dzu", "zu")


# --- dates ----------------------------------------------------------------------------------
_DATE = re.compile(r"^(\d{4})(?:-(\d{1,2}))?(?:-(\d{1,2}))?")


def parse_date(text: str) -> tuple[str, str] | None:
    """Return (ISO text, precision) keeping only the components that are really known."""
    m = _DATE.match(text.strip())
    if not m or not 1900 <= int(m.group(1)) <= 2100:
        return None
    year, month, day = m.group(1), m.group(2), m.group(3)
    if not month or not 1 <= int(month) <= 12:
        return year, "year"
    if not day or not 1 <= int(day) <= 31:
        return f"{year}-{int(month):02d}", "month"
    try:
        return date(int(year), int(month), int(day)).isoformat(), "day"
    except ValueError:
        return f"{year}-{int(month):02d}", "month"


def date_gap_days(a: str, b: str) -> int:
    """Smallest possible distance in days between two dates of any precision."""

    def bounds(text: str) -> tuple[int, int]:
        parts = [int(p) for p in text.split("-")]
        if len(parts) == 3:
            d = date(*parts).toordinal()
            return d, d
        if len(parts) == 2:
            y, m = parts
            nxt = date(y + (m == 12), m % 12 + 1, 1).toordinal()
            return date(y, m, 1).toordinal(), nxt - 1
        return date(parts[0], 1, 1).toordinal(), date(parts[0], 12, 31).toordinal()

    (a0, a1), (b0, b1) = bounds(a), bounds(b)
    return max(0, a0 - b1, b0 - a1)
