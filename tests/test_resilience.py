"""Failures of the sources and of the process, with invented works."""

import httpx
import pytest

from anime_poc import cli, guard
from anime_poc.http_client import FetchError, HttpClient
from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.poc2 import resilience, sync
from anime_poc.poc2.unify import Registry, assign_ids
from anime_poc.providers.annict import AnnictProvider
from anime_poc.store import SourceStore


def record(n, title="架空の物語", year=2020):
    return SourceRecord("annict", str(n), WORK, "tv", "u", "v", "now", [
        Attribute("title_ja", f"{title}{n}", source_field="title", license_id="x"),
        Attribute("start_date", f"{year}-04-{n % 28 + 1:02}", qualifier="day", source_field="d", license_id="x")])


ITEMS = {str(n): record(n) for n in range(300)}
ROWS = {r["scenario"]: r for r in resilience.run_all(ITEMS, lambda: AnnictProvider().parse_work({"annictId": 1, "title": None}, "now"))}


@pytest.mark.parametrize("name", ROWS)
def test_stored_data_survive_and_there_is_a_way_back(name):
    assert ROWS[name]["passed"], ROWS[name]


def test_every_kind_of_failure_is_covered():
    assert len(ROWS) == 19


def test_ordinary_updates_are_not_stopped():
    new = {k: record(int(k), year=2020 if int(k) % 50 else 2021) for k in ITEMS} | {str(n): record(n) for n in range(300, 310)}
    report = guard.inspect(ITEMS, new)
    assert not report.refused and not report.quarantine


def test_text_already_damaged_does_not_block_its_record_for_ever():
    bad = {"1": record(1, "架空\ufffd")}
    assert guard.inspect(bad, bad).quarantine == {}


@pytest.mark.parametrize("text, wrong", [("ã‚¢ãƒ‹ãƒ¡", True), ("アニメ", False), ("château à Paris", False), ("a\x00b", True)])
def test_damaged_text(text, wrong):
    assert guard.damaged(record(1, text)) is wrong


def test_first_load_is_checked_and_later_ones_keep_the_previous_copy(tmp_path):
    store = SourceStore(tmp_path, "annict")
    with pytest.raises(guard.UnsafeUpdate):
        cli.save(store, [record(n, "架\ufffd") for n in range(50)])
    assert cli.save(store, ITEMS.values())["records"] == 300
    with pytest.raises(guard.UnsafeUpdate):
        cli.save(store, list(ITEMS.values())[:100])
    assert len(store.load()) == 300
    assert cli.save(store, list(ITEMS.values())[:100], accept_changes=True)["removed"] == 200
    assert len(list((tmp_path / "archive").glob("*.sqlite"))) == 1  # same content, one copy


def test_a_download_that_is_not_a_zip_is_refused(tmp_path):
    answers = [httpx.Response(200, text="<html>")]
    with HttpClient(tmp_path, transport=httpx.MockTransport(lambda _: answers[0]), sleep=lambda s: None) as http:
        with pytest.raises(FetchError):
            http.download("https://example.org/a.zip", tmp_path / "a.zip")
    assert not (tmp_path / "a.zip").exists()


def test_a_chain_of_merges_ends_in_the_last_record(tmp_path):
    store = SourceStore(tmp_path, "annict")
    store.replace_all(ITEMS.values())
    left = dict(ITEMS)
    for old, new in (("1", "2"), ("2", "3")):
        left.pop(old)
        sync.update(store, left.values(), "t", removed={old: new})
    assert sync.merged(store) == {"1": "3", "2": "3"}


def test_ids_after_merges_splits_and_losses():
    a, b, c = ("wikidata", "Q1"), ("annict", "1"), ("madb", "C1")
    (one, two), reg = assign_ids([[a], [b, c]], Registry())
    (joined,), after = assign_ids([[a, b, c]], reg)
    assert joined == one and after.redirects == {two: one}
    split, later = assign_ids([[a], [b, c]], after)  # the split-off part gets a new id: the old one already points elsewhere
    assert split[0] == one and split[1] not in (one, two) and later.redirects == {two: one}
    ids, last = assign_ids([[a]], later)
    assert ids == [one] and last.redirects[split[1]] == ""
    again, _ = assign_ids([[a], [b, c]], reg)
    assert again == [one, two]  # nothing changes, no id changes
