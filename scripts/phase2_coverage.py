"""What the local catalogue has and what it lacks: python scripts/phase2_coverage.py [an earlier catalog.sqlite to compare]

Two different questions, never added up. "inside": of the works that are here, how many have each fact. "television": of the broadcasts
of PoC 2 (results/poc2/season_table.csv, only identifiers), how many can be opened here as their own season. Counts only.
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from anime_poc.normalize import has_japanese
from anime_project import audit, release

OUT = Path("results/phase2/coverage.json")
TABLE = Path("results/poc2/season_table.csv")


def period(date: str | None) -> str:
    return "undated" if not date else "-1999" if date < "2000" else "2000-2019" if date < "2020" else "2020-"


def inside(path: Path) -> dict:
    groups: dict[tuple, Counter] = defaultdict(Counter)
    with closing(audit.read_only(path)) as db:
        names = defaultdict(set)
        for f in db.execute("SELECT entity_id,name,lang FROM fact WHERE name LIKE 'title_%'"):
            names[f["entity_id"]].add((f["lang"] or "").split("-")[0])
        linked = {
            r[0]
            for r in db.execute("SELECT entity_id FROM fact WHERE qualifier IN ('follows','followed_by')")
        }
        for e in db.execute("SELECT * FROM entry"):
            for key in ((e["kind"], "all"), (e["kind"], period(e["premiere"]))):
                c = groups[key]
                c["works"] += 1
                c["day"] += len(e["premiere"] or "") == 10
                c["month or year only"] += 0 < len(e["premiere"] or "") < 10
                c["episodes"] += bool(e["episodes"])
                c["studio"] += bool(e["studio"])
                c["sequel or prequel"] += e["id"] in linked
                # In Japanese writing, not only marked as Japanese. The main title may be the Japanese one.
                c["title ja"] += bool(e["japanese"]) or has_japanese(e["title"])
                for language in ("en", "es"):
                    c["title " + language] += language in names[e["id"]]
        later = db.execute("SELECT count(*) FROM entry WHERE ordinal>1").fetchone()[0]
        split = db.execute("SELECT count(DISTINCT parent) FROM entry WHERE parent IS NOT NULL").fetchone()[0]
        fingerprint = db.execute("SELECT fingerprint FROM edition").fetchone()[0]
    kinds: dict[str, dict] = defaultdict(dict)
    for (kind, when), c in sorted(groups.items()):
        kinds[kind][when] = dict(c)
    return {"fingerprint": fingerprint, "later_seasons": later, "series_with_seasons": split, "kinds": kinds}


def television(path: Path) -> dict:
    """Class A: PoC 2 found the record of the broadcast. B: only its series. C: nothing. The audit of PoC 2 corrected B, not A."""
    with closing(audit.read_only(path)) as db:
        here = {r["source_id"]: r["kind"] for r in db.execute("SELECT source_id,kind FROM entry")}
        children = {r[0] for r in db.execute("SELECT p.source_id FROM entry c JOIN entry p ON p.id=c.parent")}
    result: dict[str, dict] = {}
    for when, low, high in (("2003-2019", 0, 2019), ("2020-2026", 2020, 2026)):
        for later in ("0", "1"):
            counts = Counter()
            for row in csv.DictReader(TABLE.open(encoding="utf-8")):
                if not low <= int(row["year"] or 0) <= high or (row["sequel"] or "0") != later:
                    continue
                sid, name = row["source_id"], row["class"]
                if name == "C_unknown":
                    state = "nothing found in PoC 2"
                elif row["provider"] != "wikidata":
                    state = "only in a source that is not used here"
                elif sid not in here:
                    state = "record hidden here"
                elif name == "B_series_only":
                    state = "only the series"
                elif here[sid] == "season":
                    state = "own season"
                else:
                    state = "work with seasons" if sid in children else "own work"
                counts[state] += 1
            result[f"{when} {'later seasons' if later == '1' else 'first broadcasts'}"] = {
                "broadcasts": counts.total(),
                **dict(counts.most_common()),
            }
    return result


def main() -> None:
    path = release.active(release.home()) / "catalog.sqlite"
    result = {"inside": inside(path), "television": television(path)}
    if len(sys.argv) > 1:
        earlier = Path(sys.argv[1])
        before = inside(earlier)
        result["earlier"] = {
            "fingerprint": before["fingerprint"],
            "later_seasons": before["later_seasons"],
            "series_with_seasons": before["series_with_seasons"],
            "works": {k: v["all"]["works"] for k, v in before["kinds"].items()},
            "television": television(earlier),
        }
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
