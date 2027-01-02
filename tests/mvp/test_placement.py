"""The season rule: what it may read from a title, and everything that must keep it silent."""

import random
from dataclasses import replace

import pytest
from conftest import fact, work

from anime_poc.models import FRANCHISE
from anime_project.placement import Slot, earlier, place


def series(*seasons, **kw):
    rows = [work("Q1", "Orbits", date="2020-01-08", **kw), *seasons]
    return {r.source_id: r for r in rows}


def season(sid, title, date=None, ordinal=None, parent="Q1", **kw):
    return work(sid, title, date=date, parent=parent, ordinal=ordinal, **kw)


def test_number_read_from_the_title_says_where_it_comes_from():
    rows = series(season("Q2", "Orbits", ordinal=1), season("Q3", "Orbits season 2"))
    placed, out = place(rows, {})
    assert placed == {"Q2": Slot("Q1", 1), "Q3": Slot("Q1", 2, order_field="label@en")}
    assert out == {}


def test_a_stated_number_is_never_changed_by_its_title():
    placed, _ = place(series(season("Q2", "Orbits season 3", ordinal=2)), {})
    assert placed == {"Q2": Slot("Q1", 2)}


def test_title_settles_a_number_given_twice():
    rows = series(season("Q2", "Orbits season 1", ordinal=1), season("Q3", "Orbits season 2", ordinal=1))
    placed, out = place(rows, {})
    assert (placed["Q2"].ordinal, placed["Q3"].ordinal, out) == (1, 2, {})
    assert placed["Q3"].order_field and not placed["Q2"].order_field


@pytest.mark.parametrize(
    "extra",
    [
        # another title of the same record says something else
        season("Q3", "Orbits season 2", extra=[fact("title_alt", "Orbits season 3", "alias@en")]),
        # half a season is not a season
        season("Q3", "Orbits season 2 part 2"),
        # the place belongs to somebody else
        season("Q3", "Orbits season 1"),
        # premiere before the first season
        season("Q3", "Orbits season 2", date="2019-01-01"),
        # it says to follow a season that is not the previous one
        season("Q3", "Orbits season 3", extra=[fact("relation", "Q2", "P155", "follows")]),
    ],
)
def test_silent_when_something_contradicts_the_title(extra):
    placed, out = place(series(season("Q2", "Orbits", "2020-01-08", 1), extra), {})
    assert placed == {"Q2": Slot("Q1", 1)}
    assert out == {"Q3": "uncertain_ordinal"}


def test_a_number_given_for_another_known_series_leaves_the_season_out():
    """It belongs to one series, and its number counts the seasons of another."""
    rows = series(season("Q2", "Orbits", ordinal=1))
    rows["Q9"] = work("Q9", "Other orbits", fmt="movie")
    rows["Q3"] = season(
        "Q3", "Orbits season 2", ordinal=2, extra=[fact("season_number", "5", "P179/P1545", "Q9")]
    )
    placed, out = place(rows, {})
    assert placed == {"Q2": Slot("Q1", 1)} and out == {"Q3": "uncertain_ordinal"}


def test_a_hidden_record_still_blocks_its_place():
    rows = series(season("Q2", "Orbits season 2", ordinal=2), season("Q3", "Orbits season 2"))
    placed, out = place(rows, {"Q2": "hybrid"})
    assert placed == {} and out == {"Q2": "hybrid", "Q3": "uncertain_ordinal"}


def test_two_records_of_one_season_show_one_and_name_the_other():
    rows = series(season("Q20", "Orbits season 2", ordinal=2), season("Q3", "Orbits season 2", ordinal=2))
    placed, out = place(rows, {})
    assert placed == {"Q3": Slot("Q1", 2, twins=("Q20",))}
    assert out == {"Q20": "duplicate_season"}
    rows = series(
        season("Q20", "Orbits season 2", "2022-01-01", 2), season("Q3", "Orbits season 2", "2023-01-01", 2)
    )
    assert place(rows, {}) == ({}, {"Q20": "duplicate_ordinal", "Q3": "duplicate_ordinal"})


def test_series_found_by_its_name_only_when_it_is_unique_and_not_later():
    lost = replace(season("Q3", "Orbits season 2", "2022-01-01"))
    lost.attributes = [a for a in lost.attributes if a.name != "relation"]
    rows = series() | {"Q3": lost}
    assert place(rows, {})[0] == {"Q3": Slot("Q1", 2, "label@en", "label@en")}
    namesake = rows | {"Q9": work("Q9", "Orbits", fmt="ova")}
    assert place(namesake, {}) == ({}, {"Q3": "missing_parent"})
    later = rows | {"Q1": work("Q1", "Orbits", date="2024-01-01")}
    assert place(later, {}) == ({}, {"Q3": "missing_parent"})


def test_franchise_next_to_the_series_is_not_a_second_series():
    franchise = replace(work("Q9", "Orbits", date=None), level=FRANCHISE)
    child = season("Q2", "Orbits", ordinal=1, extra=[fact("relation", "Q9", "P179", "part_of_series")])
    assert place(series(child) | {"Q9": franchise}, {"Q9": "out_of_scope"})[0] == {"Q2": Slot("Q1", 1)}
    other = {"Q9": work("Q9", "Another")}
    assert place(series(child) | other, {})[1] == {"Q2": "multiple_parents"}


@pytest.mark.parametrize("fmt,expected", [("ona", 1), ("ova", 1), ("movie", 0), ("special", 0)])
def test_formats_that_come_in_seasons(fmt, expected):
    assert len(place(series(season("Q2", "Orbits", ordinal=1), fmt=fmt), {})[0]) == expected


@pytest.mark.parametrize(
    "a,b,expected",
    [
        ("2020", "2021", True),
        ("2020-05", "2020", None),
        ("2021-01-01", "2020-12-31", False),
        ("", "2020", None),
    ],
)
def test_dates_compared_only_at_the_precision_they_share(a, b, expected):
    assert earlier(a, b) is expected


@pytest.mark.parametrize("seed", range(40))
def test_random_catalogues_keep_the_promises(seed):
    """Whatever arrives: one place per number, stated unique numbers intact, all accounted for, any order, same answer."""
    rng = random.Random(seed)
    rows = {f"Q{i}": work(f"Q{i}", rng.choice(["Orbits", "Nova", "Ten"]), fmt=rng.choice(["tv", "ova", "movie"]))
            for i in range(1, 5)}  # fmt: skip
    for i in range(10, 30):
        number = rng.choice([None, None, 1, 2, 3, 4, 0, "2b"])
        name = rng.choice(["Orbits", "Nova", "Ten"]) + rng.choice(
            ["", " season 2", " season 3", " part 2", " II"]
        )
        date = rng.choice([None, "2021", "2022-04", "2023-01-09", "2019-10-01"])
        rows[f"Q{i}"] = season(f"Q{i}", name, date, number, parent=rng.choice(["Q1", "Q2", "Q3", "Q99"]))
        if rng.random() < 0.3:
            rows[f"Q{i}"].attributes.append(fact("relation", f"Q{rng.randrange(10, 30)}", "P155", "follows"))
    excluded = {sid: "hybrid" for sid in rows if rng.random() < 0.1}
    placed, out = place(rows, excluded)
    assert len({(s.parent, s.ordinal) for s in placed.values()}) == len(placed)
    assert not placed.keys() & out.keys() and excluded.items() <= out.items()
    assert placed.keys() | out.keys() == {s for s, r in rows.items() if r.level == "season"} | excluded.keys()
    for sid, slot in placed.items():
        stated = [a for a in rows[sid].attributes if a.name == "season_number"]
        assert slot.order_field or [(a.qualifier, a.value) for a in stated] == [
            (slot.parent, str(slot.ordinal))
        ]
        assert rows[slot.parent].format in {"tv", "ova"} and slot.parent not in out
        assert all(out[t] == "duplicate_season" for t in slot.twins)
    shuffled = list(rows.items())
    rng.shuffle(shuffled)
    assert place(dict(shuffled), excluded) == (placed, out)
