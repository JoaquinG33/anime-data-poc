"""Recurrent inventory of the catalogue: what is wrong, what looks odd and what deserves a human look.

Three levels, never mixed: ``error`` is a broken rule of our own and stops a publication, ``warning`` is a contradiction
inside the source and ``candidate`` is only a reason to look. Findings carry ids and numbers, no titles, so that the files can
be kept in the repository. Same catalogue, same bytes: everything is sorted and nothing depends on the clock.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from collections import Counter, defaultdict
from collections.abc import Iterator
from contextlib import closing
from dataclasses import astuple, dataclass
from pathlib import Path

from anime_poc.normalize import date_gap_days, title_key
from anime_poc.poc21 import names

from . import audit
from .placement import SHORT, earlier

ERROR, WARNING, CANDIDATE = "error", "warning", "candidate"
LONG_RUN = 10  # years on air without any season in the catalogue

# code -> (level, effect on the viewer, can a rule settle it?, explanation)
CODES = {
    "episode_count": (WARNING, "medium", "no", "La ficha declara varios totales de episodios"),
    "season_count": (WARNING, "low", "no", "La ficha declara varios totales de temporadas"),
    "season_before_start": (
        WARNING,
        "medium",
        "no",
        "Una temporada empieza antes que su serie, por más de una semana",
    ),
    "season_after_end": (
        WARNING,
        "low",
        "no",
        "Una temporada es posterior al final de su serie, sin explicación",
    ),
    "season_order": (WARNING, "high", "no", "Las fechas contradicen el orden de las temporadas"),
    "season_episode_sum": (
        WARNING,
        "low",
        "no",
        "Las temporadas suman más episodios que la serie, sin explicación",
    ),
    "same_title_date": (WARNING, "high", "no", "Dos fichas con un título, el formato y el estreno iguales"),
    "number_against_title": (WARNING, "high", "no", "El número declarado no es el que dice el título"),
    "relation_cycle": (WARNING, "low", "no", "Dos fichas dicen ser cada una la continuación de la otra"),
    "sequel_before": (WARNING, "low", "no", "La continuación se estrenó antes que la obra a la que sigue"),
    "fast_broadcast": (WARNING, "low", "partial", "Más de un episodio por día entre el estreno y el final"),
    "series_end_outdated": (CANDIDATE, "low", "yes", "El final de la serie es el de una temporada anterior"),
    "series_episodes_outdated": (
        CANDIDATE,
        "low",
        "yes",
        "El total de la serie es el de sus primeras temporadas",
    ),
    "ordinal_over_total": (CANDIDATE, "low", "yes", "Hay más temporadas que las que declara la serie"),
    "twin_season": (CANDIDATE, "low", "yes", "Otra ficha de la fuente describe la misma temporada"),
    "ordinal_from_title": (CANDIDATE, "medium", "yes", "El número de temporada se leyó del título"),
    "series_from_title": (CANDIDATE, "medium", "yes", "La serie se leyó del título"),
    "numbering_gap": (CANDIDATE, "high", "no", "Faltan temporadas intermedias"),
    "fewer_than_declared": (
        CANDIDATE,
        "medium",
        "no",
        "La serie declara más temporadas que las identificadas",
    ),
    "sequel_as_work": (
        CANDIDATE,
        "medium",
        "no",
        "El título parece una temporada de otra serie, pero es una obra aparte",
    ),
    "same_title_other_kind": (CANDIDATE, "medium", "no", "Un título y el estreno iguales, con otro formato"),
    "same_title_undated": (
        CANDIDATE,
        "medium",
        "no",
        "Un título principal y el formato iguales, sin fecha para distinguirlas",
    ),
    "long_run_without_seasons": (
        CANDIDATE,
        "low",
        "no",
        "Muchos años en emisión y ninguna temporada identificada",
    ),
    "relation_out_of_reach": (CANDIDATE, "low", "no", "La obra anterior o siguiente no está en la copia"),
}
HIDDEN = {
    "duplicate_ordinal": ("high", "Varias fichas para un mismo número de temporada"),
    "duplicate_season": ("low", "Ficha repetida de una temporada que sí se muestra"),
    "hybrid": ("high", "La ficha mezcla el anime con su franquicia o su origen"),
    "missing_format": ("medium", "Sin formato"),
    "missing_parent": ("medium", "Temporada sin serie"),
    "missing_title": ("low", "Sin título en ningún idioma"),
    "multiple_parents": ("medium", "Temporada con varias series"),
    "out_of_scope": ("none", "Franquicia o colección: no es una obra"),
    "reversed_dates": ("medium", "Final anterior al estreno"),
    "unavailable_parent": ("medium", "La serie no está en la copia o no admite temporadas"),
    "uncertain_ordinal": ("high", "Temporada sin un número fiable"),
}


@dataclass(frozen=True, slots=True, order=True)
class Finding:
    level: str
    code: str
    source_id: str
    other: str = ""
    detail: str = ""


def _finding(code: str, source_id: str, other: str = "", detail: object = "") -> Finding:
    return Finding(CODES[code][0], code, source_id, other, str(detail))


class _Catalogue:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.entries = {r["source_id"]: r for r in db.execute("SELECT * FROM entry ORDER BY source_id")}
        self.by_id = {r["id"]: sid for sid, r in self.entries.items()}
        self.review = dict(db.execute("SELECT source_id,reason FROM review ORDER BY source_id"))
        self.titles: dict[str, list[str]] = defaultdict(list)
        self.links: dict[str, set[tuple[str, str]]] = defaultdict(set)
        for f in db.execute(
            """SELECT source_id,name,value,qualifier FROM fact WHERE name LIKE 'title_%'
               OR (name='relation' AND qualifier IN ('follows','followed_by')) ORDER BY source_id,name,value"""
        ):
            if f["name"] == "relation":
                self.links[f["source_id"]].add((f["qualifier"], f["value"]))
            else:
                self.titles[f["source_id"]].append(f["value"])
        self.seasons: dict[str, list[sqlite3.Row]] = defaultdict(list)
        for r in self.entries.values():
            if r["parent"]:
                self.seasons[self.by_id[r["parent"]]].append(r)
        self.cautions = db.execute(
            "SELECT e.source_id,c.reason,c.detail FROM caution c JOIN entry e USING(id) ORDER BY 1,2"
        ).fetchall()
        self.twins = defaultdict(list)
        for r in db.execute(
            "SELECT e.source_id,t.source_id AS other FROM twin t JOIN entry e USING(id) ORDER BY 1,2"
        ):
            self.twins[r["source_id"]].append(r["other"])


def _cautions(c: _Catalogue) -> Iterator[Finding]:
    for r in c.cautions:
        if r["reason"] in {"same_title_date", "twin_season"}:
            for other in c.twins[r["source_id"]]:
                hidden = other in c.review
                if hidden == (r["reason"] == "twin_season") and (hidden or r["source_id"] < other):
                    yield _finding(r["reason"], r["source_id"], other)
        else:
            yield _finding(r["reason"], r["source_id"], detail=r["detail"])


def _numbering(c: _Catalogue) -> Iterator[Finding]:
    for series, seasons in sorted(c.seasons.items()):
        have = {s["ordinal"] for s in seasons}
        if missing := sorted(set(range(1, max(have))) - have):
            yield _finding("numbering_gap", series, detail=" ".join(map(str, missing)))
        declared = c.entries[series]["declared_seasons"]
        if declared and declared > max(have):
            yield _finding("fewer_than_declared", series, detail=f"{len(have)}<{declared}")
        for s in seasons:
            read = {n.season for t in c.titles[s["source_id"]] if (n := names.parse(t)).season and not n.half}
            if read and s["ordinal"] not in read:
                yield _finding(
                    "number_against_title",
                    s["source_id"],
                    series,
                    f"{s['ordinal']}!={'/'.join(map(str, sorted(read)))}",
                )


def _relations(c: _Catalogue) -> Iterator[Finding]:
    for sid, links in sorted(c.links.items()):
        after = {t for kind, t in links if kind == "follows"}
        before = {t for kind, t in links if kind == "followed_by"}
        for other in sorted(after & before):
            if sid < other or sid not in {t for _, t in c.links.get(other, ())}:
                yield _finding("relation_cycle", sid, other)
        for other in sorted(after ^ before):
            if other not in c.entries:
                yield _finding("relation_out_of_reach", sid, other, c.review.get(other, "absent"))
                continue
            first, second = (other, sid) if other in after else (sid, other)
            a, b = c.entries[first]["premiere"], c.entries[second]["premiere"]
            if a and b and earlier(b, a):
                yield _finding("sequel_before", second, first, f"{b}<{a}")


def _dates(c: _Catalogue) -> Iterator[Finding]:
    for sid, e in c.entries.items():
        start, end = e["premiere"], e["ending"]
        if start and end and e["episodes"] and len(start) == len(end) == 10:
            days = date_gap_days(start, end) + 1
            if e["kind"] in {"tv", "season"} and e["episodes"] > days:
                yield _finding("fast_broadcast", sid, detail=f"{e['episodes']}/{days}")
        if (
            e["kind"] == "tv"
            and start
            and end
            and sid not in c.seasons
            and int(end[:4]) - int(start[:4]) >= LONG_RUN
        ):
            yield _finding("long_run_without_seasons", sid, detail=f"{start[:4]}-{end[:4]}")


def _namesakes(c: _Catalogue) -> Iterator[Finding]:
    same_day, same_name = defaultdict(set), defaultdict(set)
    works = defaultdict(set)
    for sid, e in c.entries.items():
        for key in {title_key(t) for t in c.titles[sid]} - {""}:
            if e["premiere"] and len(e["premiere"]) == 10:
                same_day[key, e["premiere"]].add(sid)
            if e["kind"] in {"tv", "ona", "ova"}:
                works[key].add(sid)
        if e["sort_title"] and not e["parent"]:
            same_name[e["kind"], e["sort_title"]].add(sid)
    pairs = {(a, b) for ids in same_day.values() for a in ids for b in ids if a < b}
    for a, b in sorted(pairs):
        x, y = c.entries[a], c.entries[b]
        family = {x["parent"], y["parent"]} & {x["id"], y["id"]} or x["parent"] and x["parent"] == y["parent"]
        if x["kind"] != y["kind"] and not family:
            yield _finding("same_title_other_kind", a, b, f"{x['kind']}/{y['kind']}")
    for ids in same_name.values():
        for a in sorted(ids):
            for b in sorted(ids):
                if a < b and not (c.entries[a]["premiere"] and c.entries[b]["premiere"]):
                    yield _finding("same_title_undated", a, b)
    for sid, e in c.entries.items():
        if e["kind"] != "tv":
            continue
        found = {}
        for n in map(names.parse, c.titles[sid]):
            if n.season and n.season > 1 and len(n.base) >= SHORT:
                found |= dict.fromkeys(works.get(n.base, set()) - {sid}, n.season)
        for other, number in sorted(found.items()):
            yield _finding("sequel_as_work", sid, other, number)


def findings(db: sqlite3.Connection) -> list[Finding]:
    """Everything except what hides a record, which has one reason per record in ``review``."""
    c = _Catalogue(db)
    found = [Finding(ERROR, code, "", detail=str(n)) for code, n in audit.violations(db).items()]
    for check in (_cautions, _numbering, _relations, _dates, _namesakes):
        found += check(c)
    return sorted(found)


def summary(db: sqlite3.Connection, found: list[Finding]) -> dict:
    counts = Counter((f.level, f.code) for f in found)
    hidden = dict(db.execute("SELECT reason,count(*) FROM review GROUP BY reason ORDER BY reason"))
    return {
        "fingerprint": db.execute("SELECT fingerprint FROM edition").fetchone()[0],
        "levels": {
            level: sum(n for (x, _), n in counts.items() if x == level)
            for level in (ERROR, WARNING, CANDIDATE)
        },
        "findings": [
            {"level": level, "code": code, "count": n}
            | (dict(zip(("effect", "automatic"), CODES[code][1:3], strict=True)) if code in CODES else {})
            for (level, code), n in sorted(counts.items())
        ],
        "hidden": [{"reason": r, "count": n, "effect": HIDDEN[r][0]} for r, n in hidden.items()],
    }


def report(result: dict) -> str:
    """The same summary for a person."""
    names_of = {ERROR: "Errores", WARNING: "Avisos", CANDIDATE: "Candidatos a revisión"}
    effects = {"high": "alto", "medium": "medio", "low": "bajo", "none": "ninguno"}
    auto = {"yes": "sí", "no": "no", "partial": "en parte"}
    lines = [
        "# Inventario del catálogo",
        "",
        f"Copia `{result['fingerprint'][:12]}`. Generado por `audit --details`.",
        "",
    ]
    for level, title in names_of.items():
        rows = [f for f in result["findings"] if f["level"] == level]
        lines += [f"## {title}: {result['levels'][level]}", ""]
        if not rows:
            lines += ["Ninguno.", ""]
            continue
        lines += [
            "| Código | Casos | Impacto | Lo resuelve una regla | Qué ocurre |",
            "|---|---:|---|---|---|",
        ]
        for f in sorted(rows, key=lambda f: (-f["count"], f["code"])):
            _, effect, automatic, text = CODES.get(f["code"], (None, "high", "no", "Regla propia incumplida"))
            lines.append(f"| `{f['code']}` | {f['count']} | {effects[effect]} | {auto[automatic]} | {text} |")
        lines.append("")
    lines += [f"## Fichas ocultas: {sum(h['count'] for h in result['hidden'])}", ""]
    lines += ["| Motivo | Fichas | Impacto | Qué ocurre |", "|---|---:|---|---|"]
    for h in sorted(result["hidden"], key=lambda h: (-h["count"], h["reason"])):
        lines.append(
            f"| `{h['reason']}` | {h['count']} | {effects[h['effect']]} | {HIDDEN[h['reason']][1]} |"
        )
    return "\n".join(lines) + "\n"


def write(catalog: Path, folder: Path) -> dict:
    """``findings.csv`` and ``hidden.csv`` for programs, ``summary.json`` for both and ``report.md`` for people."""
    with closing(audit.read_only(catalog)) as db:
        audit.edition_info(db)
        found = findings(db)
        result = summary(db, found)
        hidden = [tuple(r) for r in db.execute("SELECT source_id,reason FROM review ORDER BY source_id")]
    folder.mkdir(parents=True, exist_ok=True)
    _csv(folder / "findings.csv", ("level", "code", "source_id", "other", "detail"), map(astuple, found))
    _csv(folder / "hidden.csv", ("source_id", "reason"), hidden)
    (folder / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    (folder / "report.md").write_text(report(result), encoding="utf-8", newline="\n")
    return result


def _csv(path: Path, header: tuple, rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def changes(before: Path, after: Path) -> dict:
    """What a new copy does to the one in use, before or after switching. Counts, and ids for what moves."""
    query = "SELECT source_id,kind,parent,ordinal,title,premiere,ending,episodes FROM entry"
    with closing(audit.read_only(before)) as a, closing(audit.read_only(after)) as b:
        old = {r["source_id"]: tuple(r)[1:] for r in a.execute(query)}
        new = {r["source_id"]: tuple(r)[1:] for r in b.execute(query)}
        reasons = [dict(db.execute("SELECT source_id,reason FROM review")) for db in (a, b)]
    both = old.keys() & new.keys()
    gone, added = sorted(old.keys() - new.keys()), sorted(new.keys() - old.keys())
    fields = ("title", "premiere", "ending", "episodes")
    return {
        "added": len(added),
        "recovered": dict(sorted(Counter(reasons[0][s] for s in added if s in reasons[0]).items())),
        "removed": [{"source_id": s, "reason": reasons[1].get(s, "absent")} for s in gone],
        "moved": sorted(s for s in both if old[s][:3] != new[s][:3]),
        "edited": {f: sum(old[s][i] != new[s][i] for s in both) for i, f in enumerate(fields, 3)},
    }
