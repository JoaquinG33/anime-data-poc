import json
import sqlite3
from contextlib import closing

import pytest

from anime_poc.catalog import build_catalog, cluster, entity_id, link_all
from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.store import SourceStore

LIC = {"wikidata": "cc0-1.0", "madb": "madb-terms-2024", "tvmaze": "cc-by-sa-4.0-tvmaze"}


def rec(provider, sid, title="架空の物語", start="2003-10-04", extra=()):
    lic = LIC[provider]
    attrs = [Attribute("title_ja", title, "ja", license_id=lic),
             Attribute("start_date", start, qualifier="day", license_id=lic),
             *(Attribute(n, v, license_id=lic) for n, v in extra)]
    return SourceRecord(provider, sid, WORK, "tv", f"https://x/{sid}", "v", "now", attrs)


@pytest.fixture
def records():
    return {
        "wikidata": {"Q1": rec("wikidata", "Q1", extra=[("episode_count", "24")])},
        "madb": {"C1": rec("madb", "C1", extra=[("episode_count", "26")])},
        "tvmaze": {"7": rec("tvmaze", "7", extra=[("synopsis", "SECRET SA TEXT")])},
    }


def query(path, sql):
    with closing(sqlite3.connect(path)) as conn:
        return conn.execute(sql).fetchall()


def test_three_sources_become_one_entity_with_provenance(tmp_path, records):
    summary = build_catalog(records, tmp_path / "c.sqlite")
    assert (summary["entities"], summary["merged_entities"]) == (1, 1)
    assert summary["contains_share_alike"] is True
    assert query(tmp_path / "c.sqlite", "SELECT count(*) FROM fact WHERE provider='' OR license_id=''") == [(0,)]


def test_conflicts_are_reported_and_both_values_kept(tmp_path, records):
    build_catalog(records, tmp_path / "c.sqlite")
    [(name, detail)] = query(tmp_path / "c.sqlite", "SELECT name, detail FROM conflict")
    assert name == "episode_count" and json.loads(detail) == {"madb": "26", "wikidata": "24"}
    facts = query(tmp_path / "c.sqlite", "SELECT value, selected FROM fact WHERE name='episode_count' ORDER BY value")
    assert facts == [("24", 1), ("26", 0)]


def test_excluding_tvmaze_leaves_no_trace_and_keeps_entity_ids(tmp_path, records):
    build_catalog(records, tmp_path / "full.sqlite")
    del records["tvmaze"]
    summary = build_catalog(records, tmp_path / "lite.sqlite")
    assert summary["contains_share_alike"] is False
    dump = "\n".join(str(r) for t in ("entity", "member", "fact", "link", "license", "title_index", "conflict", "meta")
                     for r in query(tmp_path / "lite.sqlite", f"SELECT * FROM {t}"))
    assert "tvmaze" not in dump.lower() and "SECRET" not in dump
    ids = "SELECT entity_id FROM entity"
    assert query(tmp_path / "full.sqlite", ids) == query(tmp_path / "lite.sqlite", ids)


def test_cluster_never_holds_two_records_of_one_provider(records):
    records["wikidata"]["Q2"] = rec("wikidata", "Q2", title="甲乙丙丁")
    records["wikidata"]["Q2"].attributes.append(Attribute("external_id", "7", qualifier="tvmaze"))
    clusters, _ = cluster(records, link_all(records))
    for nodes in clusters:
        providers = [p for p, _ in nodes]
        assert len(providers) == len(set(providers))


def test_entity_id_is_anchored_on_wikidata():
    assert entity_id([("tvmaze", "7"), ("wikidata", "Q1")]) == entity_id([("wikidata", "Q1")])


def test_store_round_trip_and_atomic_replace(tmp_path, records):
    store = SourceStore(tmp_path, "madb")
    assert store.replace_all(records["madb"].values()) == 1
    assert store.load()["C1"].attributes == records["madb"]["C1"].attributes

    def broken():
        yield rec("madb", "C2")
        raise RuntimeError("network down")

    with pytest.raises(RuntimeError):
        store.replace_all(broken())
    assert set(store.load()) == {"C1"}


def test_store_rejects_foreign_records(tmp_path, records):
    with pytest.raises(ValueError):
        SourceStore(tmp_path, "madb").replace_all(records["tvmaze"].values())


def test_attribute_rejects_empty_or_unknown():
    with pytest.raises(ValueError):
        Attribute("synopsis", "")
    with pytest.raises(ValueError):
        Attribute("rating", "9")
