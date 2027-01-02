"""From the exact title to a resemblance. A looser way is used only when nobody has the text, and the viewer is told."""

import random
from contextlib import closing

import pytest
from conftest import fact, work

from anime_project import library, queries, release
from anime_project.queries import Filters, browse


@pytest.fixture
def db(small_release, records):
    rows = [
        work("Q10", "Shōjo Kakumei Utena", date="1997-04-02"),
        work("Q11", "Shoujo Club", date="1998-04-02"),
        work("Q12", "ハイキュー!!", date="2014-04-06"),
        work("Q13", "Attack on Titan", date="2013-04-07"),
        work("Q14", "Attack on Titan: The Final Long Chronicle", fmt="movie", date="2020-07-17"),
        work("Q15", "Attack on Titan", parent="Q13", ordinal=1, date="2013-04-07"),
        work("Q16", "Nova", date=None, extra=[fact("title_alt", "ノヴァ", "alias@ja", lang="ja")]),
    ]
    records |= {r.source_id: r for r in rows}
    release.prepare(small_release)
    library.initialize(small_release)
    with closing(library.connect(small_release)) as db:
        yield db


def look(db, q, **kw):
    r = browse(db, Filters(q=q, **kw))
    return [x["source_id"] for x in r.rows], r.match, r.missing_season


@pytest.mark.parametrize(
    "q,expected",
    [
        ("shojo kakumei", ["Q10"]),
        ("shoujo kakumei", ["Q10"]),
        ("Shôjo Kakumei Utena", ["Q10"]),
        ("しょうじょ かくめい", ["Q10"]),
        ("haikyuu", ["Q12"]),
        ("HAIKYU", ["Q12"]),
        ("shoujo", ["Q11", "Q10"]),  # the same spelling first, the same sound after
    ],
)
def test_romanizations(db, q, expected):
    assert look(db, q) == (expected, "", None)


def test_all_the_words_in_any_order_then_a_resemblance(db):
    assert look(db, "titan attack") == (["Q13", "Q15", "Q14"], "words", None)
    assert look(db, "atack on titn") == (["Q13", "Q15"], "similar", None)
    assert look(db, "xyzzy plugh") == ([], "", None)
    assert look(db, "xy") == ([], "", None)


def test_season_that_is_not_identified_is_said_and_the_series_shown(db):
    assert look(db, "attack on titan season 4") == (["Q13", "Q15", "Q14"], "", 4)
    assert look(db, "titan attack t1") == (["Q15"], "words", None)
    assert look(db, "xyzzy season 4") == ([], "", None)


def test_a_filter_without_results_does_not_loosen_the_search(db):
    assert look(db, "attack on titan", year="1990") == ([], "", None)
    assert look(db, "titan attack", kind="movie") == (["Q14"], "words", None)
    assert look(db, "Q13")[0] == ["Q13"]


def test_list_uses_the_same_ways(db):
    eid = db.execute("SELECT id FROM entry WHERE source_id='Q15'").fetchone()[0]
    library.change(db, eid, "plan", "")
    r = browse(db, Filters(q="titan attack"), library=True)
    assert [x["source_id"] for x in r.rows] == ["Q15"] and r.match == "words"
    assert not browse(db, Filters(q="haikyuu"), library=True).rows


@pytest.mark.parametrize("seed", range(25))
def test_any_text_is_answered(db, seed):
    rng = random.Random(seed)
    alphabet = "aou shō'\"%_*\\[](){}$:;,.-ー々漢カか𠮷ßİ1 2"
    for _ in range(20):
        q = "".join(rng.choice(alphabet) for _ in range(rng.randrange(1, 40))).strip()
        r = browse(db, Filters.parse({"q": q}))
        assert len(r.rows) == min(r.total, queries.PAGE_SIZE) and r.match in queries.WAYS
