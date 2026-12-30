"""Season-centred catalogue model: schema, rules and the questions it must answer. See docs/poc2/MODEL.md.

Two ideas solve the ambiguities met in the first PoC:
- *What it is* and *when it was shown* are separate. A production owns episodes; a release is one
  showing of some of them (cinema, TV, streaming, recut), so a film re-aired as episodes is not a new work.
- Containment is a tree (franchise > series > season > part) and everything else is a typed relation.
"""

from __future__ import annotations

import sqlite3

FRANCHISE, SERIES, SEASON, PART = "franchise", "series", "season", "part"
STANDALONE = ("movie", "ova", "ona", "special", "short")

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE node (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('franchise','series','season','part','movie','ova','ona','special','short')),
    parent_id TEXT REFERENCES node(id),
    ordinal INTEGER CHECK (ordinal > 0),                -- position among siblings of the same kind
    medium TEXT CHECK (medium IN ('tv','web','cinema','video')),
    status TEXT CHECK (status IN ('announced','airing','finished','cancelled')),
    CHECK ((kind = 'franchise') = (parent_id IS NULL)),
    CHECK (kind NOT IN ('season','part') OR ordinal IS NOT NULL)
);
CREATE UNIQUE INDEX sibling_order ON node(parent_id, kind, ordinal) WHERE ordinal IS NOT NULL;
CREATE TABLE extra_franchise (                          -- crossovers belong to several franchises
    node_id TEXT NOT NULL REFERENCES node(id), franchise_id TEXT NOT NULL REFERENCES node(id),
    PRIMARY KEY (node_id, franchise_id));
CREATE TABLE title (
    node_id TEXT NOT NULL REFERENCES node(id), text TEXT NOT NULL, lang TEXT NOT NULL,
    script TEXT, region TEXT, role TEXT NOT NULL CHECK (role IN ('original','official','reading','alias','former')),
    claim_id INTEGER NOT NULL REFERENCES claim(id));
CREATE UNIQUE INDEX one_original_title ON title(node_id) WHERE role = 'original';
CREATE TABLE episode (
    id TEXT PRIMARY KEY, node_id TEXT NOT NULL REFERENCES node(id),
    number INTEGER NOT NULL,                            -- position inside its node
    label TEXT,                                         -- printed number: '0', '6.5', '25'
    counted INTEGER NOT NULL DEFAULT 1,                 -- 0 for recaps and unaired extras
    UNIQUE (node_id, number));
CREATE TABLE release (
    id TEXT PRIMARY KEY, node_id TEXT NOT NULL REFERENCES node(id),
    kind TEXT NOT NULL CHECK (kind IN ('first','rebroadcast','reorder','recut','streaming','theatrical','video')),
    region TEXT, start TEXT, start_precision TEXT CHECK (start_precision IN ('year','month','day')), end TEXT,
    claim_id INTEGER NOT NULL REFERENCES claim(id),
    CHECK ((start IS NULL) = (start_precision IS NULL)));
CREATE TABLE release_episode (                          -- order of this showing, possibly mixing nodes
    release_id TEXT NOT NULL REFERENCES release(id), position INTEGER NOT NULL,
    episode_id TEXT NOT NULL REFERENCES episode(id), PRIMARY KEY (release_id, position));
CREATE TABLE relation (
    source_id TEXT NOT NULL REFERENCES node(id), target_id TEXT NOT NULL REFERENCES node(id),
    kind TEXT NOT NULL CHECK (kind IN ('continues','prequel_of','side_story_of','retells','compiles','remake_of',
                                       'alternative_to','crossover_with','spin_off_of')),
    claim_id INTEGER NOT NULL REFERENCES claim(id),
    CHECK (source_id <> target_id), PRIMARY KEY (source_id, target_id, kind));
CREATE TABLE story_order (                              -- in-universe chronology, apart from release order
    franchise_id TEXT NOT NULL REFERENCES node(id), position INTEGER NOT NULL,
    node_id TEXT NOT NULL REFERENCES node(id), PRIMARY KEY (franchise_id, node_id));
CREATE TABLE external_id (
    node_id TEXT NOT NULL REFERENCES node(id), scheme TEXT NOT NULL, value TEXT NOT NULL,
    scope TEXT NOT NULL CHECK (scope IN ('exact','covers_more','covers_less')),
    claim_id INTEGER NOT NULL REFERENCES claim(id), PRIMARY KEY (node_id, scheme, value));
CREATE UNIQUE INDEX exact_id ON external_id(scheme, value) WHERE scope = 'exact';
CREATE TABLE claim (                                    -- who says so, under which licence, and who checked it
    id INTEGER PRIMARY KEY, provider TEXT NOT NULL, source_id TEXT NOT NULL, field TEXT NOT NULL,
    license_id TEXT NOT NULL, retrieved_at TEXT NOT NULL, derived INTEGER NOT NULL DEFAULT 0,
    review TEXT NOT NULL DEFAULT 'automatic' CHECK (review IN ('automatic','agent','human')));
CREATE TABLE redirect (old_id TEXT PRIMARY KEY, new_id TEXT NOT NULL REFERENCES node(id), CHECK (old_id <> new_id));

CREATE TRIGGER parent_kind BEFORE INSERT ON node WHEN NEW.parent_id IS NOT NULL BEGIN
  SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM node p WHERE p.id = NEW.parent_id AND (
        (NEW.kind = 'series' AND p.kind = 'franchise')
     OR (NEW.kind = 'season' AND p.kind = 'series')
     OR (NEW.kind = 'part'   AND p.kind = 'season')
     OR (NEW.kind IN ('movie','ova','ona','special','short') AND p.kind IN ('franchise','series'))))
  THEN RAISE(ABORT, 'a node of this kind cannot hang from that parent') END; END;
CREATE TRIGGER extra_is_franchise BEFORE INSERT ON extra_franchise BEGIN
  SELECT CASE WHEN (SELECT kind FROM node WHERE id = NEW.franchise_id) <> 'franchise'
  THEN RAISE(ABORT, 'not a franchise') END; END;
"""


def create(path: str = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    return conn


def load_case(conn: sqlite3.Connection, case: dict) -> None:
    """Load one hand-written case. Missing facts are simply absent."""
    def claim(field: str) -> int:
        return conn.execute(
            "INSERT INTO claim (provider, source_id, field, license_id, retrieved_at, review) VALUES (?,?,?,?,?,?)",
            ("own_labels", case["id"], field, "own", case.get("labelled_on", "2026-12-30"), "agent")).lastrowid

    for n in case["nodes"]:
        conn.execute("INSERT INTO node VALUES (?,?,?,?,?,?)",
                     (n["id"], n["kind"], n.get("parent"), n.get("ordinal"), n.get("medium"), n.get("status")))
        for text, lang, role in n.get("titles", []):
            conn.execute("INSERT INTO title VALUES (?,?,?,?,?,?,?)", (n["id"], text, lang, None, None, role, claim("title")))
        for scheme, value, scope in n.get("ids", []):
            conn.execute("INSERT INTO external_id VALUES (?,?,?,?,?)", (n["id"], scheme, value, scope, claim("id")))
        labels, uncounted = n.get("labels", {}), n.get("uncounted", [])
        conn.executemany("INSERT INTO episode VALUES (?,?,?,?,?)", [
            (f"{n['id']}#{i}", n["id"], i, labels.get(str(i)), int(i not in uncounted))
            for i in range(1, n.get("episodes", 0) + 1)])
    for n in case["nodes"]:  # once every franchise exists
        for other in n.get("also_in", []):
            conn.execute("INSERT INTO extra_franchise VALUES (?,?)", (n["id"], other))
    for old, new in case.get("redirects", {}).items():
        conn.execute("INSERT INTO redirect VALUES (?,?)", (old, new))
    for r in case.get("releases", []):
        start = r.get("start")
        precision = {4: "year", 7: "month", 10: "day"}[len(start)] if start else None
        conn.execute("INSERT INTO release VALUES (?,?,?,?,?,?,?,?)",
                     (r["id"], r["node"], r["kind"], r.get("region"), start, precision, r.get("end"), claim("release")))
        conn.executemany("INSERT INTO release_episode VALUES (?,?,?)",
                         [(r["id"], i, e) for i, e in enumerate(r.get("order", []), 1)])
    for source, kind, target in case.get("relations", []):
        conn.execute("INSERT INTO relation VALUES (?,?,?,?)", (source, target, kind, claim("relation")))
    for franchise, order in case.get("story_order", {}).items():
        conn.executemany("INSERT INTO story_order VALUES (?,?,?)", [(franchise, i, n) for i, n in enumerate(order, 1)])


ANCESTORS = ("WITH RECURSIVE up(id, parent_id, kind) AS (SELECT id, parent_id, kind FROM node WHERE id=:id "
             "UNION ALL SELECT n.id, n.parent_id, n.kind FROM node n JOIN up ON n.id=up.parent_id) ")
BELOW = ("WITH RECURSIVE down(id, kind) AS (SELECT id, kind FROM node WHERE id=:id "
         "UNION ALL SELECT n.id, n.kind FROM node n JOIN down ON n.parent_id=down.id) ")
QUESTIONS = {
    "franchises_of": ANCESTORS + "SELECT id FROM up WHERE kind='franchise' UNION "
                     "SELECT franchise_id FROM extra_franchise WHERE node_id IN (SELECT id FROM up) ORDER BY 1",
    "seasons_of": "SELECT id FROM node WHERE parent_id=:id AND kind='season' ORDER BY ordinal",
    "parts_of": "SELECT id FROM node WHERE parent_id=:id AND kind='part' ORDER BY ordinal",
    "side_works_of": "SELECT id FROM node WHERE parent_id=:id AND kind NOT IN ('season','series','part') ORDER BY id",
    "series_of_franchise": "SELECT id FROM node WHERE parent_id=:id AND kind='series' ORDER BY id",
    "episode_total": BELOW + "SELECT count(*) FROM episode WHERE node_id IN (SELECT id FROM down) AND counted=1",
    "first_shown": "SELECT start FROM release WHERE node_id=:id AND start IS NOT NULL ORDER BY start LIMIT 1",
    "watch_in_release_order": BELOW + "SELECT d.id FROM down d JOIN release r ON r.node_id=d.id AND r.kind IN "
                              "('first','theatrical','streaming','video') GROUP BY d.id ORDER BY min(r.start), d.id",
    # Release order without recaps, compilations or second tellings of something already in the list.
    "watch_without_repeats": BELOW + "SELECT d.id FROM down d JOIN release r ON r.node_id=d.id AND r.kind IN "
                             "('first','theatrical','streaming','video') WHERE NOT EXISTS (SELECT 1 FROM relation x "
                             "WHERE x.source_id=d.id AND x.kind IN ('compiles','retells')) "
                             "GROUP BY d.id ORDER BY min(r.start), d.id",
    "watch_in_story_order": "SELECT node_id FROM story_order WHERE franchise_id=:id ORDER BY position",
    "related": "SELECT kind || ':' || target_id FROM relation WHERE source_id=:id ORDER BY 1",
    "order_of_release": "SELECT episode_id FROM release_episode WHERE release_id=:id ORDER BY position",
    "find_by_exact_id": "SELECT node_id FROM external_id WHERE scheme || ':' || value = :id AND scope='exact'",
    "nodes_inside_id": "SELECT node_id FROM external_id WHERE scheme || ':' || value = :id ORDER BY node_id",
    "releases_of": "SELECT kind || ':' || coalesce(start, '?') FROM release WHERE node_id=:id ORDER BY start, kind",
    "printed_numbers": "SELECT coalesce(label, number) FROM episode WHERE node_id=:id ORDER BY number",
    # Best title for a reader of :arg: official in that language, else its reading, else the original.
    "title_for": "SELECT text FROM title WHERE node_id=:id AND ((role='official' AND lang=:arg) OR role IN "
                 "('reading','original')) ORDER BY CASE role WHEN 'official' THEN 0 WHEN 'reading' THEN 1 ELSE 2 END LIMIT 1",
    "found_by_title": "SELECT DISTINCT node_id FROM title WHERE text=:id ORDER BY 1",
    "status": "SELECT status FROM node WHERE id=:id",
    "current_id": "SELECT coalesce((SELECT new_id FROM redirect WHERE old_id=:id), :id)",
}

# Rules that a CHECK cannot express. Each query lists the offenders.
RULES = {
    "episodes_in_season_and_in_its_parts": "SELECT s.id FROM node s JOIN episode e ON e.node_id=s.id WHERE EXISTS "
                                           "(SELECT 1 FROM node p WHERE p.parent_id=s.id AND p.kind='part')",
    "empty_series": "SELECT s.id FROM node s WHERE s.kind='series' AND NOT EXISTS (SELECT 1 FROM node c WHERE c.parent_id=s.id)",
    "chained_redirect": "SELECT a.old_id FROM redirect a JOIN redirect b ON b.old_id=a.new_id",
    "live_node_also_redirected": "SELECT old_id FROM redirect JOIN node ON node.id=old_id",
    "sequel_loop": "WITH RECURSIVE walk(origin, id) AS (SELECT source_id, target_id FROM relation WHERE kind='continues' "
                   "UNION SELECT walk.origin, r.target_id FROM walk JOIN relation r ON r.source_id=walk.id "
                   "AND r.kind='continues') SELECT DISTINCT origin FROM walk WHERE origin=id",
    "ends_before_it_starts": "SELECT id FROM release WHERE end IS NOT NULL AND end < substr(start, 1, length(end))",
}


def ask(conn: sqlite3.Connection, question: str, subject: str, arg: str | None = None) -> list:
    return [row[0] for row in conn.execute(QUESTIONS[question], {"id": subject, "arg": arg})]


def broken_rules(conn: sqlite3.Connection) -> dict[str, list[str]]:
    found = {name: [str(row[0]) for row in conn.execute(sql)] for name, sql in RULES.items()}
    found["dangling_reference"] = [str(row[0]) for row in conn.execute("PRAGMA foreign_key_check")]
    return {name: rows for name, rows in found.items() if rows}


def check_case(case: dict) -> list[str]:
    """Load one case on its own and compare every answer with the expected one."""
    conn = create()
    try:
        load_case(conn, case)
        problems = [f"rule {name}: {rows}" for name, rows in broken_rules(conn).items()]
        for question, subject, expected, *arg in case["expected"]:
            if (got := ask(conn, question, subject, *arg)) != expected:
                problems.append(f"{question}({subject}): expected {expected}, got {got}")
        return problems
    except sqlite3.IntegrityError as error:
        return [f"cannot be represented: {error}"]
    finally:
        conn.close()
