from anime_poc.matching import AUTO, SAME, Link
from anime_poc.models import WORK, Attribute, SourceRecord
from anime_poc.report import label_metrics
from anime_poc.sampling import draw, draw_merges, era_of


def rec(provider, sid, year="2001-01-01", fmt="tv"):
    return SourceRecord(provider, sid, WORK, fmt, "u", "v", "n",
                        [Attribute("title_ja", f"架空{sid}"), Attribute("start_date", year, qualifier="day")])


def test_draw_is_deterministic_and_covers_every_stratum():
    items = {str(i): rec("madb", str(i), f"{1980 + i % 45}-01-01", ("tv", "movie")[i % 2]) for i in range(300)}
    first = draw({"madb": items}, per_source=20)
    assert first == draw({"madb": items}, per_source=20)
    assert len({(p, i) for _, p, i in first}) == 20
    assert {s for s, _, _ in first} == {f"{e}|{f}" for e in ("-1989", "1990-2004", "2005-2019", "2020-") for f in ("tv", "movie")}


def test_era_boundaries():
    assert [era_of(y) for y in (1989, 1990, 2004, 2005, 2019, 2020, None)] == [
        "-1989", "1990-2004", "1990-2004", "2005-2019", "2005-2019", "2020-", "unknown"]


def test_label_metrics_count_wrong_missing_and_partial():
    def label(sid, verdict, ids=""):
        return {"provider": "madb", "source_id": sid, "other": "wikidata", "verdict": verdict, "match_ids": ids}

    labels = [label("1", "match", "Q1"), label("2", "match", "Q2"), label("3", "part", "Q3"), label("4", "unsure")]
    sample = [{"stratum": "2020-|tv", "provider": "madb", "source_id": s} for s in "1234"]
    links = [Link(("madb", "1"), ("wikidata", "Q1"), SAME, AUTO, 1, "x"),
             Link(("madb", "3"), ("wikidata", "Q3"), SAME, AUTO, 1, "x")]
    rows = {r["metric"]: r for r in label_metrics({}, links, labels, sample) if r["slice"] == "all"}
    assert (rows["auto_precision"]["ok"], rows["auto_precision"]["total"]) == (1, 2)  # a season is not the show
    assert (rows["auto_recall"]["ok"], rows["auto_recall"]["total"]) == (1, 2)
    assert rows["present_in_other_source"]["total"] == 3  # unsure labels are left out


def test_draw_merges_leaves_out_what_was_used_for_tuning():
    links = [Link(("madb", f"C{i}"), ("wikidata", f"Q{i}"), SAME, AUTO, 1, "x") for i in range(300)]
    drawn, population = draw_merges(links, {frozenset(("C1", "Q1"))}, {"Q2"})
    assert (len(drawn), population) == (200, 298)
    assert drawn == draw_merges(links[::-1], {frozenset(("C1", "Q1"))}, {"Q2"})[0]
    assert not {"C1", "C2"} & {l.a[1] for l in drawn}
