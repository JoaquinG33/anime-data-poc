"""What the interface draws by itself, and the promises made about it: own, repeatable and tied to the data."""

import os
import re
import subprocess
import sys
from contextlib import closing
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

import pytest

from anime_poc.catalog import entity_id
from anime_project import art, discovery, library, presentation, web
from anime_project.web import create_app

STATIC = Path(web.__file__).parent / "static"


def eid(sid):
    return entity_id([("wikidata", sid)])


def row(title="Orbits", japanese="架空の軌道", **more):
    base = {"id": "ani_0123456789ab", "parent": None, "ordinal": None, "genre": None}
    return {**base, "title": title, "japanese": japanese, **more}


@pytest.fixture
def client(small_release):
    app = create_app(small_release)
    app.testing = True
    return app.test_client()


@pytest.fixture
def db(small_release):
    library.initialize(small_release)
    with closing(library.connect(small_release)) as connection:
        yield connection


def drawn(*marks):
    """The marks as XML: a broken drawing would not parse."""
    return ElementTree.fromstring("<svg>" + "".join(map(str, marks)) + "</svg>")


# Drawings


@pytest.mark.parametrize("genre", [None, *(words[0] for _, words in art.GENRES)])
def test_cards_are_valid_and_carry_nothing_from_outside(genre):
    item = row(genre=genre)
    marks = str(art.card(item)) + str(art.card(item, 1440, 640, title=False))
    drawn(marks)
    # The policy of the pages forbids inline styles, and a drawing of ours needs no picture or address.
    assert not re.search(r"style=|<image|href|url\(|http|<script|nan|inf", marks)
    assert art.look(item)["motif"] in art.MOTIFS


def test_drawings_are_the_same_in_another_process():
    code = (
        "import hashlib; from anime_project import art;"
        "r={'id':'ani_0123456789ab','parent':None,'ordinal':2,'genre':'aventura','title':'Orbits','japanese':'架空の軌道'};"
        "t=str(art.look(r))+art.card(r)+art.sky(3)+str(art.flakes(1))+art.scene('peaks','x');"
        "print(hashlib.sha256(t.encode()).hexdigest())"
    )
    found = set()
    for seed in ("1", "2"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONUTF8": "1"}
        found.add(
            subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, check=True).stdout
        )
    assert len(found) == 1


def test_names_are_escaped_and_cut_without_losing_characters():
    nasty = row(title='A <script>alert("1")</script> & B', japanese=None)
    assert "<script" not in art.card(nasty)
    drawn(art.card(nasty))
    for name in (
        "進撃の巨人",
        "魔術を極めて旅に出た転生エルフ、持て余した寿命で生ける伝説となる",
        "ー",
        "A",
        "NARUTO -ナルト-",
    ):
        text = "".join(
            node.text or "" for node in drawn(art.card(row(japanese=name))).iter() if node.tag == "text"
        )
        assert text.replace(" ", "").rstrip("…")
        assert not any(line.startswith("ー") for line in art._lines(name, 4)[1:])


def test_seasons_share_the_drawing_and_change_its_colours():
    seasons = [row(id=f"ani_{n:012x}", parent="ani_0123456789ab", ordinal=n) for n in (1, 2, 3)]
    looks = [art.look(s) for s in seasons]
    assert len({(x["seed"], x["palette"], x["motif"]) for x in looks}) == 1
    assert len({x["turn"] for x in looks}) == 3
    assert len({str(art.card(s, title=False)) for s in seasons}) == 1


def test_lettering_translates_nothing():
    assert art.lettering_only(row(japanese=None)) is None
    shown = re.sub(
        "<[^>]+>", "", art.lettering_only(row())
    )  # a vertical title has one element for each character
    assert shown == "架空の軌道"
    assert (
        art.lettering(row(title="Orbits, season 2", japanese="架空の軌道 第2期", ordinal=2)) == "架空の軌道"
    )


def test_the_relief_is_made_of_premieres():
    years = [2000, 2001, 2002]
    flat, peak = (
        {(y, 1): n for y, n in zip(years, counts, strict=True)} for counts in ((5, 5, 5), (5, 50, 5))
    )
    assert art.relief(flat, years, 1) != art.relief(peak, years, 1)
    assert set(re.findall(r'class="([^"]+)"', art.relief(peak, years, 1))) == {
        "far-0",
        "far-1",
        "far-2",
        "far-3",
    }


# Progress


@pytest.mark.parametrize(
    "state, seen, total, part",
    [
        (None, 0, 12, 0),
        ("planned", 0, 12, 0),
        ("watching", 6, 12, 50),
        ("watching", 1, 1000, 3),  # something is visible from the first episode
        ("watching", 999, 1000, 99),  # and only the whole is painted whole
        ("dropped", 6, 12, 50),
        ("completed", 0, None, 100),
        ("watching", 6, None, None),  # part of an unknown total is unknown
    ],
)
def test_paint_follows_the_record(state, seen, total, part):
    assert presentation.paint(state, seen, total) == part


def test_every_amount_of_paint_has_its_class():
    rules = (STATIC / "paint.css").read_text(encoding="utf-8")
    assert all(
        f".p{n}{{" in rules.replace(" ", "") and f".f{n}{{" in rules.replace(" ", "") for n in range(101)
    )


def test_gaps_in_the_numbering_are_shown():
    seasons = [{"ordinal": n} for n in (2, 3, 7)]
    assert presentation.gaps(seasons) == {2: "1", 7: "4 a 6"}
    assert presentation.gaps([{"ordinal": 1}, {"ordinal": 2}]) == {}


def test_marking_an_episode_says_so_beside_the_work_and_paints_it(client):
    page = client.get(f"/anime/{eid('Q2')}").text
    data = dict(re.findall(r'<input type="hidden" name="(csrf|revision|edition)" value="([^"]*)"', page))
    url = re.search(r'<form[^>]+action="([^"]+)"[^>]*aria-label="Guardar', page)[1]
    answer = client.post(
        url, data={**data, "action": "save", "state": "watching", "seen": "3", "return_page": "entry"}
    )
    page = client.get(answer.location).text
    tracker = page.split('id="tracking"', 1)[1].split("</section>", 1)[0]
    assert 'class="notice"' in tracker and page.count('class="notice"') == 1
    assert re.search(r'class="stage work [^"]*\bp25 moved f0\b', page)
    assert "p25" in client.get("/").text and "p25" in client.get("/list").text
    # The animation belongs to the change, not to the page.
    assert "moved" not in client.get(f"/anime/{eid('Q2')}").text


# Collections


def press(client, sid, label, page=None):
    """Send the form of an entry as the browser would, with all that it carries."""
    page = page or client.get(f"/anime/{eid(sid)}").text
    form = re.search(rf'<form[^>]*aria-label="{re.escape(label)}[^"]*".*?</form>', page, re.DOTALL)[0]
    data = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', form))
    return client.post(f"/list/{eid(sid)}", data=data, follow_redirects=True).text


def tracker(page):
    return re.search(r'<section class="tracker.*?</section>', page, re.DOTALL)[0]


def test_a_film_is_seen_or_not_and_never_counted_in_episodes(client, db):
    page = press(client, "Q5", "Ya vista")
    saved = db.execute("SELECT state,seen FROM tracking WHERE id=?", (eid("Q5"),)).fetchone()
    assert tuple(saved) == ("completed", 1)
    assert "ep." not in tracker(page) and "moved f0" in page and " p100 " in page
    assert "episodios vistos" not in client.get("/list").text
    press(client, "Q5", "Deshacer", page)
    assert db.execute("SELECT count(*) FROM tracking").fetchone()[0] == 0
    press(client, "Q5", "Guardar")
    assert "Marcar como vista" in tracker(client.get(f"/anime/{eid('Q5')}").text)
    press(client, "Q5", "Avanzar")
    assert db.execute("SELECT state FROM tracking").fetchone()[0] == "completed"


def test_what_is_not_released_cannot_be_marked_by_accident(client, db, monkeypatch):
    monkeypatch.setitem(client.application.jinja_env.filters, "future", lambda value: value == "2001-01-01")
    page = tracker(client.get(f"/anime/{eid('Q5')}").text)
    assert (
        "Añadir a mi lista" in page and "Se estrena el 1 de enero de 2001." in page and "Ya la vi" not in page
    )
    page = tracker(press(client, "Q5", "Guardar"))
    assert "Marcar" not in page and "Corregir el registro" in page  # the source may be wrong


def test_the_end_of_a_season_leads_to_the_next_one(client):
    client.get("/")
    page = press(client, "Q2", "Guardar")
    form = re.search(r'<form class="frames".*?</form>', page, re.DOTALL)[0]
    data = {**dict(re.findall(r'type="hidden" name="([^"]+)" value="([^"]*)"', form)), "seen": "12"}
    page = tracker(client.post(f"/list/{eid('Q2')}", data=data, follow_redirects=True).text)
    assert 'class="fin"' in page and "Seguir con la temporada 2" in page and eid("Q3") in page


def test_colour_means_seen_once_a_series_is_on_the_list(client):
    series = f"/anime/{eid('Q1')}"
    assert 'class="lines"' not in client.get(series).text
    press(client, "Q2", "Guardar")
    page = client.get(series).text
    assert page.count('class="lines"') == 3 and 'class="paint"' not in page.split("Ficha técnica")[0]


@pytest.mark.parametrize(
    "seasons,part",
    [([(None, 0, 9)] * 2, 100), ([("completed", 9, 9), (None, 0, 9)], 50), ([("completed", 9, 9)] * 2, 100),
     ([("completed", 9, 9)] * 30 + [("watching", 8, 9)], 99), ([("planned", 0, 9), ("watching", 5, None)], 0)],
)  # fmt: skip
def test_a_series_takes_its_colour_from_its_seasons(seasons, part):
    rows = [dict(zip(("state", "seen", "episodes"), s, strict=True)) for s in seasons]
    assert presentation.paint_series(rows) == part


def test_genres_are_said_once_and_in_one_language():
    facts = [
        {"qualifier": q, "value": v, "lang": lang}
        for q, v, lang in [
            ("Q1107", "anime", "es"),
            ("Q101240583", "psychological anime and manga", "en"),
            ("Q999", "anime y manga de aviones", "es"),
            ("Q15712918", "adventure anime and manga", "en"),
            ("Q319221", "cine de aventuras", "es"),
        ]
    ]
    assert presentation.genre_names(facts) == [
        {"name": "Aventura", "lang": None, "via": "aventura"},
        {"name": "Psicológico", "lang": None, "via": None},
        {"name": "Aviones", "lang": "es", "via": None},
    ]
    classes = [c for names in presentation.GENRE_NAMES.values() for c in names.split()]
    assert len(classes) == len(set(classes))


def test_the_longest_word_decides_the_size_of_a_title():
    assert presentation.size_of("Akira") == "xl"
    assert presentation.size_of("Neon Genesis Evangelion") == "l word-9"
    assert presentation.size_of("x" * 30) == "l word-22"
    assert (
        presentation.size_of("機動戦士ガンダム水星の魔女") == "xl"
    )  # Japanese breaks between any two characters


def test_seasons_of_the_year():
    assert discovery.Season.of(date(2027, 1, 2)) == discovery.Season(2027, 1)
    assert discovery.Season.of(date(2026, 12, 31)).move(1) == discovery.Season(2027, 1)
    assert discovery.Season(2027, 1).move(-1) == discovery.Season(2026, 4)


def test_collections_only_contain_what_the_source_says(client, db):
    shelf = discovery.collection(db, "studio/Q60", 1, date(2027, 1, 2))
    assert (shelf.title, [r["id"] for r in shelf.rows]) == ("Estudio ficticio", [eid("Q1")])
    today = discovery.collection(db, "today", 1, date(2030, 10, 5))
    assert {r["premiere"] for r in today.rows} == {"2022-10-05"}
    # A year, or a month, is not a day: those works have no anniversary.
    assert discovery.collection(db, "today", 1, date(2030, 1, 1)).total == 1
    assert client.get("/collection/studio/Q60").status_code == 200
    for bad in ("studio/Q999", "genre/none", "length/none", "studio/60", "other", "today/more", "genre/../x"):
        assert client.get(f"/collection/{bad}").status_code == 404


def test_the_way_back_to_a_collection_is_kept_and_checked(client):
    entry = f"/anime/{eid('Q1')}"
    assert 'href="/collection/studio/Q60"' in client.get(f"{entry}?via=studio/Q60").text
    for bad in ("//evil.example", "https://evil.example", "studio/Q60/../../list"):
        page = client.get(entry, query_string={"via": bad})
        assert page.status_code == 200 and not re.search(r'(href|action)="[^"]*evil', page.text)
        assert "Volver al catálogo" in page.text


# Shell


def token(client):
    return re.search(r'name="csrf" value="([^"]+)"', client.get("/").text)[1]


def test_day_and_night_are_remembered_without_javascript(client):
    assert "data-theme" not in client.get("/").text
    answer = client.post(
        "/theme", data={"csrf": token(client), "theme": "dark", "next": "/list?state=planned"}
    )
    assert (answer.status_code, answer.location) == (303, "/list?state=planned")
    assert "HttpOnly" in answer.headers["Set-Cookie"] and "SameSite=Strict" in answer.headers["Set-Cookie"]
    assert '<html lang="es" data-theme="dark">' in client.get("/").text
    assert client.post("/theme", data={"theme": "dark"}).status_code in (400, 403)


@pytest.mark.parametrize(
    "target", ["//evil.example", "https://evil.example/", "/\\evil.example", "javascript:x", ""]
)
def test_the_theme_only_returns_to_this_site(client, target):
    answer = client.post("/theme", data={"csrf": token(client), "theme": "light", "next": target})
    assert answer.location == "/"


def test_pages_are_never_stored_and_fonts_always_are(client):
    home = client.get("/")
    assert home.headers["Cache-Control"] == "no-store"
    styles = re.search(r'href="(/static/app\.css\?v=[^"]+)"', home.text)[1]
    assert "immutable" in client.get(styles).headers["Cache-Control"]
    assert "immutable" in client.get("/static/fonts/murecho-latin.woff2").headers["Cache-Control"]
    assert client.get("/static/app.css").headers["Cache-Control"] == "no-store"
    assert client.get("/static/missing.css?v=1").headers["Cache-Control"] == "no-store"


def test_nothing_is_loaded_from_outside(client):
    for page in ("/", "/list", "/about", f"/anime/{eid('Q1')}", "/collection/studio/Q60", "/import"):
        text = client.get(page).text
        assert (
            " style=" not in text
            and "<style" not in text
            and not re.search(r'(src|srcset)="(https?:)?//', text)
        )
    styles = (STATIC / "app.css").read_text(encoding="utf-8")
    assert "@import" not in styles and "http" not in styles
    for name in re.findall(r'url\("([^"]+)"\)', styles):
        assert (STATIC / name).is_file()
    for family in ("DelaGothicOne", "Murecho"):
        assert (
            "SIL OPEN FONT LICENSE"
            in (STATIC / "fonts" / f"{family}-OFL.txt").read_text(encoding="utf-8").upper()
        )


def test_a_cover_needs_an_authorised_source(client, monkeypatch):
    """No source grants images today. When one does, every card already has a place for it."""
    assert presentation.cover({"id": "x"}) is None
    assert 'class="cover"' not in client.get("/").text
    monkeypatch.setitem(
        client.application.jinja_env.globals, "cover_of", lambda item: {"url": "/static/x.png", "credit": "X"}
    )
    page = client.get(f"/anime/{eid('Q1')}").text
    assert '<img class="cover" src="/static/x.png" alt=""' in page
