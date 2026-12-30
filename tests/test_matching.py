from anime_poc.matching import AUTO, PART_OF, REVIEW, PairMatcher, build_candidate
from anime_poc.models import SEASON, WORK, Attribute, SourceRecord


def rec(provider, sid, title, start="2003-10-04", fmt="tv", level=WORK, end=None, ids=(), extra=()):
    attrs = [Attribute("title_ja", title)]
    attrs += [Attribute("title_ja", t) for t in extra]
    if start:
        precision = {4: "year", 7: "month", 10: "day"}[len(start)]
        attrs.append(Attribute("start_date", start, qualifier=precision))
    if end:
        attrs.append(Attribute("end_date", end, qualifier="day"))
    attrs += [Attribute("external_id", v, qualifier=s) for s, v in ids]
    return build_candidate(SourceRecord(provider, sid, level, fmt, "u", "v", "n", attrs))


def run(left, right, **kw):
    return PairMatcher(left, right, **kw).run()


def test_same_title_and_date_is_automatic():
    [link] = run([rec("madb", "C1", "鋼の錬金術師")], [rec("wikidata", "Q1", "鋼の錬金術師")])
    assert link.status == AUTO


def test_remake_with_the_same_title_is_rejected():
    assert run([rec("madb", "C1", "鋼の錬金術師", "2003-10-04")],
               [rec("wikidata", "Q2", "鋼の錬金術師", "2009-04-05")]) == []


def test_film_and_series_with_the_same_title_are_not_merged():
    [link] = run([rec("madb", "C1", "架空の物語", fmt="movie")], [rec("wikidata", "Q1", "架空の物語")])
    assert link.status == REVIEW


def test_two_equal_candidates_are_ambiguous():
    links = run([rec("madb", "C1", "架空の物語")],
                [rec("wikidata", "Q1", "架空の物語"), rec("wikidata", "Q2", "架空の物語")])
    assert [l.status for l in links] == [REVIEW, REVIEW]


def test_direct_id_wins_over_a_title_candidate():
    links = run([rec("tvmaze", "7", "架空の物語")],
                [rec("wikidata", "Q1", "架空の物語", ids=[("tvmaze", "7")]), rec("wikidata", "Q2", "架空の物語")])
    assert {l.b[1]: l.status for l in links} == {"Q1": AUTO, "Q2": REVIEW}


def test_identifier_contradicted_by_everything_else_goes_to_review():
    [link] = run([rec("tvmaze", "7", "別の作品", "1990-01-01")],
                 [rec("wikidata", "Q1", "架空の物語", "2015-01-01", ids=[("tvmaze", "7")])])
    assert link.status == REVIEW


def test_shared_identifier_between_sequels_goes_to_review():
    [link] = run([rec("tvmaze", "7", "架空の物語", "2010-04-01", ids=[("imdb", "tt1")])],
                 [rec("wikidata", "Q2", "架空の物語 続編", "2012-04-01", ids=[("imdb", "tt1")])])
    assert link.status == REVIEW


def test_season_is_part_of_the_show():
    [link] = run([rec("tvmaze", "7", "架空の物語")], [rec("wikidata", "Q1", "架空の物語", level=SEASON)])
    assert (link.relation, link.status) == (PART_OF, REVIEW)


def test_unknown_or_imprecise_date_is_never_automatic():
    for start in (None, "2003", "2003-10"):
        [link] = run([rec("madb", "C1", "架空の物語", start)], [rec("wikidata", "Q1", "架空の物語")])
        assert link.status == REVIEW


def test_very_short_titles_are_never_automatic():
    [link] = run([rec("madb", "C1", "K")], [rec("wikidata", "Q1", "K")])
    assert link.status == REVIEW


def test_sequel_marker_mismatch_goes_to_review():
    [link] = run([rec("madb", "C1", "架空の物語 第2期", extra=["架空の物語"])], [rec("wikidata", "Q1", "架空の物語")])
    assert link.status == REVIEW


def test_ids_can_be_hidden_for_ablation():
    a, b = rec("tvmaze", "7", "甲乙丙丁"), rec("wikidata", "Q1", "子丑寅卯", ids=[("tvmaze", "7")])
    assert len(run([a], [b])) == 1
    assert run([a], [b], use_direct_ids=False) == []


def test_single_run_needs_matching_end_dates():
    def pair(run_end, show_end):
        run_record = rec("madb", "C1", "架空の物語", end=run_end)
        run_record.single_run = True
        [link] = run([run_record], [rec("wikidata", "Q1", "架空の物語", end=show_end)])
        return link.status

    assert pair("2004-03-27", "2004-03-26") == AUTO
    assert pair("2004-03-27", None) == REVIEW
    assert pair("2004-03-27", "2009-01-01") == REVIEW


def test_single_run_is_not_merged_with_a_show_that_has_a_first_season_entity():
    run_record = rec("madb", "C1", "架空の物語")
    run_record.single_run = True
    links = run([run_record], [rec("wikidata", "Q1", "架空の物語"), rec("wikidata", "Q2", "架空の物語", level=SEASON)])
    assert len(links) == 2 and all(l.status == REVIEW for l in links)


def test_first_series_is_not_merged_with_a_page_grouping_every_series_even_with_a_direct_id():
    show = rec("tvmaze", "7", "架空の物語", end="2015-03-29")
    first = rec("wikidata", "Q1", "架空の物語", end="2004-10-02", ids=[("tvmaze", "7")])
    [link] = run([show], [first])
    assert link.status == REVIEW
    whole = rec("wikidata", "Q1", "架空の物語", end="2015-03-28", ids=[("tvmaze", "7")])
    [link] = run([show], [whole])
    assert link.status == AUTO
