"""Films, OVA, ONA and specials: separate Japanese works from the rest before judging the coverage.

The first measurement (``season_coverage.rival_coverage``) divided by everything that the big western
catalogues list. They also list Chinese and Korean animation, music videos and adverts. Here each entry gets
an origin and a kind of content from the reference list itself, never from Wikidata or Annict: using
the sources under test to decide what counts would inflate their coverage.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from ..catalog import Records
from ..evaluation import ratio_row
from .references import IdMap
from .season_coverage import era

FORMATS = ("MOVIE", "OVA", "ONA", "SPECIAL")
JAPANESE, FOREIGN, COPRODUCTION, UNCLEAR = "japanese", "foreign", "coproduction", "unclear"
FOREIGN_TAGS = {"chinese animation", "chinese production", "korean animation", "south korean production",
                "taiwanese production"}
SHARED_TAGS = {"sino-japanese co-production", "korean-japanese co-production"}
PROMOTION_TAGS = {"promotional", "commercials", "commercial", "advertisement"}
ADULT_TAGS = {"hentai", "adult audience only"}
RECAP_TAGS = {"recap", "compilation"}
MUSIC_VIDEO_SECONDS = 600  # longer pieces tagged as music are concerts, films or stories about music
STUDIO_MIN, STUDIO_SHARE = 3, 0.9  # tagged works needed to trust the usual origin of a studio
CONTENTS = ("music_video", "promotion", "adult", "recap", "story")
_KANA, _HANGUL = re.compile(r"[ぁ-ゖァ-ヺ]"), re.compile(r"[가-힣]")


@dataclass(slots=True)
class Entry:
    key: str
    type: str
    year: int
    mal: set[str]
    anilist: set[str]
    tags: set[str]
    studios: set[str]
    names: list[str]
    seconds: int | None
    upcoming: bool
    origin: str = ""
    evidence: str = ""
    content: str = ""
    in_wikidata: bool = False
    in_annict: bool = False




def load_entries(path: Path) -> list[Entry]:
    """Every entry with a year, of any type: the studios are learnt from all of them."""
    out = []
    for raw in json.loads(path.read_text(encoding="utf-8"))["data"]:
        ids = {"mal": set(), "anilist": set()}
        for url in raw["sources"]:
            if m := re.match(r"https://(myanimelist\.net|anilist\.co)/anime/(\d+)", url):
                ids["mal" if m.group(1).startswith("my") else "anilist"].add(m.group(2))
        out.append(Entry(min(raw["sources"]), raw["type"], raw.get("animeSeason", {}).get("year") or 0, **ids,
                         tags=set(raw.get("tags") or ()), studios=set(raw.get("studios") or ()),
                         names=[raw["title"], *raw.get("synonyms", ())],
                         seconds=(raw.get("duration") or {}).get("value"), upcoming=raw["status"] == "UPCOMING"))
    return out


def stated_origin(e: Entry) -> str:
    foreign, japanese = bool(e.tags & FOREIGN_TAGS), "japanese production" in e.tags
    if e.tags & SHARED_TAGS or (foreign and japanese):
        return COPRODUCTION
    return FOREIGN if foreign else JAPANESE if japanese else ""


def classify(entries: list[Entry]) -> None:
    """Origin, from the strongest evidence to the weakest; what has none stays ``unclear``."""
    studios: dict[str, Counter] = defaultdict(Counter)
    for e in entries:
        if (stated := stated_origin(e)) in (JAPANESE, FOREIGN):
            for studio in e.studios:
                studios[studio][stated] += 1

    def usual(studio: str) -> str:
        counts = studios.get(studio)
        if not counts or (total := sum(counts.values())) < STUDIO_MIN:
            return ""
        origin, n = counts.most_common(1)[0]
        return origin if n / total >= STUDIO_SHARE else ""

    for e in entries:
        by_studio = {o for s in e.studios if (o := usual(s))}
        if stated := stated_origin(e):
            e.origin, e.evidence = stated, "tag"
        elif by_studio:
            e.origin, e.evidence = (by_studio.pop(), "studio") if len(by_studio) == 1 else (COPRODUCTION, "studio")
        elif any(_KANA.search(n) for n in e.names):
            e.origin, e.evidence = JAPANESE, "kana_title"
        elif any(_HANGUL.search(n) for n in e.names):
            e.origin, e.evidence = FOREIGN, "hangul_title"
        else:
            e.origin, e.evidence = UNCLEAR, "none"
        e.content = content_of(e)


def content_of(e: Entry) -> str:
    if "music" in e.tags and e.type != "MOVIE" and (e.seconds is None or e.seconds <= MUSIC_VIDEO_SECONDS):
        return "music_video"
    if e.tags & PROMOTION_TAGS:
        return "promotion"
    if e.tags & ADULT_TAGS:
        return "adult"
    return "recap" if e.tags & RECAP_TAGS else "story"


def mark_presence(entries: list[Entry], records: Records, ids: IdMap, annict: dict[str, set[str]] | None = None) -> None:
    """``annict``: ids read from Annict itself ({"mal": ...}). Without it, the public map gives a minimum."""
    known: dict[str, set[str]] = {"myanimelist": set(), "anilist": set()}
    for r in records["wikidata"].values():
        for a in r.attributes:
            if a.name == "external_id" and a.qualifier in known:
                known[a.qualifier].add(a.value)
    for e in entries:
        e.in_wikidata = bool(e.mal & known["myanimelist"] or e.anilist & known["anilist"])
        rows = [ids.by_mal.get(i, {}) for i in e.mal] + [ids.by_anilist.get(i, {}) for i in e.anilist]
        e.in_annict = any(r.get("annict_id") for r in rows) or bool(annict and e.mal & annict["mal"])


def universe(entries: list[Entry]) -> list[Entry]:
    """The same universe as the first measurement: dated entries listed by both big catalogues."""
    return [e for e in entries if e.type in FORMATS and e.mal and e.anilist and e.year and era(e.year)]


def slices(e: Entry) -> list[str]:
    """Nested universes, from the original one to the works that any anime catalogue is expected to hold."""
    out = ["all"]
    if e.origin == FOREIGN:
        return [*out, "foreign"]
    if e.origin != JAPANESE:
        return [*out, "unclear_or_shared_origin", f"unclear:{e.content}"]
    out.append("japanese")
    if e.upcoming:
        return [*out, "japanese:not_released"]
    out.append(f"japanese:{e.content}")
    return out


def coverage(entries: list[Entry]) -> list[dict]:
    counts: dict[tuple[str, str, str], Counter] = defaultdict(Counter)
    for e in universe(entries):
        for name in slices(e):
            counts[era(e.year), e.type, name].update(
                n=1, wikidata=int(e.in_wikidata), annict=int(e.in_annict), either=int(e.in_wikidata or e.in_annict))
    return [{"era": k[0], "type": k[1], "universe": k[2], **ratio_row(m, c[m], c["n"])}
            for k, c in sorted(counts.items()) for m in ("wikidata", "annict", "either")]


def gap_causes(entries: list[Entry]) -> list[dict]:
    """Why the entries that neither source holds are missing: every one gets exactly one cause."""
    counts: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for e in universe(entries):
        if not (e.in_wikidata or e.in_annict):
            counts[era(e.year), e.type][slices(e)[-1]] += 1
    out = []
    for (when, kind), c in sorted(counts.items()):
        total = sum(c.values())
        out += [{"era": when, "type": kind, "cause": cause, "missing": n, "share_of_missing": round(n / total, 4)}
                for cause, n in c.most_common()]
    return out


def evidence_table(entries: list[Entry]) -> list[dict]:
    counts = Counter((era(e.year), e.type, e.origin, e.evidence) for e in universe(entries))
    return [dict(zip(("era", "type", "origin", "evidence", "entries"), (*k, n))) for k, n in sorted(counts.items())]


def country_check(entries: list[Entry], records: Records) -> list[dict]:
    """Origin against the country of origin in Wikidata, which the rules above never see."""
    countries: dict[str, set[str]] = defaultdict(set)
    for r in records["wikidata"].values():
        stated = {a.qualifier for a in r.attributes if a.name == "country"}
        for a in r.attributes:
            if a.name == "external_id" and a.qualifier == "myanimelist":
                countries[a.value] |= stated
    out = Counter()
    for e in universe(entries):
        found = set().union(*(countries.get(i, set()) for i in e.mal))
        if found:
            truth = COPRODUCTION if "Q17" in found and len(found) > 1 else JAPANESE if "Q17" in found else FOREIGN
            out[e.origin, truth] += 1
    return [{"origin": a, "wikidata_country": b, "entries": n} for (a, b), n in sorted(out.items())]
