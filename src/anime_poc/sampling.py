"""Stratified validation sample drawn from the three sources, plus curated hard cases."""

from __future__ import annotations

import random
from collections import defaultdict

from .catalog import Records
from .matching import AUTO, SAME, Link, build_candidate, fuzzy_candidates
from .models import WORK, SourceRecord

SEED = 20261230
PER_SOURCE = 36
MERGE_SEED, MERGE_SIZE = 31, 200  # round 3 of data/validation/merge_review.csv
ERAS = (("-1989", 0, 1989), ("1990-2004", 1990, 2004), ("2005-2019", 2005, 2019), ("2020-", 2020, 9999))

# Known difficult families: remakes, homonyms, sequels, films, OVA/ONA, long franchises.
# They are searched by title key in every source; ids are never hard-coded here.
CURATED = (
    "鋼の錬金術師", "鋼の錬金術師 FULLMETAL ALCHEMIST", "HUNTER×HUNTER", "フルーツバスケット",
    "うる星やつら", "進撃の巨人", "新世紀エヴァンゲリオン", "攻殻機動隊 STAND ALONE COMPLEX",
    "カウボーイビバップ", "カウボーイビバップ 天国の扉", "蟲師", "蟲師 続章", "AKIRA", "千と千尋の神隠し",
    "君の名は。", "鉄腕アトム", "ゲゲゲの鬼太郎", "ルパン三世", "ONE PIECE", "NARUTO -ナルト- 疾風伝",
    "機動戦士ガンダム", "機動戦士ガンダムUC", "Fate/stay night", "Fate/Zero", "トライガン", "TRIGUN STAMPEDE",
    "デビルマン", "DEVILMAN crybaby", "ジョジョの奇妙な冒険", "銀河英雄伝説", "フリクリ", "サイバーパンク エッジランナーズ",
    "葬送のフリーレン", "鬼滅の刃", "魔法少女まどか☆マギカ", "PERFECT BLUE",
)


def year_of(record: SourceRecord) -> int | None:
    start = record.first("start_date")
    return int(start.value[:4]) if start else None


def era_of(year: int | None) -> str:
    return next((name for name, lo, hi in ERAS if year is not None and lo <= year <= hi), "unknown")


def draw(records: Records, per_source: int = PER_SOURCE) -> list[tuple[str, str, str]]:
    """Return (stratum, provider, source_id): equal allocation over era x format cells."""
    rng = random.Random(SEED)
    chosen: list[tuple[str, str, str]] = []
    for provider in sorted(records):
        cells: dict[tuple[str, str], list[str]] = defaultdict(list)
        for sid, r in records[provider].items():
            if r.level == WORK and year_of(r):
                cells[(era_of(year_of(r)), r.format)].append(sid)
        queues = {}
        for cell in sorted(cells):
            ids = sorted(cells[cell])
            rng.shuffle(ids)
            queues[cell] = ids
        picked = 0
        while picked < per_source and any(queues.values()):
            for cell, ids in queues.items():
                if ids and picked < per_source:
                    chosen.append((f"{cell[0]}|{cell[1]}", provider, ids.pop()))
                    picked += 1
    return chosen


def draw_merges(links: list[Link], seen: set[frozenset[str]], sampled: set[str]) -> tuple[list[Link], int]:
    """Round 3: simple random sample of automatic merges, plus the size of its population.

    Pairs reviewed in earlier rounds and records of the labelled sample are left out, because they
    were used to tune the rules.
    """
    pool = sorted((l for l in links if l.status == AUTO and l.relation == SAME
                   and frozenset((l.a[1], l.b[1])) not in seen and not {l.a[1], l.b[1]} & sampled),
                  key=lambda l: (l.a, l.b))
    return random.Random(MERGE_SEED).sample(pool, min(MERGE_SIZE, len(pool))), len(pool)


def curated(records: Records) -> list[tuple[str, str, str]]:
    from .normalize import title_key

    wanted = {title_key(t) for t in CURATED}
    out = []
    for provider in ("wikidata",):
        for sid, r in records.get(provider, {}).items():
            if r.level == WORK and any(title_key(v) in wanted for v in r.values("title_ja")):
                out.append(("curated", provider, sid))
    return sorted(out)


def candidate_table(records: Records, seeds: list[tuple[str, str, str]], limit: int = 5):
    """Loose candidates for manual labelling. Shows no matcher decision, to keep labels blind."""
    pools = {p: [build_candidate(r) for r in rs.values() if r.level == WORK] for p, rs in records.items()}
    by_id = {p: {c.id: c for c in pool} for p, pool in pools.items()}
    for stratum, provider, sid in seeds:
        seed = by_id[provider][sid]
        for other in sorted(pools):
            if other == provider:
                continue
            found = {c.id: s for s, c in fuzzy_candidates(seed, pools[other], limit)}
            for value in seed.ids.get(other, ()):
                if value in by_id[other]:
                    found.setdefault(value, 0.0)
            for c in pools[other]:
                if sid in c.ids.get(provider, ()):
                    found.setdefault(c.id, 0.0)
            yield stratum, provider, sid, other, list(found.items())
