import random
import sqlite3
from contextlib import closing

import httpx
import pytest

from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.poc2.sync import UnsafeUpdate, compare, update, values_of
from anime_poc.store import SourceStore


def rec(sid, title="架空", episodes="12"):
    return SourceRecord("madb", str(sid), WORK, "tv", "u", "v", "n",
                        [Attribute("title_ja", title), Attribute("episode_count", episodes)])


def content(records):
    return {k: values_of(r) for k, r in records.items()}


@pytest.fixture
def store(tmp_path):
    s = SourceStore(tmp_path, "madb")
    s.replace_all(rec(i) for i in range(400))
    return s


def test_incremental_result_equals_a_full_reload(store, tmp_path):
    rng = random.Random(1)
    for step in range(5):
        target = [rec(i, episodes=str(rng.choice((12, 13)))) for i in range(400 + step) if i % 97 != step]
        update(store, target, f"day{step}")
        full = SourceStore(tmp_path / "full", "madb")
        full.replace_all(target)
        assert content(store.load()) == content(full.load())


def test_changes_keep_the_old_value_and_removed_records_leave_a_tombstone(store):
    everything = store.load()
    incoming = [rec(1, "別題")]
    delta = update(store, incoming, "day1", complete=False, removed={"2": "3"})
    assert (list(delta.changed), delta.removed, delta.added) == (["1"], ["2"], [])
    with closing(sqlite3.connect(store.path)) as conn:
        [(old, new)] = conn.execute("SELECT old, new FROM change WHERE source_id='1'").fetchall()
        assert "架空" in old and "別題" in new
        [(merged,)] = conn.execute("SELECT merged_into FROM tombstone WHERE source_id='2'").fetchall()
        assert merged == "3"
    assert len(store.load()) == len(everything) - 1


def test_applying_the_same_data_twice_changes_nothing(store):
    data = [rec(i) for i in range(400)]
    assert update(store, data, "day1").touched == 0


def test_a_mass_loss_is_refused_and_the_data_survive(store):
    before = content(store.load())
    with pytest.raises(UnsafeUpdate, match="200 of 400"):
        update(store, [rec(i) for i in range(200)], "day1")
    assert content(store.load()) == before


def test_a_download_cut_half_way_leaves_the_data_untouched(store):
    before = content(store.load())

    def broken():
        yield rec(1, "別題")
        raise FetchError("connection lost")

    with pytest.raises(FetchError):
        update(store, broken(), "day1")
    assert content(store.load()) == before


def test_a_crash_while_writing_rolls_everything_back(store, monkeypatch):
    before = content(store.load())
    real = SourceStore.insert

    def dies(conn, records):
        real(conn, list(records)[:1])
        raise KeyboardInterrupt

    monkeypatch.setattr(SourceStore, "insert", staticmethod(dies))
    with pytest.raises(KeyboardInterrupt):
        update(store, [rec(i, "別題") for i in range(400)], "day1", allow_loss=True)
    monkeypatch.undo()
    assert content(store.load()) == before
    with closing(sqlite3.connect(store.path)) as conn:
        assert conn.execute("SELECT count(*) FROM change").fetchone() == (0,)


def test_after_a_server_failure_only_the_missing_pages_are_requested(tmp_path):
    served, down = [], {"3"}

    def handler(request):
        page = request.url.params["p"]
        if page in down:
            return httpx.Response(503)
        served.append(page)
        return httpx.Response(200, json=[page])

    def read_all():
        with HttpClient(tmp_path, transport=httpx.MockTransport(handler), sleep=lambda s: None) as http:
            return [http.fetch_json("https://x.test/", params={"p": str(n)}) for n in range(5)]

    with pytest.raises(FetchError):
        read_all()
    down.clear()
    assert len(read_all()) == 5
    assert served == ["0", "1", "2", "3", "4"]


def test_compare_ignores_order():
    a, b = rec(1), rec(1)
    b.attributes.reverse()
    assert compare({"1": a}, {"1": b}).touched == 0
