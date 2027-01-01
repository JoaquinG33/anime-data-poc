"""X5: provoke the failures of a source and of the process, always on temporary copies.

Each scenario says how the failure must end. ``run_all`` works with any set of records: the tests use invented ones and
the published table uses a real copy.
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Iterator
from dataclasses import replace
from pathlib import Path

import httpx

from ..http_client import FetchError, HttpClient
from ..models import Attribute, SourceRecord
from ..store import SourceStore
from . import sync
from .unify import Registry, assign_ids

Items = dict[str, SourceRecord]
AT = "2026-12-30T00:00:00Z"
KILLED = """
import os, sys
from pathlib import Path
from anime_poc.store import SourceStore
from anime_poc.poc2 import sync
from anime_poc.models import Attribute, SourceRecord
store = SourceStore(Path(sys.argv[1]), sys.argv[2])
old, insert = store.load(), SourceStore.insert
def dies(conn, records):
    for n, r in enumerate(records):
        if n == 5:
            conn.execute("PRAGMA cache_spill = 1")
            os._exit(9)
        insert(conn, [r])
SourceStore.insert = staticmethod(dies)
for r in list(old.values())[:20]:
    r.attributes.append(Attribute("note_flag", "x", source_field="test", license_id="test"))
sync.update(store, old.values(), "t")
"""


def _with(r: SourceRecord, attributes: Iterable[Attribute] | None = None, **changes) -> SourceRecord:
    return replace(r, attributes=list(r.attributes if attributes is None else attributes), **changes)


def _same(store: SourceStore, items: Items) -> bool:
    now = store.load()
    return now.keys() == items.keys() and all(sync.values_of(now[k]) == sync.values_of(items[k]) for k in items)


class Bench:
    """A temporary store with the given records, and one row per scenario."""

    def __init__(self, folder: Path, items: Items) -> None:
        self.folder, self.items, self.rows = folder, items, []
        self.provider = next(iter(items.values())).provider

    def store(self, name: str) -> SourceStore:
        folder = self.folder / name
        folder.mkdir()
        store = SourceStore(folder, self.provider)
        store.replace_all(self.items.values())
        return store

    def note(self, scenario: str, expected: str, outcome: str, intact: bool, recovered: bool) -> None:
        self.rows.append({"scenario": scenario, "expected": expected, "outcome": outcome, "stored_data_safe": int(intact),
                          "way_back_proved": int(recovered), "passed": int(intact and recovered and outcome == expected)})

    def attempt(self, scenario: str, expected: str, new: Callable[[], Iterable[SourceRecord]], **options) -> SourceStore:
        """An update with bad data. Whatever happens, the next good copy must leave the store as it was."""
        store, outcome = self.store(scenario), "applied"
        store.archive()
        try:
            delta = sync.update(store, new(), AT, **options)
            outcome = "bad_records_kept_apart" if delta.quarantine else "applied"
        except sync.UnsafeUpdate:
            outcome = "refused"
        except (FetchError, KeyError, TypeError, ValueError, AttributeError):
            outcome = "stopped"
        intact = _same(store, self.items)
        sync.update(store, self.items.values(), AT)
        self.note(scenario, expected, outcome, intact, _same(store, self.items))
        return store


def _drop(items: Items, name: str, every: int) -> list[SourceRecord]:
    return [_with(r, (a for a in r.attributes if a.name != name)) if n % every == 0 else r for n, r in enumerate(items.values())]


def _retitle(r: SourceRecord, text: str, year: str | None = None) -> SourceRecord:
    out = [replace(a, value=text) if a.name.startswith("title_") else
           replace(a, value=year + a.value[4:]) if year and a.name == "start_date" else a for a in r.attributes]
    return _with(r, out)


def run_all(items: Items, parse_changed: Callable[[], object] | None = None) -> list[dict]:
    ids, records = list(items), list(items.values())
    with tempfile.TemporaryDirectory() as tmp:
        bench = Bench(Path(tmp), items)

        def cut() -> Iterator[SourceRecord]:
            yield from records[: len(records) // 2]
            raise FetchError("the network went down")

        def shifted() -> list[SourceRecord]:
            return [_with(r, source_id=other) for r, other in zip(records, ids[1:] + ids[:1])]

        few = set(ids[:: max(1, len(ids) // 3)][:3])
        damaged = lambda r: _retitle(r, "\u67b6\u7a7a\ufffd\ufffd")  # noqa: E731
        bench.attempt("half_of_the_records_arrive", "refused", lambda: records[: len(records) // 2])
        bench.attempt("the_network_fails_half_way", "stopped", cut)
        bench.attempt("the_source_answers_nothing", "refused", list)
        bench.attempt("a_field_disappears_everywhere", "refused", lambda: _drop(items, "start_date", 1))
        bench.attempt("a_field_disappears_in_one_of_ten", "refused", lambda: _drop(items, "start_date", 10))
        bench.attempt("damaged_japanese_text_in_three_records", "bad_records_kept_apart",
                      lambda: [damaged(r) if r.source_id in few else r for r in records])
        bench.attempt("damaged_japanese_text_in_one_of_three", "refused",
                      lambda: [damaged(r) if n % 3 == 0 else r for n, r in enumerate(records)])
        bench.attempt("three_ids_now_name_other_works", "bad_records_kept_apart",
                      lambda: [_retitle(r, "\u5225\u306e\u4f5c\u54c1", "1901") if r.source_id in few else r for r in records])
        bench.attempt("every_id_moves_to_the_next_work", "refused", shifted)
        bench.attempt("everything_arrives_twice_with_new_ids", "refused",
                      lambda: records + [_with(r, source_id=f"{r.source_id}-copy") for r in records])
        if parse_changed:
            bench.attempt("the_format_of_the_answer_changes", "stopped", lambda: [parse_changed()])
        _process_killed(bench)
        _wrong_but_small(bench, few)
        _merged_and_deleted(bench)
        _damaged_archive(bench)
        _http_failures(bench)
        return bench.rows


def _process_killed(bench: Bench) -> None:
    store = bench.store("killed")
    done = subprocess.run([sys.executable, "-c", KILLED, str(store.path.parent), bench.provider], capture_output=True, timeout=120)
    intact = _same(store, bench.items)
    sync.update(store, bench.items.values(), AT)
    bench.note("the_process_dies_while_writing", "stopped", "stopped" if done.returncode == 9 else "applied", intact, _same(store, bench.items))


def _wrong_but_small(bench: Bench, few: set[str]) -> None:
    """Three wrong dates look like any correction: they go in, but leave a trace and can be undone."""
    store = bench.store("small")
    copy = store.archive()
    wrong = [_with(r, [replace(a, value="1950" + a.value[4:]) if a.name == "start_date" else a for a in r.attributes])
             if r.source_id in few else r for r in bench.items.values()]
    delta = sync.update(store, wrong, AT)
    logged = {k for k, v in delta.changed.items() if "start_date" in v and v["start_date"][0] == sync.values_of(bench.items[k])["start_date"]}
    store.restore(copy)
    bench.note("three_plausible_but_wrong_dates", "applied", "applied" if delta.changed else "refused",
               logged == delta.changed.keys(), _same(store, bench.items))


def _merged_and_deleted(bench: Bench) -> None:
    """The source merges one record and deletes another: both leave a tombstone and every catalogue id has a destination."""
    store = bench.store("merged")
    old, target, deleted = list(bench.items)[:3]
    p = bench.provider
    before, registry = assign_ids([[(p, sid)] for sid in bench.items], Registry())
    left = [r for sid, r in bench.items.items() if sid not in (old, deleted)]
    sync.update(store, left, AT, removed={old: target, deleted: None})
    moved = {(p, a): (p, b) for a, b in sync.merged(store).items()}
    after, registry = assign_ids([[(p, r.source_id)] for r in left], registry, moved=moved)
    held = dict(zip(bench.items, before))
    now = dict(zip((r.source_id for r in left), after))
    follow = lambda x: x if x in set(after) else registry.redirects.get(x)  # noqa: E731
    kept = all(follow(held[sid]) == now[sid] for sid in now) and follow(held[old]) == now[target] and follow(held[deleted]) == ""
    sync.update(store, bench.items.values(), AT)
    bench.note("one_record_merged_and_one_deleted_at_source", "applied", "applied", kept, _same(store, bench.items))


def _damaged_archive(bench: Bench) -> None:
    store = bench.store("archive")
    bad = store.path.with_name("bad.sqlite")
    bad.write_bytes(store.path.read_bytes()[:5000])
    outcome = "applied"
    try:
        store.restore(bad)
    except Exception as error:  # noqa: BLE001 - sqlite may refuse in several ways, all of them right
        outcome = "refused" if type(error).__name__ in ("ValueError", "DatabaseError") else type(error).__name__
    bench.note("restoring_a_damaged_copy", "refused", outcome, _same(store, bench.items), True)


def _http_failures(bench: Bench) -> None:
    """The first answers fail; when the service comes back, the same call must work and nothing bad may be cached."""
    good = httpx.Response(200, json={"ok": 1})
    for name, bad in (("the_service_is_down", httpx.Response(503, text="down")),
                      ("a_maintenance_page_with_code_200", httpx.Response(200, text="<html>maintenance</html>")),
                      ("an_answer_cut_in_the_middle", httpx.Response(200, text='{"ok": [1, 2')),
                      ("too_many_requests", httpx.Response(429, headers={"Retry-After": "7"}))):
        waits, back = [], [False]
        folder = bench.folder / name
        with HttpClient(folder, min_interval=0, max_retries=2, sleep=waits.append,
                        transport=httpx.MockTransport(lambda _, b=bad, k=back: good if k[0] else b)) as http:
            outcome = "applied"
            try:
                http.fetch_json("https://example.org/data")
            except FetchError:
                outcome = "stopped"
            clean = not any(p.is_file() for p in folder.rglob("*")) and len(waits) == 2 and (name != "too_many_requests" or waits == [7, 7])
            back[0] = True
            bench.note(name, "stopped", outcome, clean, http.fetch_json("https://example.org/data") == {"ok": 1})
