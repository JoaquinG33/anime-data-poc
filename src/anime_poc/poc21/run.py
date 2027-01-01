"""Actions of the command ``poc21``. Tables with counts go to results/poc2_1; the rest stays outside the repository."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import datetime

from ..config import data_dir
from ..report import read_csv, write_csv
from . import enrich as en
from . import evaluate as ev
from . import packet

PUBLISHED = packet.FROZEN.parent


def enrich() -> dict:
    """Repeat the reading of names and relations over the cached answers of the last complete copy."""
    return en.collect(data_dir() / "poc2" / "transition" / "cache" / "api-1", ev.home() / "wikidata_extra.json")


def _frames() -> list[tuple[str, list[dict]]]:
    data = ev.Inputs()
    size = ev.sizes(ev.forward_frame(data))
    return [("frames", ev.frame_table(data)), ("planted_errors", ev.planted(size, packet.SAMPLE))]


def _regression() -> list[tuple[str, list[dict]]]:
    outcomes, moves, changes = ev.regression(ev.Inputs())
    write_csv(ev.home() / "private" / "reclassifications.csv", changes)  # by season: never published
    count: dict[tuple[str, str, str], int] = {}
    for c in changes:
        k = (c["old"].split("/")[0], c["new"].split("/")[0], c["reason"])
        count[k] = count.get(k, 0) + 1
    return [("regression_outcomes", outcomes), ("regression_movements", moves),
            ("reclassifications", [{"old": a, "new": b, "reason": why, "seasons": n} for (a, b, why), n in sorted(count.items())])]


def _suspected() -> list[tuple[str, list[dict]]]:
    rows = ev.suspected(ev.Inputs())
    write_csv(ev.home() / "private" / "suspected_duplicates.csv", rows)
    return [("suspected_duplicates", ev.suspected_table(rows))]


def _do(job) -> list[tuple[str, list[dict]]]:
    return job()


def evaluate() -> dict:
    """Everything that needs no audit. Three independent parts, each in its own process."""
    out = {}
    with ProcessPoolExecutor(3) as pool:
        for tables in pool.map(_do, (_frames, _regression, _suspected)):
            for name, rows in tables:
                write_csv(PUBLISHED / f"{name}.csv", rows)
                out[name] = len(rows)
    return {"rows": out, **gates_without_audit()}


def gates_without_audit() -> dict[str, bool]:
    """M6 with the labels that follow the criteria, and M7."""
    moves = read_csv(PUBLISHED / "regression_movements.csv")
    worse = [r for r in moves if r["movement"] in ("right_to_wrong", "not_wrong_to_wrong") and r["labels"] != "after_the_audit"
             and not (r["sample"] == "120_audited" and r["labels"] == "published")]
    return {"M6": bool(worse) and all(r["cases"] == "0" for r in worse),
            "M7": all(r["detected"] == "True" for r in read_csv(PUBLISHED / "planted_errors.csv"))}


def freeze() -> dict:
    return {"frozen": packet.freeze(datetime.now().isoformat(timespec="seconds"))}


def prepare() -> dict:
    return packet.prepare(ev.Inputs())


def check(who: str) -> dict:
    faults, repeat = packet.check(who, ev.Inputs())
    state = "to_correct" if faults else "repeat_in_a_new_session" if repeat else "valid"
    return {"auditor": who, "state": state, "faults": faults}


def arbiter() -> dict:
    return packet.prepare_arbiter(ev.Inputs())


def score() -> dict:
    found = packet.score(ev.Inputs(), gates_without_audit())
    gates = [{"reading": name, **asdict(g)} for name in ("worst", "best") for g in found[name]]
    write_csv(PUBLISHED / "audit_gates.csv", gates)
    write_csv(PUBLISHED / "audit_outcomes.csv", found["outcomes"])
    summary = {k: found[k] for k in ("verdict", "agreement", "shared_errors", "without_weights")} | gates_without_audit()
    write_csv(PUBLISHED / "audit_summary.csv", [{"name": k, "value": v} for k, v in summary.items()])
    return summary | {"gates": gates}


ACTIONS = {"enrich": enrich, "evaluate": evaluate, "freeze": freeze, "packet": prepare, "check": check, "arbiter": arbiter, "score": score}
