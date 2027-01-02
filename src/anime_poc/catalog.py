"""Derived catalogue: clusters of source records plus every fact with its origin.

The catalogue is disposable. It is rebuilt in seconds from the provider databases, for any subset
of providers, and always records which licences its content depends on.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from itertools import combinations
from pathlib import Path

from .licensing import LICENSES
from .matching import AUTO, SAME, Link, PairMatcher, build_candidate
from .models import BROADCAST, TITLE_ATTRIBUTES, SourceRecord
from .normalize import date_gap_days, title_key

# Order used to choose the displayed value. Unknown providers go last.
DEFAULT_PRIORITY = ("wikidata", "madb", "annict", "tvmaze")
PRIORITY: dict[str, tuple[str, ...]] = {
    "title_ja": ("madb", "wikidata", "tvmaze"),
    "start_date": ("madb", "wikidata", "tvmaze"),
    "end_date": ("madb", "wikidata", "tvmaze"),
    "status": ("tvmaze",),
    "synopsis": ("tvmaze",),
}
SINGLE_VALUE = {"start_date", "end_date", "format", "episode_count", "season_count", "status"}
DATE_CONFLICT_DAYS = 31

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE license (license_id TEXT PRIMARY KEY, name TEXT, url TEXT, share_alike INTEGER, attribution TEXT);
CREATE TABLE entity (entity_id TEXT PRIMARY KEY, level TEXT NOT NULL, format TEXT NOT NULL,
    title TEXT, start_date TEXT);
CREATE TABLE member (entity_id TEXT NOT NULL REFERENCES entity, provider TEXT NOT NULL,
    source_id TEXT NOT NULL, url TEXT NOT NULL, PRIMARY KEY (provider, source_id));
CREATE TABLE link (provider_a TEXT, id_a TEXT, provider_b TEXT, id_b TEXT, relation TEXT,
    status TEXT, confidence REAL, method TEXT, reasons TEXT);
CREATE TABLE fact (entity_id TEXT NOT NULL REFERENCES entity, name TEXT NOT NULL, value TEXT NOT NULL,
    lang TEXT, qualifier TEXT, provider TEXT NOT NULL, source_id TEXT NOT NULL,
    source_field TEXT NOT NULL, derived INTEGER NOT NULL, license_id TEXT NOT NULL REFERENCES license,
    selected INTEGER NOT NULL);
CREATE TABLE conflict (entity_id TEXT NOT NULL REFERENCES entity, name TEXT NOT NULL, detail TEXT NOT NULL);
CREATE INDEX member_entity ON member(entity_id);
CREATE INDEX fact_entity ON fact(entity_id, name);
CREATE INDEX fact_value ON fact(name, value);
CREATE TABLE title_index (key TEXT NOT NULL, entity_id TEXT NOT NULL);
CREATE INDEX title_index_key ON title_index(key);
"""

Records = dict[str, dict[str, SourceRecord]]


def link_all(records: Records, **options) -> list[Link]:
    candidates = {p: [build_candidate(r) for r in rs.values()] for p, rs in records.items()}
    links: list[Link] = []
    for left, right in combinations(sorted(candidates), 2):
        if candidates[left] and candidates[right]:
            links += PairMatcher(candidates[left], candidates[right], **options).run()
    return links


def cluster(records: Records, links: list[Link]) -> tuple[list[list[tuple[str, str]]], list[Link]]:
    """Union automatic same_as links; a merge that would put two records of one provider in the
    same cluster is refused and its link goes back to review."""
    parent = {(p, i): (p, i) for p, rs in records.items() for i, r in rs.items() if r.level != BROADCAST}
    members = {node: {node[0]: node} for node in parent}

    def find(node):
        while parent[node] != node:
            parent[node] = parent[parent[node]]
            node = parent[node]
        return node

    refused = []
    for link in sorted(links, key=lambda l: (-l.confidence, l.a, l.b)):
        if link.status != AUTO or link.relation != SAME:
            continue
        ra, rb = find(link.a), find(link.b)
        if ra == rb:
            continue
        if members[ra].keys() & members[rb].keys():
            link.status = "review"
            link.reasons.append("would merge two records of one provider")
            refused.append(link)
            continue
        parent[rb] = ra
        members[ra].update(members.pop(rb))
    return [sorted(m.values()) for m in members.values()], refused


def entity_id(nodes: list[tuple[str, str]]) -> str:
    """Stable id anchored on the highest-priority member (CC0 Wikidata first, TVmaze last)."""
    order = {p: i for i, p in enumerate(DEFAULT_PRIORITY)}
    anchor = min(nodes, key=lambda n: (order.get(n[0], len(order)), n))
    return "ani_" + hashlib.sha256(f"{anchor[0]}:{anchor[1]}".encode()).hexdigest()[:12]


def _rank(name: str, provider: str) -> int:
    order = PRIORITY.get(name, DEFAULT_PRIORITY)
    return order.index(provider) if provider in order else len(order)


def find_conflicts(rows: list[tuple[str, object]]) -> list[tuple[str, str]]:
    """Disagreements between providers inside one entity. Values are reported, never averaged."""
    by_name: dict[str, dict[str, str]] = defaultdict(dict)
    for provider, a in rows:
        if a.name in SINGLE_VALUE:
            by_name[a.name].setdefault(provider, a.value)
    out = []
    for name, values in by_name.items():
        if len(values) < 2 or name == "season_count":
            continue
        pairs = list(combinations(values.values(), 2))
        if name.endswith("_date"):
            bad = any(date_gap_days(x, y) > DATE_CONFLICT_DAYS for x, y in pairs)
        else:
            bad = any(x != y for x, y in pairs)
        if bad:
            out.append((name, json.dumps(values, ensure_ascii=False, sort_keys=True)))
    return out


def build_catalog(records: Records, path: Path, **options) -> dict:
    links = link_all(records, **options)
    clusters, _ = cluster(records, links)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".building")
    tmp.unlink(missing_ok=True)
    used_licenses: set[str] = set()
    conflicts = 0
    with closing(sqlite3.connect(tmp)) as conn, conn:
        conn.executescript(SCHEMA)
        for nodes in clusters:
            eid = entity_id(nodes)
            rows = [(p, a) for p, i in nodes for a in records[p][i].attributes]
            rows.sort(key=lambda t: (t[1].name, _rank(t[1].name, t[0])))
            taken: set[str] = set()
            facts, titles = [], set()
            shown: dict[str, str] = {}
            for (provider, a) in rows:
                selected = a.name not in SINGLE_VALUE or a.name not in taken
                taken.add(a.name)
                if selected:
                    shown.setdefault(a.name, a.value)
                used_licenses.add(a.license_id)
                sid = next(i for p, i in nodes if p == provider)
                facts.append((eid, a.name, a.value, a.lang, a.qualifier, provider, sid,
                              a.source_field, int(a.derived), a.license_id, int(selected)))
                if a.name in TITLE_ATTRIBUTES:
                    titles.add(title_key(a.value))
            first = records[nodes[0][0]][nodes[0][1]]
            title = next((shown[t] for t in ("title_ja", "title_intl", "title_romaji", "title_alt") if t in shown), None)
            conn.execute("INSERT INTO entity VALUES (?,?,?,?,?)",
                         (eid, first.level, shown.get("format", "unknown"), title, shown.get("start_date")))
            conn.executemany("INSERT INTO member VALUES (?,?,?,?)",
                             [(eid, p, i, records[p][i].url) for p, i in nodes])
            conn.executemany("INSERT INTO fact VALUES (?,?,?,?,?,?,?,?,?,?,?)", facts)
            conn.executemany("INSERT INTO title_index VALUES (?,?)", [(t, eid) for t in sorted(titles) if t])
            found = find_conflicts(rows)
            conflicts += len(found)
            conn.executemany("INSERT INTO conflict VALUES (?,?,?)", [(eid, n, d) for n, d in found])
        conn.executemany(
            "INSERT INTO link VALUES (?,?,?,?,?,?,?,?,?)",
            [(*l.a, *l.b, l.relation, l.status, l.confidence, l.method, "; ".join(l.reasons)) for l in links],
        )
        for lic in sorted(used_licenses):
            info = LICENSES[lic]
            conn.execute("INSERT INTO license VALUES (?,?,?,?,?)",
                         (lic, info.name, info.url, int(info.share_alike), info.attribution_text))
        share_alike = any(LICENSES[x].share_alike for x in used_licenses)
        summary = {
            "providers": sorted(records),
            "entities": len(clusters),
            "merged_entities": sum(len(c) > 1 for c in clusters),
            "auto_links": sum(l.status == AUTO for l in links),
            "review_links": sum(l.status == "review" and l.relation == SAME for l in links),
            "conflicts": conflicts,
            "licenses": sorted(used_licenses),
            "contains_share_alike": share_alike,
        }
        conn.executemany("INSERT INTO meta VALUES (?,?)", [(k, json.dumps(v)) for k, v in summary.items()])
    tmp.replace(path)
    return summary
