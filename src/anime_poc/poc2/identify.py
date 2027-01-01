"""X4: which work does a season belong to? Second rule, kept apart from the published one (``season_coverage``).

What went wrong in the first rule, on development data only (docs/poc2/EXTENSION.md):
- a common beginning was taken as proof, although 'X Pico' or 'X mini theatre' is another work;
- a film or an OVA could answer for a TV season;
- ties were broken by record id, that is, by nothing;
- Japanese ways of numbering (弐, 二期作, 4さつめ, PARTII) were not read, and a stated order was not used.

Here the text left after the common title decides, and the rule may answer 'related, unverified' instead of
asserting. Abstaining has a cost, so it is always reported next to the precision.

Revision 1 was frozen and measured on 120 unseen seasons. That sample showed a defect (a final long vowel sign counted
as extra text) and two needless abstentions; revision 2 corrects them and was measured on other seasons.
Both stay callable, so that both figures can be repeated.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from ..catalog import Records
from ..models import SEASON, WORK
from ..normalize import title_key
from .references import IdMap, Listing
from .season_coverage import PREMIERE_GAP, Known, SeasonIndex, _months, base_title, head

OWN, SPANS, SERIES, RELATED, UNKNOWN = "season", "spanning_record", "work", "related_unverified", "unknown"
ASSERTED = (OWN, SPANS, SERIES)
MIN_TITLE, MIN_MARKED = 3, 2  # shorter common titles prove nothing; two signs are enough when only numbering follows
MAX_PAUSE = 36  # months: a subtitle continues the same work only when that work was recently on air
SPAN_MONTHS = 14  # a longer record is a whole series, not a season shown in two halves

_NUMERALS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
             "壱": 1, "弐": 2, "参": 3, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6,
             "second": 2, "third": 3, "fourth": 4, "fifth": 5, "セカンド": 2, "サード": 3}
_N = r"([0-9]+|[一二三四五六七八九十壱弐参]|ii|iii|iv|vi|v)"
_SEASON = [re.compile(p) for p in (
    rf"第\s*{_N}\s*(?:期|シリーズ|シーズン|幕|弾|章)", rf"{_N}\s*(?:期|さつめ|時間目|作目)",
    rf"(?:season|シーズン|series|シリーズ|ver\.?)\s*{_N}", rf"{_N}(?:st|nd|rd|th)\s*(?:season|series|シーズン|シリーズ|stage)",
    r"(second|third|fourth|fifth|セカンド|サード)[\s・]*(?:season|series|シーズン|シリーズ)")]
_HALF = [re.compile(p) for p in (
    rf"第\s*{_N}\s*(?:クール|部)", rf"{_N}\s*クール目?", rf"(?:part|パート)\s*\.?{_N}")]
_BARE = re.compile(rf"^[\s・:\-~!?]*(?:の)?{_N}(?=$|[\s\-~!:・])")
_YEAR = re.compile(r"[(\[](?:19|20)[0-9]{2}(?:年版?)?[)\]]")  # 'X (2017)' names a new version, not a new season
_LATER_HALF = re.compile(r"後半|後期|完結編|分割")
# Words that announce a side work: miniatures, parodies, classroom versions, specials, recaps.
_SIDE_WORK = re.compile(
    r"ミニ|みに|\bmini|ショート|しょ[ー~]と|\bshort|ぷち|プチ|\bpetit|ちび|チビ|ぴこ|ピコ|でちゅ|わん[!!]|にゃん|ふるーつ|ぽけっと"
    r"|劇場|入門|講座|教室|外伝|番外|スピンオフ|side\s*story|4コマ|四コマ|バトローグ|特別編|スペシャル|special|総集編|傑作選|セレクション"
    r"|傳|学園|がくえん|らじお|ラジオ|radio|放送局|チャンネル|\bova\b|\boad\b|映画")
_SPLIT = re.compile(r"[\s(){}\[\]「」『』【】〈〉《》<>:・\-~!?,./／☆★♪♡]*")


def folded(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[‐‑‒–—―−~〜]", "-", text)


def _number(token: str) -> int:
    return int(token) if token.isdigit() else _NUMERALS[token]


@dataclass(frozen=True, slots=True)
class Marks:
    """What a title says about its place in the work. ``None`` means that it does not say."""

    season: int | None
    half: int | None
    side: bool


def marks(rest: str) -> Marks:
    rest = folded(rest)
    find = lambda patterns: next((_number(m.group(1)) for p in patterns if (m := p.search(rest))), None)  # noqa: E731
    season, half = find(_SEASON), find(_HALF)
    if season is None and half is None and (m := _BARE.match(rest)):
        season = _number(m.group(1))
    if half is None and _LATER_HALF.search(rest):
        half = 2
    return Marks(season, half, bool(_SIDE_WORK.search(rest)))


def rest_after(title: str, key: str, revision: int = 2) -> str | None:
    """Text of ``title`` left after its first characters, the ones that spell ``key``. None if it does not start so."""
    done = 0
    for i, ch in enumerate(title):
        if done == len(key):
            return title[i:].lstrip("ーｰ") if revision > 1 else title[i:]
        for c in title_key(ch):
            if done >= len(key) or c != key[done]:
                return None
            done += 1
    return "" if done == len(key) else None


def only_marks(rest: str) -> bool:
    """Nothing but numbering, a bracketed note or signs: the title adds no name of its own."""
    text = folded(rest)
    if re.fullmatch(r"\s*[(【\[].*[)】\]]\s*", text):
        return True
    for pattern in (*_SEASON, *_HALF, _LATER_HALF):
        text = pattern.sub(" ", text)
    text = _BARE.sub(" ", text)
    text = re.sub(r"\b(?:tv|アニメ|シリーズ|the|animation|part|season|series|final|ファイナル|next|r|s|続|新|目|その)\b", " ", text)
    return not _SPLIT.sub("", text)


@dataclass(frozen=True, slots=True)
class Facts:
    format: str
    last: int | None  # month of the last broadcast, counted like ``Known.month``


def facts_of(records: Records) -> dict[tuple[str, str], Facts]:
    return {(p, sid): Facts(r.format, _months(end.value if (end := r.first("end_date")) else None))
            for p, rs in records.items() for sid, r in rs.items()}


def ordinals_of(links: dict[str, list[dict]]) -> dict[str, int]:
    """Place of each season in its series, only when Wikidata states a single one."""
    out = {}
    for sid, parents in links.items():
        found = {p["ordinal"] for p in parents if p["ordinal"].isdigit()}
        if len(found) == 1:
            out[sid] = int(found.pop())
    return out


@dataclass(frozen=True, slots=True)
class Answer:
    kind: str
    known: Known | None
    why: str


@dataclass(slots=True)
class _Tie:
    """One record that shares something with the listing."""

    known: Known
    how: str  # id, title, reading, marks, sibling, new_version, subtitle, side_work, beginning
    shared: int  # length of the common title
    number: int | None = None  # season that the title of the record states
    dated: bool = True  # may a shared premiere month identify the season? (rule of the first version)


def ties(x: Listing, index: SeasonIndex, ids: IdMap, revision: int = 2) -> list[_Tie]:
    out, base = [], title_key(base_title(x.title))
    later = (season_asked(x).season or 1) > 1
    for k, how in index.related(x, ids):
        siblings = [t[len(base):] for t in k.titles if len(base) >= MIN_MARKED and t.startswith(base) and only_marks(t[len(base):])]
        number = next((n for rest in siblings if (n := marks(rest).season)), None)
        dated = how != "same_beginning"
        if how in ("id", "title"):
            out.append(_Tie(k, how, len(title_key(x.title)), number, dated))
            continue
        common = [(len(t), rest) for t in k.titles if len(t) >= MIN_MARKED and (rest := rest_after(x.title, t, revision)) is not None]
        size, rest = max(common, default=(0, ""))
        if common and (only_marks(rest) or size >= MIN_TITLE):
            m = marks(rest)
            year = _YEAR.search(folded(rest))
            if year and revision > 1 and k.year and str(k.year) in year.group():
                year = None  # the record is that very version
            kind = ("new_version" if year else "side_work" if m.side
                    else "marks" if only_marks(rest) else "subtitle")
        elif siblings:  # both titles are the same name with different numbering
            kind, size = "sibling", len(base)
        elif revision > 1 and later and how == "same_beginning" and head(x.title) == title_key(base_title(x.title)):
            kind, size = "sibling", len(base)  # 'X 2' against 'X ~ its long subtitle ~'
        else:
            kind = "reading" if how == "reading" else "beginning"
        out.append(_Tie(k, kind, size, number, dated))
    return out


def _start(x: Listing) -> int:
    return x.year * 12 + x.month - 1


def season_asked(x: Listing) -> Marks:
    return marks(re.sub(r"^[^\s(（第]+", "", x.title) or x.title)


def classify(listings: list[Listing], index: SeasonIndex, ids: IdMap, *, ordinals: dict[str, int],
             facts: dict[tuple[str, str], Facts], revision: int = 2) -> dict[str, Answer]:
    """``ordinals``: stated place of a season in its series."""
    out: dict[str, Answer] = {}
    taken: set[tuple[str, str]] = set()
    tied = {x.tid: ties(x, index, ids, revision) for x in listings}
    ordered = sorted(listings, key=lambda x: (_start(x), int(x.tid)))
    node = lambda t: (t.known.provider, t.known.id)  # noqa: E731

    for x in ordered:  # 1: a record that starts when the season does
        same = [t for t in tied[x.tid] if t.known.month is not None and abs(t.known.month - _start(x)) <= 1
                and t.dated]
        if same:
            best = min(same, key=lambda t: (t.known.level != SEASON and t.known.several_seasons, t.how != "id",
                                            t.how != "title", -t.shared, t.known.id))
            out[x.tid] = Answer(OWN, best.known, f"{best.how}+date")
            taken |= {node(t) for t in same}
    for x in ordered:  # 2: no date, or an early premiere, but the same name, id or stated number
        if x.tid in out:
            continue
        asked = season_asked(x)
        fits = []
        for t in tied[x.tid]:
            k = t.known
            if node(t) in taken or t.how in ("side_work", "beginning", "new_version"):
                continue
            near = k.month is not None and abs(k.month - _start(x)) <= PREMIERE_GAP
            undated = k.month is None and k.year in (None, x.year)
            numbered = bool(asked.season and (k.level == SEASON or t.number) and not asked.half
                            and (t.number or ordinals.get(k.id)) == asked.season and (undated or near))
            if numbered or (t.how in ("id", "title") and (undated or near) and not (asked.half or 1) > 1):
                fits.append((t, "number" if numbered else t.how))
        if fits:
            best, why = min(fits, key=lambda f: (f[1] != "number", f[1] != "id", -f[0].shared, f[0].known.id))
            out[x.tid] = Answer(OWN, best.known, f"{why}+no_exact_date")
            taken.add(node(best))
    for x in ordered:
        if x.tid not in out:
            out[x.tid] = _work_of(x, tied[x.tid], facts)
    return out


def _work_of(x: Listing, found: list[_Tie], facts: dict[tuple[str, str], Facts]) -> Answer:
    start, asked = _start(x), season_asked(x)
    earlier = [t for t in found if t.known.month is None and (t.known.year or 0) <= x.year
               or t.known.month is not None and t.known.month <= start + 1 or t.how == "id"]

    def last(t: _Tie) -> int | None:
        return facts[t.known.provider, t.known.id].last or t.known.month

    spanning = [t for t in earlier if t.how in ("id", "marks", "sibling", "title") and t.known.month is not None
                and (asked.half or t.how == "id") and (end := last(t)) is not None
                and t.known.month < start <= end and end - t.known.month <= SPAN_MONTHS]
    if spanning:
        best = min(spanning, key=lambda t: (t.known.level != SEASON, t.how != "id", -t.shared, t.known.id))
        return Answer(SPANS, best.known, best.how)

    family = [end for t in earlier if t.how != "side_work" and t.known.month is not None and t.known.month < start
              and (end := last(t)) is not None]
    on_air_lately = bool(family) and start - max(family) <= MAX_PAUSE

    on_screen = lambda t: facts[t.known.provider, t.known.id].format in ("tv", "ona", "unknown")  # noqa: E731
    asserted = [t for t in earlier if t.how == "id" or (t.how in ("title", "marks", "sibling", "reading") and on_screen(t))
                or (t.how == "subtitle" and on_screen(t) and on_air_lately)]
    # Among equals, the latest one: after a remake, a new season continues the remake.
    order = lambda t: (t.how != "id", -t.shared, -(t.known.month or 0), t.known.level != WORK, t.known.id)  # noqa: E731
    if asserted:
        best = min(asserted, key=order)
        return Answer(SERIES, best.known, best.how)
    if found:
        best = min(found, key=order)
        return Answer(RELATED, best.known, best.how)
    return Answer(UNKNOWN, None, "")
