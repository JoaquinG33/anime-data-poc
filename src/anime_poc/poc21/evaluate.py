"""Measures of PoC 2.1 that need no new audit: frames, regression, suspected duplicates and planted errors.

Publishes counts only (results/poc2_1). Everything that names a season stays in data/poc2_1, outside the repository.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter, defaultdict
from functools import cached_property
from pathlib import Path

from ..config import RESULTS_DIR, VALIDATION_DIR, data_dir
from ..models import SEASON, WORK, Attribute, SourceRecord
from ..normalize import title_key
from ..report import read_csv
from ..store import SourceStore
from ..poc2 import identify as idf
from ..poc2 import references, unify
from ..poc2 import season_coverage as sc
from ..poc2.references import Listing
from . import enrich, estimate, names, split
from . import resolve as rs
from .estimate import DOUBT, LINK, SEASON_ABSENT, SPANS, WORK_ABSENT, Case

OUT, LABELS = RESULTS_DIR / "poc2_1", VALIDATION_DIR / "poc2"
FORMATS, SINCE = ("tv", "ona", "ova"), 2005
LINKS, ABSENCES, DOUBTS = "links", "absences", "doubts"
STRATA = {"links_evident": LINKS, "links_hard": LINKS, "absences_known_work": ABSENCES, "absences_unknown_work": ABSENCES,
          "doubts": DOUBTS}


def home() -> Path:
    return data_dir() / "poc2_1"


def year(r: SourceRecord) -> int:
    start = r.first("start_date")
    return int(start.value[:4]) if start else 0


def mal_ids(r: SourceRecord) -> list[str]:
    return [a.value for a in r.attributes if a.name == "external_id" and a.qualifier == "myanimelist"]


def load_descriptors(path: Path) -> dict[str, dict]:
    """anime-offline-database (ODbL): what an auditor may see of a season. Only ids that name one entry."""
    found = defaultdict(list)
    for e in json.loads(path.read_text(encoding="utf-8"))["data"]:
        for url in e["sources"]:
            if m := re.match(r"https://myanimelist\.net/anime/(\d+)", url):
                found[m[1]].append(e)
    return {mal: entries[0] for mal, entries in found.items() if len(entries) == 1}


def of_listing(x: Listing) -> SourceRecord:
    """A season of the calendar as a question, only to repeat the audited cases. It never feeds the catalogue."""
    at = [Attribute("title_ja", x.title, lang="ja"), Attribute("external_id", x.tid, qualifier="syobocal")]
    if x.kana:
        at.append(Attribute("title_kana", x.kana))
    if x.year:
        at.append(Attribute("start_date", f"{x.year}-{x.month:02}" if x.month else str(x.year), qualifier="month" if x.month else "year"))
    if x.episodes:
        at.append(Attribute("episode_count", str(x.episodes)))
    return SourceRecord("syobocal", x.tid, WORK, "tv", "", "", "", at)


INPUTS = {**{f"{n}.sqlite": "sources" for n in ("annict", "wikidata", "madb")},
          **{f"{n}.json": "poc2" for n in ("rivals", "wikidata_tids", "series_links", "syoboi")},
          **{f"{n}.json": "poc2_1" for n in ("wikidata_extra", "seen_families")}}


def snapshot() -> Path:
    """The copy of the inputs that the audited sample belongs to. A later download of a source does not touch it."""
    return home() / "inputs"


class Inputs:
    """Loaded once, each part when it is needed. From the frozen copy, once there is one."""

    def _path(self, name: str) -> Path:
        return snapshot() / name if snapshot().is_dir() else data_dir() / INPUTS[name] / name

    def _json(self, name: str): return json.loads(self._path(name).read_text(encoding="utf-8"))

    def _store(self, name: str) -> dict[str, SourceRecord]:
        return SourceStore(self._path(f"{name}.sqlite").parent, name).load()

    @cached_property
    def annict(self): return self._store("annict")

    @cached_property
    def tids(self) -> dict[str, set[str]]:
        out = defaultdict(set)
        for qid, tid in self._json("wikidata_tids.json"):
            out[qid].add(tid)
        return out

    @cached_property
    def extra(self): return enrich.load(self._path("wikidata_extra.json"))

    @cached_property
    def plain(self): return unify.with_syoboi_ids({"wikidata": self._store("wikidata")}, self.tids)["wikidata"]

    @cached_property
    def wikidata(self): return enrich.with_names(self.plain, self.extra)

    @cached_property
    def descriptors(self): return load_descriptors(self._path("rivals.json"))

    @cached_property
    def seen(self) -> set[str]: return set(self._json("seen_families.json"))

    @cached_property
    def answers(self) -> dict[str, rs.Answer]: return rs.resolve(self.annict, self.wikidata, self.extra)

    @cached_property
    def ordinals(self): return idf.ordinals_of(self._json("series_links.json"))

    @cached_property
    def catalogue(self) -> unify.Catalogue:
        """The one of PoC 2, to compare with it."""
        return unify.build({"madb": self._store("madb"), "wikidata": self.plain, "annict": self.annict}, self.ordinals)

    @cached_property
    def listings(self) -> list[Listing]:
        return sc.tv_listings(references.load_listings(self._path("syoboi.json")))


# --- Frames ---------------------------------------------------------------------------------------------

def stratum(a: rs.Answer) -> str:
    if a.kind in (LINK, SPANS):
        return "links_evident" if a.evident else "links_hard"
    return {SEASON_ABSENT: "absences_known_work", WORK_ABSENT: "absences_unknown_work", DOUBT: "doubts"}[a.kind]


def describable(data: Inputs) -> dict[str, str]:
    """Annict record -> MAL id, when that id is of nobody else and the public entry has the same year."""
    used = Counter(m for r in data.annict.values() for m in mal_ids(r))
    out = {}
    for sid, r in data.annict.items():
        ids = mal_ids(r)
        if len(ids) == 1 and used[ids[0]] == 1 and (e := data.descriptors.get(ids[0])):
            if abs((e.get("animeSeason", {}).get("year") or 0) - year(r)) <= 1:
                out[sid] = ids[0]
    return out


def forward_frame(data: Inputs) -> dict[str, list[str]]:
    free, public = split.reserved(data.annict, data.seen), describable(data)
    out = {name: [] for name in STRATA}
    for sid in sorted(free & public.keys(), key=int):
        r = data.annict[sid]
        if r.format in FORMATS and year(r) >= SINCE:
            out[stratum(data.answers[sid])].append(sid)
    return out


def reverse_frame(data: Inputs) -> list[str]:
    free = split.reserved(data.plain, data.seen)
    return sorted(q for q in free if data.plain[q].level == SEASON and year(data.plain[q]) >= SINCE)


def sizes(frame: dict[str, list[str]]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {LINKS: {}, ABSENCES: {}, DOUBTS: {}}
    for name, ids in frame.items():
        out[STRATA[name]][name] = len(ids)
    return out


def standing(q: str, data: Inputs) -> str:
    """What the system says about a record of Wikidata, looking from it."""
    if any(a.record == q for a in data.answers.values()):
        return estimate.LINKED
    return estimate.FLAGGED if any(a.kind == DOUBT and q in a.candidates for a in data.answers.values()) else estimate.SILENT


def frame_table(data: Inputs) -> list[dict]:
    forward = forward_frame(data)
    total = sum(map(len, forward.values()))
    rows = [{"frame": "forward", "group": name, "seasons": len(ids), "share": round(len(ids) / total, 4)} for name, ids in forward.items()]
    linked = {a.record for a in data.answers.values() if a.record}
    shown = {c for a in data.answers.values() if a.kind == DOUBT for c in a.candidates}
    reverse = reverse_frame(data)
    seen = Counter("linked" if q in linked else "flagged" if q in shown else "nobody_claims_it" for q in reverse)
    rows += [{"frame": "reverse", "group": k, "seasons": n, "share": round(n / len(reverse), 4)} for k, n in sorted(seen.items())]
    marks = Counter(a.independence for ids in (forward["links_evident"], forward["links_hard"]) for a in (data.answers[i] for i in ids))
    links = sum(marks.values())
    return rows + [{"frame": "forward_links_by_origin_of_evidence", "group": k, "seasons": n, "share": round(n / links, 4)}
                   for k, n in sorted(marks.items())]


# --- Regression ----------------------------------------------------------------------------------------

Truth = tuple[str, str]


def _qid(text: str) -> str:
    return text.rsplit("/", 1)[-1].strip()


def truth_of(row: dict, candidate: str) -> Truth:
    if "?" in (row["coverage"], row["proposal"]):
        return estimate.UNDECIDABLE, ""
    kind = {"own": estimate.SAME, "spans": estimate.COVERS}.get(row["coverage"], estimate.NONE)
    if kind == estimate.NONE:
        return kind, ""
    return kind, candidate if row["proposal"] == kind else _qid(row["other_record"])


def revised(truth: Truth, first: int | None, targets: rs.Targets) -> tuple[Truth, str]:
    """The definitions of CRITERIA.md applied to an old label. It looks at the documented relations, never at any answer."""
    kind, record = truth
    t = targets.items.get(record)
    if kind != estimate.SAME or t is None or t.level == SEASON:
        return truth, ""
    seasons = [targets.items[x] for x in targets.children.get(record, ()) if targets.items[x].level == SEASON]
    own = [s.id for s in seasons if s.first is not None and first is not None and abs(s.first - first) <= rs.NEAR]
    if len(own) == 1:
        return (kind, own[0]), "the season has a record of its own"
    if len(seasons) > 1:
        return (estimate.NONE, ""), "the record describes a series of several seasons"
    return truth, ""


def old_answers(data: Inputs) -> dict[str, rs.Answer]:
    """Last rule of PoC 2, in the words of this one."""
    madb = data._store("madb")
    base = {"madb": madb, "wikidata": data._store("wikidata")}
    ids = references.load_id_map(data_dir() / "poc2" / "arm.json")
    found = idf.classify(data.listings, sc.SeasonIndex(base, data.tids), ids, ordinals=data.ordinals, facts=idf.facts_of(base))
    kinds = {idf.OWN: LINK, idf.SPANS: SPANS, idf.SERIES: SEASON_ABSENT, idf.RELATED: DOUBT, idf.UNKNOWN: WORK_ABSENT}
    return {t: rs.Answer(kinds[a.kind], a.known.id if a.kind in (idf.OWN, idf.SPANS) else "", a.known.id if a.kind == idf.SERIES else "",
                         (a.known.id,) if a.known else ()) for t, a in found.items()}


def judged(answers: dict[str, rs.Answer], truths: dict[str, Truth], known: set[str]) -> dict[str, str]:
    return {t: estimate.outcome(Case("", a.kind, a.record, frozenset(a.candidates), kind, record, record in known))
            for t, (kind, record) in truths.items() if (a := answers.get(t))}


GOOD = {estimate.RIGHT, estimate.TRULY_ABSENT, estimate.OUTSIDE}
BAD = {estimate.WRONG, estimate.HIDDEN}


def compared(before: dict[str, str], after: dict[str, str]) -> dict[str, int]:
    """M6 is ``right_to_wrong``. The other movements are published as well."""
    group = lambda x: "right" if x in GOOD else "wrong" if x in BAD else "doubt" if x == estimate.AMBIGUOUS else "undecidable"  # noqa: E731
    moves = Counter(f"{group(before[t])}_to_{group(after[t])}" for t in before)
    return {"right_to_wrong": 0, "right_to_doubt": 0, "wrong_to_right": 0, "wrong_to_doubt": 0, "wrong_to_wrong": 0, **moves}


def regression(data: Inputs) -> tuple[list[dict], list[dict], list[dict]]:
    """Outcomes and movements (public) and the relabelled rows (private)."""
    private = data_dir() / "poc2" / "ai_audit" / "private"
    sheet = {r["tid"]: r for r in read_csv(private / "original_sheet.csv")}
    first = {r["tid"]: r for r in read_csv(LABELS / "season_labels_v2.csv")}
    solved = {**first, **{r["tid"]: r for r in read_csv(private / "resolutions.csv")}}
    targets, known = rs.Targets(data.wikidata, data.extra), set(data.wikidata) | set(data._store("madb"))
    queries = {x.tid: of_listing(x) for x in data.listings}
    new, old = rs.resolve(queries, data.wikidata, data.extra), old_answers(data)
    labels: dict[str, dict[str, Truth]] = {"published": {}, "after_the_audit": {}, "with_the_new_criteria": {}}
    changes = []
    for t in first:
        candidate = _qid(sheet[t]["candidate"])
        a, b = truth_of(first[t], candidate), truth_of(solved[t], candidate)
        c, why = revised(b, rs.profile(queries[t]).first, targets)
        labels["published"][t], labels["after_the_audit"][t], labels["with_the_new_criteria"][t] = a, b, c
        if a != c:
            row = solved[t]
            changes.append({"tid": t, "old": "/".join(a), "new": "/".join(c), "reason": why or f"resolved after the audit: {row['cause']}",
                            "evidence": f"relations of {b[1]} in Wikidata" if why else row["evidence"]})
    outcomes, moves = [], []
    for name, truths in labels.items():
        before, after = judged(old, truths, known), judged(new, truths, known)
        for rule, got in (("poc2_revision_2", before), ("poc2_1", after)):
            outcomes += [{"sample": "120_audited", "labels": name, "rule": rule, "outcome": k, "seasons": n} for k, n in sorted(Counter(got.values()).items())]
        moves += [{"sample": "120_audited", "labels": name, "movement": k, "cases": n} for k, n in compared(before, after).items()]
    moves += _pairs(data) + _works(data, new, old)
    return outcomes, moves, changes


def _pairs(data: Inputs) -> list[dict]:
    """Labelled pairs of Annict and Wikidata from the validation of the catalogue."""
    unit = {n: u.id for u in data.catalogue.units for n in u.nodes}
    moves = Counter({"right_to_wrong": 0})
    for r in read_csv(LABELS / "merge_labels.csv"):
        ends = {r["provider"]: r["source_id"], r["other_provider"]: r["other_id"]}
        if set(ends) != {"annict", "wikidata"} or r["relation"] not in ("same", "different"):
            continue
        a, q, same = data.answers[ends["annict"]], ends["wikidata"], r["relation"] == "same"
        before = unit.get(("annict", ends["annict"])) == unit.get(("wikidata", q))
        if same:
            now = "right" if a.record == q else "doubt" if q in a.candidates else "wrong"
            if a.record and a.record != q:  # Wikidata has the same work twice: any of them is right
                now = "right_with_its_duplicate" if (("annict", ends["annict"]), a.record) in _duplicates() else "wrong"
        else:
            now = "wrong" if a.record == q and a.kind == LINK else "right"
        moves[f"{'right' if before == same else 'wrong'}_to_{now}"] += 1
    return [{"sample": "labelled_pairs_annict_wikidata", "labels": "published", "movement": k, "cases": n} for k, n in sorted(moves.items())]


def _duplicates() -> set[tuple[tuple[str, str], str]]:
    """Annict record and record of Wikidata that the published labels give as the same."""
    out = set()
    for r in read_csv(LABELS / "merge_labels.csv"):
        ends = {r["provider"]: r["source_id"], r["other_provider"]: r["other_id"]}
        if r["relation"] == "same" and set(ends) == {"annict", "wikidata"}:
            out.add((("annict", ends["annict"]), ends["wikidata"]))
    return out


def _works(data: Inputs, new: dict[str, rs.Answer], old: dict[str, rs.Answer]) -> list[dict]:
    """Works that the first rules named. A work labelled as wrong must not be named again."""
    wrong = {(r["tid"], r["source_id"]) for r in read_csv(LABELS / "identify_labels.csv") if r["relation"] == "wrong"}
    named = lambda a, tid: (tid, a.work or a.record) in wrong  # noqa: E731
    count = Counter(f"{'wrong' if named(old[t], t) else 'not_wrong'}_to_{'wrong' if named(new[t], t) else 'not_wrong'}" for t, _ in wrong)
    return [{"sample": "works_labelled_as_wrong", "labels": "published", "movement": k, "cases": n}
            for k, n in sorted({"not_wrong_to_wrong": 0, **count}.items())]


# --- Suspected duplicates of the catalogue -------------------------------------------------------------------

def suspected(data: Inputs) -> list[dict]:
    """Units of PoC 2 with only Annict and only Wikidata, in one series, with the same date or number."""
    c, targets = data.catalogue, rs.Targets(data.wikidata, data.extra)
    unit, waiting = {u.id: u for u in c.units}, {frozenset((t.a, t.b)) for t in unify.queue(c)}
    out = []
    for ids in c.series.values():
        units = [unit[i] for i in ids]
        lonely = [u for u in units if {n[0] for n in u.nodes} == {"wikidata"} and data.wikidata[u.nodes[0][1]].level == SEASON and not u.division]
        others = [u for u in units if any(n[0] == "annict" for n in u.nodes) and not any(n[0] == "wikidata" for n in u.nodes)]
        for w in lonely:
            t, order = targets.items[w.nodes[0][1]], data.ordinals.get(w.nodes[0][1])
            for a in others:
                sid = next(n for n in a.nodes if n[0] == "annict")[1]
                q = rs.profile(data.annict[sid])
                months = rs.gap(q, t)
                number = bool(order and unify.view(data.annict[sid]).marks.season == order)
                if (months is not None and months <= 1) or number:
                    now = data.answers[sid]
                    words = q.full | q.bases | q.readings
                    before = unify.view(data.plain[t.id])
                    out.append({
                        "wikidata": t.id, "annict": sid, "queue_of_poc2": any(frozenset((n, m)) in waiting for n in w.nodes for m in a.nodes),
                        "sign": "date" if not number else "number" if months is None or months > 1 else "date_and_number",
                        "title_was_readable": bool(words & (before.titles | before.base | before.readings)),
                        "now": ("linked" if now.kind == LINK else "part_of_it") if now.record == t.id else
                               "in_review" if now.kind == DOUBT and t.id in now.candidates else
                               "linked_to_another" if now.record else "silent"})
                    break
    return out


def suspected_table(rows: list[dict]) -> list[dict]:
    count = Counter((r["queue_of_poc2"], r["title_was_readable"], r["now"]) for r in rows)
    return [{"in_queue_of_poc2": q, "title_was_readable_for_poc2": t, "poc2_1": now, "pairs": n} for (q, t, now), n in sorted(count.items())]


# --- M7: do the metrics see the errors? ----------------------------------------------------------------------

def _perfect(size: dict[str, dict[str, int]], drawn: dict[str, int]) -> list[Case]:
    """An invented system that never fails, with the shape of the real sample."""
    answers = {"links_evident": LINK, "links_hard": LINK, "absences_known_work": SEASON_ABSENT, "absences_unknown_work": WORK_ABSENT, "doubts": DOUBT}
    out = []
    for name in STRATA:
        for n in range(min(drawn[name], size[STRATA[name]][name])):
            right, doubt = f"{name}{n}", name == "doubts"
            exists = STRATA[name] != ABSENCES
            out.append(Case(name, answers[name], right if exists and not doubt else "", frozenset({right}) if doubt else frozenset(),
                            estimate.SAME if exists else estimate.NONE, right if exists else ""))
    return out


def planted(size: dict[str, dict[str, int]], drawn: dict[str, int], seed: int = 7) -> list[dict]:
    """Each kind of error, planted in a perfect sample, must make its own gate fail, and only a perfect one passes."""
    from dataclasses import replace

    rng = random.Random(seed)
    clean = _perfect(size, drawn)

    def spoil(name: str, share: float, change) -> list[Case]:
        chosen = set(rng.sample([i for i, c in enumerate(clean) if c.stratum == name], max(1, round(share * sum(c.stratum == name for c in clean)))))
        return [change(c) if i in chosen else c for i, c in enumerate(clean)]

    hidden = lambda c: replace(c, truth=estimate.SAME, true_record="exists")  # noqa: E731
    tests = [
        ("joined_with_a_sister_season", "links_hard", 0.05, lambda c: replace(c, true_record="sister"), "M1_hard"),
        ("joined_although_it_does_not_exist", "links_evident", 0.05, lambda c: replace(c, truth=estimate.NONE, true_record=""), "M1"),
        ("whole_season_read_as_one_half", "links_hard", 0.05, lambda c: replace(c, truth=estimate.COVERS), "M1_hard"),
        ("existing_season_called_missing", "absences_known_work", 0.06, hidden, "M2_known_work"),
        ("existing_work_called_unknown", "absences_unknown_work", 0.08, hidden, "M2"),
        ("doubt_without_the_right_record", "doubts", 0.08, lambda c: replace(c, true_record="not_shown"), "M5_list")]
    failed = lambda cases, sizes: {g.metric for g in estimate.forward_gates(cases, sizes) if g.met is False}  # noqa: E731
    rows = [{"planted": "nothing", "stratum": "", "share": 0.0, "gate": "", "detected": not failed(clean, size)}]
    for error, name, share, change, gate in tests:
        rows.append({"planted": error, "stratum": name, "share": share, "gate": gate, "detected": gate in failed(spoil(name, share, change), size)})
    many = {**size, DOUBTS: {"doubts": sum(sum(g.values()) for g in size.values())}}
    rows.append({"planted": "everything_sent_to_review", "stratum": "doubts", "share": 0.5, "gate": "M5_rate", "detected": "M5_rate" in failed(clean, many)})
    for error, share, wrong, gate in (("season_of_the_source_nobody_mentions", 0.03, estimate.SILENT, "M3"),
                                      ("season_of_the_source_only_in_doubts", 0.12, estimate.FLAGGED, "M4")):
        got = [wrong] * round(200 * share) + [estimate.LINKED] * (200 - round(200 * share))
        rows.append({"planted": error, "stratum": "reverse", "share": share, "gate": gate,
                     "detected": gate in {g.metric for g in estimate.reverse_gates(got) if g.met is False}})
    return rows
