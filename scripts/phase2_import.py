"""How much of a MyAnimeList export would find its entry here? Counts only: no title or identifier is printed or saved.

python scripts/phase2_import.py anime-offline-database-minified.json

anime-offline-database (ODbL) is used only to measure. Each of its works with a MyAnimeList identifier becomes one record with the
fields of a real export: identifier, title, format and number of episodes. Nobody tuned the matcher with this result.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path
from time import perf_counter

from anime_project import audit, release
from anime_project.transfer.formats import Item
from anime_project.transfer.matching import Matcher

OUT = Path("results/phase2/import_coverage.json")
KINDS = {"TV": "tv", "MOVIE": "movie", "OVA": "ova", "ONA": "ona", "SPECIAL": "special"}
MATCHED = {"id_and_title", "id_and_episodes", "title_and_episodes"}


def works(path: Path):
    for row in json.loads(path.read_text(encoding="utf-8"))["data"]:
        ids = {m[1] for s in row["sources"] if (m := re.fullmatch(r"https://myanimelist\.net/anime/(\d+)", s))}
        if len(ids) == 1:
            year = row.get("animeSeason", {}).get("year")
            yield year, Item(ids.pop(), row["title"], KINDS.get(row["type"], ""), row["episodes"] or None)


def period(year: int | None) -> str:
    return "unknown" if not year else "2020-" if year >= 2020 else "2000-2019" if year >= 2000 else "-1999"


def table(rows) -> dict:
    groups: dict[str, Counter] = {}
    for group, reason in rows:
        groups.setdefault(group, Counter())[reason] += 1
    return {
        g: {"works": c.total(), "matched": (n := sum(c[r] for r in MATCHED)), "share": round(n / c.total(), 3),
            "reasons": dict(c.most_common())}
        for g, c in sorted(groups.items())
    }  # fmt: skip


def main() -> None:
    catalogue = release.active(release.home()) / "catalog.sqlite"
    data = list(works(Path(sys.argv[1])))
    items = [i for _, i in data]
    with closing(audit.read_only(catalogue)) as db:
        known = Matcher(db, "myanimelist")
        start = perf_counter()
        found = known.find_all(items)
        seconds = perf_counter() - start
        # The same works as if their identifier were not in the catalogue. Where both ways answer, do they agree?
        blind = Matcher(db, "nothing").find_all(items)
        fingerprint = db.execute("SELECT fingerprint FROM edition").fetchone()[0]
    both = Counter()
    for a, b in zip(found, blind, strict=True):
        if b.entry_id:
            own = a.entry_id if a.reason in ("id_and_title", "id_and_episodes") else None
            both["agree" if own == b.entry_id else "disagree" if own else "no identifier to compare"] += 1
    # The matcher never looks at the year, so the year can tell where it is wrong.
    years = {r: Counter() for r in sorted(MATCHED)}
    for (year, _), m in zip(data, found, strict=True):
        if m.entry_id and year and (premiere := known.entries[m.entry_id]["premiere"]):
            gap = abs(year - int(premiere[:4]))
            years[m.reason]["same" if gap == 0 else "one apart" if gap == 1 else "more"] += 1
    result = {
        "catalogue": fingerprint,
        "seconds": round(seconds, 2),
        "all": table(("all", m.reason) for m in found)["all"],
        "by_kind": table((i.kind or "unknown", m.reason) for i, m in zip(items, found, strict=True)),
        "by_period": table((period(y), m.reason) for (y, _), m in zip(data, found, strict=True)),
        "tv_by_period": table(
            (period(y), m.reason) for (y, i), m in zip(data, found, strict=True) if i.kind == "tv"
        ),
        "title_and_episodes_against_identifier": dict(both),
        "year_of_the_matched": {r: dict(c) for r, c in years.items()},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
