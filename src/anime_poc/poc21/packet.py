"""Blind audit of PoC 2.1: sample, packages, checks, arbitration and verdict. See docs/poc2_1/PROTOCOL.md.

    data/poc2_1/audit/deliver/    what the owner gives to each auditor: the same package for the first two
    data/poc2_1/audit/private/    key of the cases. Nobody who audits may see it
    data/poc2_1/audit/returned/   claude/, gpt/ and, later, gemini/

Nothing here is published except hashes and counts. A case never tells what the system answered, nor its stratum.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import random
import re
import shutil
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable
from pathlib import Path

from rapidfuzz import fuzz

from ..config import REPO_ROOT, data_dir
from ..models import SourceRecord
from ..normalize import title_key
from ..report import read_csv, write_csv
from . import estimate, resolve as rs
from .estimate import DOUBT, LINK, SPANS, Case
from .evaluate import INPUTS, STRATA, Inputs, describable, forward_frame, home, mal_ids, reverse_frame, sizes, snapshot, year

SEED = 20270131
SAMPLE = {"links_evident": 125, "links_hard": 125, "absences_known_work": 70, "absences_unknown_work": 70, "doubts": 60}
REVERSE, CONTROLS, CONTROLS_NEEDED, BATCH = 200, 20, 18, 20
SHOWN = 6  # records that every forward case lists
FIRST, ARBITER = ("claude", "gpt"), "gemini"
RECHECKED = 0.10  # agreed cases mixed with the disagreements
SHARED_ERRORS = 0.05
FORWARD_ANSWER = ("match", "record", "duplicates", "record_start", "record_episodes", "evidence", "confidence", "notes")
REVERSE_ANSWER = ("exists", "mal_ids", "duplicates", "start", "episodes", "evidence", "confidence", "notes")
MATCH, EXISTS, CONFIDENCE = {"same", "spans", "none", "?"}, {"yes", "no", "?"}, {"high", "medium", "low"}
DECLARATION = {"auditor": "", "model": "", "date": "", "web_access": None, "saw_previous_answers": None, "saw_repository": None, "remarks": ""}
FROZEN = REPO_ROOT / "results" / "poc2_1" / "frozen_sha256.txt"
INSTRUCTIONS = REPO_ROOT / "docs" / "poc2_1" / "AUDIT_INSTRUCTIONS.md"
PACKAGE = "season-identity-audit"


def root() -> Path:
    return home() / "audit"


# --- Freezing ------------------------------------------------------------------------------------------------

INPUT = "inputs/"  # prefix of the data that are frozen outside the repository
RULE = [f"src/anime_poc/{n}.py" for n in ("models", "normalize", "store", "poc2/identify", "poc2/unify", "poc2/references", "poc2/season_coverage",
                                          "poc21/names", "poc21/enrich", "poc21/resolve", "poc21/evaluate", "poc21/packet", "poc21/run")]


def digest(path: Path) -> str:
    content = path.read_bytes()
    return hashlib.sha256(content if path.suffix == ".sqlite" else content.replace(b"\r\n", b"\n")).hexdigest()


def freeze(at: str) -> list[str]:
    """Second and last freezing: rule, instructions and a copy of the data. Only once, and before the draw."""
    if INPUT in FROZEN.read_text(encoding="utf-8"):
        raise SystemExit("the rule is frozen already")
    snapshot().mkdir()
    for name, folder in INPUTS.items():
        shutil.copyfile(data_dir() / folder / name, snapshot() / name)
    names = [*RULE, INSTRUCTIONS.relative_to(REPO_ROOT).as_posix(), *(INPUT + n for n in INPUTS)]
    with FROZEN.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(f"# 2. after the tests and the regression, before the draw, {at}\n")
        fh.writelines(f"{digest(home() / n if n.startswith(INPUT) else REPO_ROOT / n)}  {n}\n" for n in names)
    return names


def changed(data: bool = True) -> list[str]:
    """Frozen files whose content is not the one that was published. ``data``: also those outside the repository."""
    out = []
    for line in FROZEN.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            expected, name = line.split(maxsplit=1)
            if name.startswith(INPUT) and not data:
                continue
            path = home() / name if name.startswith(INPUT) else REPO_ROOT / name
            if not path.is_file() or digest(path) != expected:
                out.append(name)
    return out


# --- Cases ---------------------------------------------------------------------------------------------------

def _csv(rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def _name(r: SourceRecord) -> str:
    """Up to three names, the Japanese one first, as anybody sees them in Wikidata."""
    names = [v for n in ("title_ja", "title_intl", "title_romaji", "title_alt") for v in r.values(n)]
    return " / ".join(list(dict.fromkeys(names))[:3]).replace("|", "¦") or "(no label)"


def _facts(q: str, data: Inputs) -> dict[str, str]:
    """Public facts of a record of Wikidata (CC0)."""
    r, extra = data.wikidata[q], data.extra.get(q, {})
    value = lambda n: v.value if (v := r.first(n)) else ""  # noqa: E731
    series = [f"{_name(data.wikidata[x['id']]).split(' / ')[0] if x['id'] in data.wikidata else ''} ({x['id']})"
              + (f", number {x['ordinal']}" if x["ordinal"] else "") for x in extra.get("series", [])]
    return {"names": _name(r), "start": value("start_date"), "end": value("end_date"), "episodes": value("episode_count"), "part_of": "; ".join(series)}


def _line(q: str, data: Inputs) -> str:
    f = _facts(q, data)
    return f"{q} | {f['names']} | start {f['start'] or '-'} | end {f['end'] or '-'} | episodes {f['episodes'] or '-'} | part of {f['part_of'] or '-'}"


def descriptor(mal: str, data: Inputs) -> dict[str, str]:
    """The season, in the words of anime-offline-database (ODbL). Nothing of Annict."""
    e = data.descriptors[mal]
    season = e.get("animeSeason", {})
    japanese = [s for s in e.get("synonyms", ()) if re.search(r"[ぁ-んァ-ヶ一-龠]", s)]
    others = [s for s in e.get("synonyms", ()) if s.isascii()]
    anilist = next((u for u in e["sources"] if "anilist.co" in u), "")
    when = " ".join(str(x) for x in (season.get("season") if season.get("season") != "UNDEFINED" else "", season.get("year") or "") if x)
    return {"title": e["title"], "other_titles": " / ".join([*japanese[:2], *others[:2]]), "type": e["type"], "premiere": when,
            "episodes": str(e.get("episodes") or ""), "myanimelist": f"https://myanimelist.net/anime/{mal}", "anilist": anilist}


def shown(sid: str, mal: str, data: Inputs, targets: rs.Targets, rng: random.Random) -> list[str]:
    """Always the same number of records in random order: what the system considered and the nearest others."""
    a, q = data.answers[sid], rs.profile(data.annict[sid])
    first = [x for x in (a.record, *a.candidates, a.work) if x]
    words = q.full | q.bases | {title_key(t) for t in (data.descriptors[mal]["title"], *data.descriptors[mal].get("synonyms", ())) if title_key(t)}
    near = {x for x in rs._candidates(q, targets)}
    if q.first is not None:
        near |= {x for m in range(q.first - 2, q.last + 3) for x in targets.by_month.get(m, ())}

    def score(x: str) -> tuple[float, str]:
        t = targets.items[x]
        likeness = max((fuzz.ratio(a, b) for a in words for b in t.full | t.family), default=0)
        return -(likeness - 2 * min(rs.gap(q, t) if rs.gap(q, t) is not None else 6, 12)), x

    out = list(dict.fromkeys(first))
    out += [x for x in sorted(near, key=score) if x not in out][:SHOWN]
    out = out[:SHOWN]
    rng.shuffle(out)
    return out


def forward_case(sid: str, mal: str, data: Inputs, targets: rs.Targets, rng: random.Random) -> tuple[dict, list[str]]:
    records = shown(sid, mal, data, targets, rng)
    return {**descriptor(mal, data), **{f"record_{n}": _line(records[n - 1], data) if n <= len(records) else "" for n in range(1, SHOWN + 1)}}, records


def reverse_case(q: str, data: Inputs) -> dict:
    return {"wikidata": f"https://www.wikidata.org/wiki/{q}", **_facts(q, data)}


# --- Draw ----------------------------------------------------------------------------------------------------

def draw(data: Inputs) -> list[dict]:
    """The sample and its key, in the order of the package. Controls come from the private file, never from the code."""
    rng = random.Random(SEED)
    frame, public = forward_frame(data), describable(data)
    rows = [{"frame": "forward", "stratum": name, "id": sid, "mal": public[sid], "control": ""}
            for name, ids in frame.items() for sid in rng.sample(ids, min(SAMPLE[name], len(ids)))]
    inverse = reverse_frame(data)
    rows += [{"frame": "reverse", "stratum": "reverse", "id": q, "mal": "", "control": ""} for q in rng.sample(inverse, min(REVERSE, len(inverse)))]
    controls = read_csv(home() / "private" / "controls.csv")
    if len(controls) != CONTROLS:
        raise SystemExit(f"{CONTROLS} controls are needed")
    rows += [{"frame": c["frame"], "stratum": "control", "id": c["id"], "mal": c["mal"], "control": c["expected"]} for c in controls]
    rng.shuffle(rows)
    rows.sort(key=lambda r: r["frame"])  # stable: random inside each frame
    count = Counter()
    for r in rows:
        count[r["frame"]] += 1
        r["case"] = f"{r['frame'][0].upper()}{count[r['frame']]:03}"
    return rows


def package(key: list[dict], data: Inputs, instructions: str) -> tuple[dict[str, str], list[dict]]:
    """Files of the package, and what each case showed."""
    targets, rng = rs.Targets(data.wikidata, data.extra, [rs.profile(r) for r in data.annict.values()]), random.Random(SEED + 1)
    files = {"INSTRUCTIONS.md": instructions.replace("\r\n", "\n"), "declaration.json": json.dumps(DECLARATION, indent=2) + "\n"}
    lists = []
    for frame, answer in (("forward", FORWARD_ANSWER), ("reverse", REVERSE_ANSWER)):
        cases = []
        for r in (r for r in key if r["frame"] == frame):
            if frame == "forward":
                case, records = forward_case(r["id"], r["mal"], data, targets, rng)
                lists.append({"case": r["case"], "records": " ".join(records)})
            else:
                case = reverse_case(r["id"], data)
            cases.append({"case": r["case"], **case})
        for n, start in enumerate(range(0, len(cases), BATCH), 1):
            part = cases[start:start + BATCH]
            files[f"cases/{frame}_{n:02}.csv"] = _csv(part)
            files[f"answers/{frame}_{n:02}.csv"] = _csv([{"case": c["case"], **dict.fromkeys(answer, "")} for c in part])
    return files, lists


def zip_bytes(files: dict[str, str]) -> bytes:
    """Same files, same bytes."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(f"{PACKAGE}/{name}", (2026, 12, 31, 0, 0, 0))
            info.create_system, info.external_attr = 3, 0o644 << 16
            z.writestr(info, files[name].encode("utf-8"))
    return out.getvalue()


def deliver(name: str, files: dict[str, str]) -> None:
    """The package as a zip and as loose files, for the services that do not accept a zip."""
    folder = root() / "deliver"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.zip").write_bytes(zip_bytes(files))
    for path, text in files.items():
        (folder / name / path).parent.mkdir(parents=True, exist_ok=True)
        (folder / name / path).write_text(text, encoding="utf-8", newline="\n")


def prepare(data: Inputs) -> dict[str, str]:
    """Draw and write the package. Refuses to work with a rule that is not the frozen one, or after any answer."""
    if bad := changed():
        raise SystemExit("frozen files have changed; nothing was drawn: " + ", ".join(bad))
    if INPUT not in FROZEN.read_text(encoding="utf-8"):
        raise SystemExit("freeze the rule before the draw")
    if any((root() / "returned").rglob("*.csv")):
        raise SystemExit("there are answers already: the sample can no longer change")
    key = draw(data)
    files, lists = package(key, data, INSTRUCTIONS.read_text(encoding="utf-8"))
    for folder in ("private", *(f"returned/{who}" for who in FIRST)):
        (root() / folder).mkdir(parents=True, exist_ok=True)
    deliver(PACKAGE, files)
    write_csv(root() / "private" / "key.csv", key)
    write_csv(root() / "private" / "shown.csv", lists)
    answers = [{"id": r["id"], "kind": a.kind, "record": a.record, "work": a.work, "candidates": " ".join(a.candidates),
                "groups": " ".join(a.groups), "origin": a.independence} for r in key if r["frame"] == "forward" for a in [data.answers[r["id"]]]]
    write_csv(root() / "private" / "system_answers.csv", answers)
    (root() / "private" / "frame.json").write_text(json.dumps(sizes(forward_frame(data)), indent=2) + "\n", encoding="utf-8")
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for folder in ("deliver", "private") for p in sorted((root() / folder).iterdir()) if p.is_file()}


# --- Answers ---------------------------------------------------------------------------------------------------

def load_answers(folder: Path) -> tuple[dict[str, dict], dict, list[str]]:
    rows, faults = {}, []
    for path in sorted(folder.glob("**/*.csv")):
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                r = {k: (v or "").strip() for k, v in r.items() if isinstance(k, str) and not isinstance(v, list)}
                case = r.get("case", "")
                if case in rows:
                    faults.append(f"{case}: answered twice")
                rows[case] = r
    path = next(iter(folder.glob("**/declaration.json")), None)
    return rows, json.loads(path.read_text(encoding="utf-8-sig")) if path else {}, faults


def qids(text: str) -> list[str]:
    return re.findall(r"Q[1-9][0-9]*", text)


def numbers(text: str) -> list[str]:
    """MyAnimeList ids, written alone or inside their address."""
    return re.findall(r"(?:anime/|(?<![\w/.]))([0-9]+)", text)


def format_faults(cases: Iterable[str], rows: dict[str, dict], declaration: dict) -> list[str]:
    """What the same auditor has to correct. No message tells an expected answer."""
    cases, out = set(cases), []
    for field, wanted in (("web_access", True), ("saw_previous_answers", False), ("saw_repository", False)):
        if declaration.get(field) is not wanted:
            out.append(f"declaration: {field} is not {str(wanted).lower()}")
    out += [f"{c}: not a case of this package" for c in sorted(set(rows) - cases)] + [f"{c}: no answer" for c in sorted(cases - set(rows))]
    for c in sorted(cases & set(rows)):
        r, forward = rows[c], c.startswith("F")
        columns = FORWARD_ANSWER if forward else REVERSE_ANSWER
        if missing := [k for k in columns if k not in r]:
            out.append(f"{c}: missing columns {', '.join(missing)}")
            continue
        answer = r["match" if forward else "exists"]
        if answer not in (MATCH if forward else EXISTS):
            out.append(f"{c}: unknown answer {answer!r}")
            continue
        cited = qids(r["record"]) if forward else numbers(r["mal_ids"])
        if answer in ("same", "spans", "yes") and (not cited or forward and len(cited) != 1):
            out.append(f"{c}: write the record that was found")
        if answer in ("none", "no") and cited:
            out.append(f"{c}: '{answer}' and a record contradict each other; use notes for related records")
        if answer != "?" and "http" not in r["evidence"]:
            out.append(f"{c}: evidence has no address")
        if answer == "?" and not r["notes"]:
            out.append(f"{c}: explain the doubt in notes")
        if r["confidence"] not in CONFIDENCE:
            out.append(f"{c}: confidence must be high, medium or low")
    return out


def fact_faults(rows: dict[str, dict], data: Inputs, live: dict[str, dict]) -> list[str]:
    """Do the cited records exist, and do they say what the auditor copied? ``live``: the same records in Wikidata today,
    because somebody may have edited them after our copy. Both versions are accepted."""
    out = []
    for c, r in sorted(rows.items()):
        if c.startswith("F") and r.get("match") in ("same", "spans"):
            q = qids(r["record"])[0]
            versions = [_facts(q, data)] if q in data.wikidata else []
            versions += [live[q]] if q in live else []
            if not versions:
                out.append(f"{c}: {q} does not exist in Wikidata")
                continue
            for name, text in (("start", r["record_start"]), ("episodes", r["record_episodes"])):
                size = 4 if name == "start" else None
                stated = {v[name][:size] for v in versions}
                if text and "" not in stated and text[:size] not in stated:
                    out.append(f"{c}: {name} of {q} is not {text}")
        elif c.startswith("R") and r.get("exists") == "yes":
            for mal in numbers(r["mal_ids"]):
                if mal not in data.descriptors:
                    out.append(f"{c}: MyAnimeList {mal} is not in the public list; confirm it")
                elif r["start"] and (y := data.descriptors[mal].get("animeSeason", {}).get("year")) and abs(int(r["start"][:4]) - y) > 1 \
                        and len(numbers(r["mal_ids"])) == 1:
                    out.append(f"{c}: MyAnimeList {mal} did not start in {r['start'][:4]}")
    return out


def controls_right(key: list[dict], rows: dict[str, dict]) -> int:
    good = 0
    for r in key:
        if r["control"]:
            kind, _, record = r["control"].partition(":")
            a = rows.get(r["case"], {})
            if r["frame"] == "forward":
                good += a.get("match") == kind and (not record or record in qids(a["record"] + " " + a["duplicates"]))
            else:
                good += a.get("exists") == "yes" and record in numbers(a["mal_ids"])
    return good


def live_records(cited: Iterable[str]) -> dict[str, dict]:
    """The cited records in Wikidata today. Only their ids are sent."""
    from ..http_client import HttpClient
    from ..providers import wikidata as wd
    from ..providers import wikidata_entities as api

    wanted, out = sorted(set(cited)), {}
    with HttpClient(home() / "cache", min_interval=0.65) as http:
        for batch in wd.batched(wanted, api.PER_REQUEST):
            # One invented id makes the service refuse the whole request for entities: ask first which ones exist.
            asked = http.fetch_json(api.API, params={"action": "query", "format": "json", "titles": "|".join(sorted(batch))}, valid=api.mediawiki_ok)
            real = [x["title"] for x in asked["query"]["pages"].values() if "missing" not in x and "invalid" not in x]
            for q, e in (api.fetch_entities(http, real) if real else {}).items():
                claims = e.get("claims") or {}
                first = lambda p: next((c["mainsnak"]["datavalue"]["value"] for c in claims.get(p, ()) if "datavalue" in c["mainsnak"]), None)  # noqa: E731
                start, episodes = first("P580") or first("P577"), first("P1113")
                out[q] = {"start": start["time"][1:11] if start else "", "episodes": episodes["amount"].lstrip("+") if episodes else ""}
    return out


def check(who: str, data: Inputs, online: bool = True) -> tuple[list[str], bool]:
    """Faults of one audit, and whether it has to be repeated in a new session."""
    key = read_csv(root() / "private" / "key.csv")
    if who == ARBITER:
        cases = {r["case"] for r in read_csv(root() / "private" / "arbiter_key.csv")}
    else:
        cases = {r["case"] for r in key}
    rows, declaration, faults = load_answers(root() / "returned" / who)
    faults += format_faults(cases, rows, declaration)
    if faults:
        return faults, False
    cited = {qids(r["record"])[0] for c, r in rows.items() if c.startswith("F") and r["match"] in ("same", "spans")}
    faults = fact_faults(rows, data, live_records(cited) if online and cited else {})
    if faults or who == ARBITER:
        return faults, False
    return [], controls_right(key, rows) < CONTROLS_NEEDED


# --- Agreement and arbitration -----------------------------------------------------------------------------------

Reading = tuple[str, frozenset[str]]


def reading(case: str, r: dict) -> Reading:
    """What an auditor said, without the words. The same season may have several records: they are written as duplicates."""
    if case.startswith("F"):
        found = r["match"] in ("same", "spans")
        return r["match"], frozenset(qids(r["record"] + " " + r["duplicates"])) if found else frozenset()
    return r["exists"], frozenset(numbers(r["mal_ids"])) if r["exists"] == "yes" else frozenset()


def agree(a: Reading, b: Reading) -> bool:
    return a[0] == b[0] and (a[1] == b[1] or bool(a[1] & b[1]))


def together(a: Reading, b: Reading) -> Reading:
    return a[0], a[1] | b[1]


def arbitration(first: dict[str, Reading], second: dict[str, Reading]) -> list[str]:
    """Disagreements and one agreed case in ten, in an order that does not tell them apart."""
    rng = random.Random(SEED + 2)
    apart = sorted(c for c in first if not agree(first[c], second[c]))
    agreed = sorted(set(first) - set(apart))
    chosen = apart + rng.sample(agreed, round(len(agreed) * RECHECKED))
    return sorted(chosen)


def _readings(who: str) -> dict[str, Reading]:
    rows, _, _ = load_answers(root() / "returned" / who)
    return {c: reading(c, r) for c, r in rows.items()}


def prepare_arbiter(data: Inputs) -> dict[str, int]:
    """Package for the third model. Only when the first two audits are valid; it says nothing about them."""
    for who in FIRST:
        faults, repeat = check(who, data)
        if faults or repeat:
            raise SystemExit(f"the audit of {who} is not valid yet: run the check first")
    cases = arbitration(*(_readings(who) for who in FIRST))
    delivered = {}
    with zipfile.ZipFile(root() / "deliver" / f"{PACKAGE}.zip") as z:
        for name in z.namelist():
            if "/cases/" in name:
                delivered |= {r["case"]: r for r in csv.DictReader(io.StringIO(z.read(name).decode("utf-8")))}
        instructions = z.read(f"{PACKAGE}/INSTRUCTIONS.md").decode("utf-8")
    files = {"INSTRUCTIONS.md": instructions, "declaration.json": json.dumps(DECLARATION, indent=2) + "\n"}
    for frame, answer in (("forward", FORWARD_ANSWER), ("reverse", REVERSE_ANSWER)):
        part = [delivered[c] for c in cases if c.startswith(frame[0].upper())]
        for n, start in enumerate(range(0, len(part), BATCH), 1):
            files[f"cases/{frame}_{n:02}.csv"] = _csv(part[start:start + BATCH])
            files[f"answers/{frame}_{n:02}.csv"] = _csv([{"case": c["case"], **dict.fromkeys(answer, "")} for c in part[start:start + BATCH]])
    (root() / "returned" / ARBITER).mkdir(parents=True, exist_ok=True)
    deliver(f"{PACKAGE}-gemini", files)
    write_csv(root() / "private" / "arbiter_key.csv", [{"case": c} for c in cases])
    return {"cases": len(cases), "batches": sum(name.startswith("cases/") for name in files)}


def settled(first: dict[str, Reading], second: dict[str, Reading], third: dict[str, Reading]) -> tuple[dict[str, Reading], dict[str, int]]:
    """The reference of each case. Where the third agrees with nobody, nobody knows."""
    out, count = {}, Counter(cases=len(first), agreed=0, rechecked=0, contradicted=0, solved_by_arbiter=0, undecidable=0)
    for c, a in first.items():
        b = second[c]
        if agree(a, b):
            out[c] = together(a, b)
            count["agreed"] += 1
            if c in third:
                count["rechecked"] += 1
                count["contradicted"] += not agree(out[c], third[c])
            continue
        if c not in third:
            raise SystemExit(f"{c}: the arbiter has not answered it")
        match = next((x for x in (a, b) if agree(x, third[c])), None)
        out[c] = together(match, third[c]) if match and match[0] != "?" else ("?", frozenset())
        count["solved_by_arbiter" if out[c][0] != "?" else "undecidable"] += 1
    return out, dict(count)


# --- Scores ------------------------------------------------------------------------------------------------------

def forward_outcome(row: dict, answer: dict, truth: Reading, known: set[str]) -> Case:
    kind, records = truth
    candidates = frozenset(answer["candidates"].split())
    mine = next((x for x in (answer["record"], *sorted(candidates)) if x in records), min(records, default=""))
    return Case(row["stratum"], answer["kind"], answer["record"], candidates, kind, mine, bool(records & known))


def reverse_outcome(q: str, truth: Reading, data: Inputs) -> str:
    """From the season that the auditors found in MyAnimeList to our records of it, and to what we said of them."""
    kind, value = truth
    if kind == "?":
        return estimate.UNKNOWN
    if kind == "no":
        return estimate.NO_TWIN
    ours = [sid for sid, r in data.annict.items() if value & set(mal_ids(r))]
    if not ours:  # Annict may hold the season without its id
        titles = {title_key(t) for m in value if (e := data.descriptors.get(m)) for t in (e["title"], *e.get("synonyms", ()))}
        years = {e.get("animeSeason", {}).get("year") for m in value if (e := data.descriptors.get(m))}
        alike = [s for s, r in data.annict.items() if not mal_ids(r) and year(r) in years and any(title_key(t) in titles for t in r.values("title_ja"))]
        return estimate.UNKNOWN if alike else estimate.NO_TWIN
    answers = [data.answers[s] for s in ours]
    if any(a.kind in (LINK, SPANS) and a.record == q for a in answers):
        return estimate.LINKED
    if any(a.kind == DOUBT and q in a.candidates for a in answers):
        return estimate.FLAGGED
    return estimate.LINKED_ELSEWHERE if any(a.record for a in answers) else estimate.SILENT


def score(data: Inputs, others: dict[str, bool]) -> dict:
    """Metrics and verdict. ``others``: M6 and M7, which need no audit."""
    if bad := changed():
        raise SystemExit("frozen files have changed after the draw: the sample is no longer valid: " + ", ".join(bad))
    for who in (*FIRST, ARBITER):
        faults, repeat = check(who, data)
        if faults or repeat:
            raise SystemExit(f"the audit of {who} is not valid: nothing has been measured")
    key = {r["case"]: r for r in read_csv(root() / "private" / "key.csv")}
    system = {r["id"]: r for r in read_csv(root() / "private" / "system_answers.csv")}
    frame = json.loads((root() / "private" / "frame.json").read_text(encoding="utf-8"))
    truth, agreement = settled(*(_readings(who) for who in (*FIRST, ARBITER)))
    known = set(data.wikidata)
    cases = [forward_outcome(r, system[r["id"]], truth[c], known) for c, r in key.items() if r["frame"] == "forward" and not r["control"]]
    reverse = [reverse_outcome(r["id"], truth[c], data) for c, r in key.items() if r["frame"] == "reverse" and not r["control"]]
    worst = [*estimate.forward_gates(cases, frame), *estimate.reverse_gates(reverse)]
    best = [*estimate.forward_gates(cases, frame, as_wrong=False), *estimate.reverse_gates(reverse, as_wrong=False)]
    result = estimate.verdict(worst, best, others)
    shared = agreement["contradicted"] / agreement["rechecked"] if agreement["rechecked"] else 1.0
    if shared > SHARED_ERRORS and result == estimate.APPROVED:
        result = estimate.INCONCLUSIVE
    outcomes = defaultdict(Counter)
    for c in cases:
        outcomes[c.stratum][estimate.outcome(c)] += 1
    outcomes["reverse"].update(reverse)
    return {"verdict": result, "agreement": agreement, "shared_errors": round(shared, 4), "worst": worst, "best": best,
            "without_weights": {"M1": estimate.naive_share([c for c in cases if STRATA[c.stratum] == "links"], {estimate.RIGHT}),
                                "M2": estimate.naive_share([c for c in cases if STRATA[c.stratum] == "absences"], {estimate.TRULY_ABSENT, estimate.OUTSIDE})},
            "outcomes": [{"stratum": s, "outcome": o, "seasons": n} for s, k in sorted(outcomes.items()) for o, n in sorted(k.items())]}
