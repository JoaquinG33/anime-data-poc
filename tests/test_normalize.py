import pytest

from anime_poc.normalize import (
    date_gap_days, has_japanese, kana_to_romaji, parse_date, romaji_key, season_number,
    side_markers, title_key,
)


@pytest.mark.parametrize("a,b", [
    ("ギャラクシー エンジェル", "ギャラクシーエンジェル"),
    ("Ｆａｔｅ／Ｚｅｒｏ", "Fate/Zero"),
    ("進撃の巨人　Ｓｅａｓｏｎ３", "進撃の巨人 Season3"),
    ("Pokémon", "pokemon"),
])
def test_title_key_equates_typography(a, b):
    assert title_key(a) == title_key(b)


def test_title_key_keeps_voiced_kana_distinct():
    assert title_key("ガラス") != title_key("カラス")


@pytest.mark.parametrize("title,number", [
    ("進撃の巨人 Season2", 2), ("ハイキュー!! セカンドシーズン", 2), ("銀の匙 第2期", 2),
    ("夏目友人帳 第三シリーズ", 3), ("K-On! 2nd Season", 2), ("Overlord II", 2), ("Mob Psycho 100", None),
    ("Steins;Gate", None), ("86", None), ("Initial D Second Season", 2), ("Another", None),
])
def test_season_number(title, number):
    assert season_number(title) == number


def test_side_markers():
    assert side_markers("劇場版 鋼の錬金術師") == {"movie"}
    assert side_markers("Mushishi Special") == {"special"}
    assert side_markers("Cowboy Bebop") == frozenset()


@pytest.mark.parametrize("kana,romaji", [
    ("シンゲキノキョジン", "Shingeki no Kyojin"),
    ("タイショウヤキュウムスメ", "Taishou Yakyuu Musume"),
    ("ホッカイドウ", "Hokkaidou"),
    ("ドウブツボウチョウセン", "Doubutsu Bouchousen"),
])
def test_kana_matches_usual_romanisation(kana, romaji):
    assert romaji_key(kana_to_romaji(kana)) == romaji_key(romaji)


def test_parse_date_never_invents_components():
    assert parse_date("2014-09") == ("2014-09", "month")
    assert parse_date("1999") == ("1999", "year")
    assert parse_date("2013-04-07") == ("2013-04-07", "day")
    assert parse_date("2013-02-31") == ("2013-02", "month")
    assert parse_date("unknown") is None
    assert parse_date("") is None


def test_date_gap_uses_smallest_possible_distance():
    assert date_gap_days("2013-04-07", "2013-04-10") == 3
    assert date_gap_days("2013", "2013-12-31") == 0
    assert date_gap_days("2013-04", "2013-05-02") == 2
    assert date_gap_days("2001", "2003") == 366


def test_has_japanese():
    assert has_japanese("進撃") and has_japanese("ナルト") and not has_japanese("Naruto")
