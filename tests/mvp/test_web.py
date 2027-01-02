"""Exercise the real HTML and write boundary against an isolated synthetic snapshot."""

import gzip
import io
import json
import re
import sqlite3
from contextlib import closing
from html import unescape
from urllib.parse import parse_qs, urlsplit
from xml.sax.saxutils import escape

import pytest

from anime_poc.catalog import entity_id
from anime_project import library, queries, release, web
from anime_project.web import create_app


def entry_id(sid):
    return entity_id([("wikidata", sid)])


def form(client, sid="Q2", **updates):
    page = client.get(f"/anime/{entry_id(sid)}")
    assert page.status_code == 200
    return {
        **hidden(page.text.split("<h1", 1)[1]),
        "action": "save",
        "seen": "2",
        "state": "watching",
        **updates,
    }


def hidden(text):
    return dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', text))


@pytest.fixture
def client(small_release):
    app = create_app(small_release)
    app.testing = True
    return app.test_client()


def test_home_detail_source_navigation_and_empty(client):
    home = client.get("/")
    assert home.status_code == 200
    assert '<html lang="es">' in home.text
    assert 'lang="ja">架空の軌道' in home.text
    assert 'aria-label="T2, Órbitas, temporada 2"' in home.text
    assert "Aún no guardaste" in client.get("/list").text
    assert "Sin coincidencias" in client.get("/?q=absent").text
    assert "Fichas por formato" in client.get("/about").text
    assert "Wikidata" in client.get("/about").text
    assert "Temporada 2" in client.get("/?q=orbitas+t2").text
    assert "Temporada 1" not in client.get("/?q=orbitas+t2").text
    series = client.get(f"/anime/{entry_id('Q1')}?q=orbitas")
    assert "Elegir temporada" in series.text
    assert "21 episodios en la serie" in series.text
    assert "Registrar progreso" not in series.text and "Añadir a mi lista" not in series.text
    assert "Continuidad" in series.text and "Las órbitas" in series.text
    assert f"/anime/{entry_id('Q4')}?q=orbitas" in series.text
    assert "P8345/label@es" in series.text
    season = client.get(f"/anime/{entry_id('Q3')}?q=orbitas&kind=season&year=2024")
    assert "Temporada 2" in season.text and "9 episodios" in season.text
    assert "21 episodios" not in season.text
    assert "enero de 2024" in season.text and "1 de enero" not in season.text
    assert "P179/P1545" in season.text and "CC0 1.0" in season.text
    assert "Wikidata Q3" in season.text
    assert "Vínculo de la serie" in season.text
    assert 'href="/?q=orbitas&amp;kind=season&amp;year=2024"' in season.text
    assert "Sin total confirmado" in client.get(f"/anime/{entry_id('Q4')}").text


def test_http_policies_static_resources_and_untrusted_markup(client):
    page = client.get("/")
    assert "HttpOnly" in page.headers["Set-Cookie"] and "SameSite=Strict" in page.headers["Set-Cookie"]
    assert page.headers["Cache-Control"] == "no-store"
    assert page.headers["Referrer-Policy"] == "same-origin"
    assert "form-action 'self'" in page.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in page.headers["Content-Security-Policy"]
    assert page.headers["X-Content-Type-Options"] == "nosniff"
    assert "https:" not in page.text
    assert client.get("/static/app.css").mimetype == "text/css"
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/favicon.ico").status_code == 204
    for response in (
        page,
        client.get(f"/anime/{entry_id('Q7')}"),
        client.get("/", query_string={"q": '"><script>evil</script>'}),
    ):
        assert "<script>" not in response.text
        assert "&lt;script&gt;" in response.text


@pytest.mark.parametrize(
    "path,code",
    [
        ("/?state=watching", 400),
        ("/?page=-1", 400),
        ("/?year=%27", 400),
        ("/list?kind=x", 400),
        ("/?q=" + "a" * (queries.MAX_QUERY + 1), 400),
        ("/?q=a%00b", 400),
        ("/anime/123", 404),
        ("/missing", 404),
        ("/static/../web.py", 404),
        ("/list/ani_aaaaaaaaaaaa", 405),
    ],
)
def test_invalid_queries_and_methods_are_explained(client, path, code):
    result = client.get(path)
    assert result.status_code == code
    assert "Volver al catálogo" in result.text


@pytest.mark.parametrize(
    "host", ["bad.test", "localhost.bad.test", "127.0.0.1.bad", "10.0.0.1", "localhost."]
)
def test_unknown_hosts_are_not_trusted(client, host):
    assert client.get("/", headers={"Host": host}).status_code == 400


def test_reject_foreign_requests_even_with_token_and_missing_tokens(client):
    url = f"/list/{entry_id('Q2')}"
    valid = form(client)
    for headers in (
        {"Origin": "https://bad.test"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "http://localhost:4444"},
    ):
        assert client.post(url, data=valid, headers=headers).status_code == 403
    for token in ("", "bad", "拒否"):
        assert client.post(url, data={**valid, "csrf": token}).status_code == 403
    assert client.post(url, json=valid).status_code == 400
    assert client.post(url, data={**valid, "payload": "x" * 17000}).status_code == 413
    assert client.application.test_client().post(url, data=valid).status_code == 403
    assert "Aún no guardaste" in client.get("/list").text


@pytest.mark.parametrize(
    "changes",
    [
        {"seen": "-1"},
        {"seen": "13"},
        {"seen": "1e1"},
        {"seen": "1.5"},
        {"seen": "9999999"},
        {"seen": "０"},
        {"seen": ""},
        {"state": "bad"},
        {"state": "planned"},
        {"action": "bogus"},
    ],
)
def test_invalid_progress_keeps_empty_library(client, changes):
    reply = client.post(f"/list/{entry_id('Q2')}", data=form(client, **changes))
    assert reply.status_code == 400
    assert "Aún no guardaste" in client.get("/list").text


def test_missing_seen_and_fingerprint_are_not_silent_edits(client):
    url = f"/list/{entry_id('Q2')}"
    invalid = form(client)
    del invalid["seen"]
    assert client.post(url, data=invalid).status_code == 400
    assert client.post(url, data=form(client, edition="")).status_code == 409
    assert client.post("/list/bad", data=form(client)).status_code == 404
    assert "Aún no guardaste" in client.get("/list").text


def test_post_redirect_get_replay_restart_and_removal(client, small_release):
    eid = entry_id("Q2")
    url = f"/list/{eid}"
    initial = form(client)
    response = client.post(
        url + "?origin=list&q=orbitas&next=//bad.test",
        data=initial,
        headers={"Origin": "http://localhost", "Sec-Fetch-Site": "same-origin"},
    )
    assert response.status_code == 303
    redirect = urlsplit(response.location)
    assert not redirect.netloc and redirect.path == f"/anime/{eid}"
    assert parse_qs(redirect.query) == {"origin": ["list"], "q": ["orbitas"]}
    assert "Progreso guardado" in client.get(response.location).text
    assert client.post(url, data=initial).status_code == 409
    assert "2 / 12 ep." in client.get("/list?state=watching").text
    old = form(client, action="advance", return_page="results")
    response = client.post(url + "?origin=list", data=old)
    assert response.location == f"/list#row-{eid}"
    assert client.post(url, data=old).status_code == 409
    assert "3 / 12 ep." in client.get("/list").text
    release.prepare(small_release, offline=True)
    fresh = create_app(small_release).test_client()
    assert "3 / 12 ep." in fresh.get("/list").text
    assert fresh.post(url, data=old).status_code == 403
    mark = form(fresh, state="completed", seen="3")
    done = fresh.post(url, data=mark, follow_redirects=True)
    assert "Marcado como completado" in done.text and "12 / 12 ep." in done.text
    remove = form(fresh, action="remove")
    assert fresh.post(url, data=remove).status_code == 400
    assert fresh.post(url, data={**remove, "confirm": "yes"}).status_code == 303
    assert "Aún no guardaste" in fresh.get("/list").text


def test_plan_from_search_and_advance_leaves_planned_filter(client):
    eid = entry_id("Q4")
    url = f"/list/{eid}"
    data = form(client, "Q4", action="plan", return_page="results")
    result = client.post(url + "?q=light", data=data)
    assert result.location == f"/?q=light#row-{eid}"
    assert "Por ver" in client.get("/list?state=planned").text
    advance = form(client, "Q4", action="advance", return_page="results")
    result = client.post(url + "?origin=list&state=planned", data=advance)
    assert result.location == "/list?state=planned"
    assert "Sin coincidencias" in client.get(result.location).text
    assert "1 ep." in client.get("/list?state=watching").text


def test_storage_failure_does_not_leak_paths(client, monkeypatch):
    def fail(_root):
        raise sqlite3.OperationalError("/private/user/library")

    monkeypatch.setattr(library, "connect", fail)
    response = client.get("/")
    assert response.status_code == 503
    assert "/private" not in response.text and "base local" in response.text


def test_remove_detached_record_requires_confirmation(client, records, small_release):
    eid = entry_id("Q2")
    url = f"/list/{eid}"
    assert client.post(url, data=form(client)).status_code == 303
    with closing(library.connect(small_release)) as db, db:
        db.execute("UPDATE tracking SET ordinal=8 WHERE id=?", (eid,))
    listing = client.get("/list")
    assert "cambió de alcance" in listing.text and "2 episodios vistos" in listing.text
    assert "Conservamos el registro anterior" in client.get(f"/anime/{eid}").text
    fields = hidden(listing.text.split('class="retired"', 1)[1])
    assert client.post(url, data=fields).status_code == 400
    assert client.post(url, data={**fields, "confirm": "yes"}).status_code == 303
    assert "Aún no guardaste" in client.get("/list").text


def test_series_discrepancies_preserve_original_facts_and_precision(client, records, small_release):
    from conftest import fact, work

    records["Q1"] = work(
        "Q1", "Orbits", date="2022", total=20, extra=[fact("end_date", "2023", "P582", "year")]
    )
    report = release.prepare(small_release)
    assert report["cautions"] == {"season_after_end": 1, "season_episode_sum": 1}
    series = client.get(f"/anime/{entry_id('Q1')}")
    assert "Final según Wikidata" in series.text and "fechas posteriores" in series.text
    assert "suman más episodios" in series.text
    assert 'datetime="2023">2023</time>' in series.text and "enero de 2024" in series.text
    child = client.get(f"/anime/{entry_id('Q3')}")
    assert "final declarado de la serie" in child.text and "Final según Wikidata" not in child.text
    records["Q1"] = work(
        "Q1", "Orbits", date="2022-11", total=21, extra=[fact("end_date", "2024", "P582", "year")]
    )
    assert release.prepare(small_release)["cautions"] == {"season_before_start": 1}
    records["Q3"].attributes.append(fact("end_date", "2025-01", "P582", "month"))
    assert release.prepare(small_release)["cautions"] == {"season_before_start": 1, "season_after_end": 1}


def undo(page):
    """Press the button of the notice, as a browser would."""
    notice = page.text.split('class="notice"', 1)[1].split("</form>", 1)[0]
    return unescape(re.search(r'action="([^"]+)"', notice)[1]), hidden(notice)


def test_every_change_can_be_undone_once_and_only_while_it_is_the_last(client):
    url = f"/list/{entry_id('Q2')}"
    added = client.post(url, data=form(client, action="plan"), follow_redirects=True)
    client.post(undo(added)[0], data=undo(added)[1])
    assert "Aún no guardaste" in client.get("/list").text
    details = {
        "score": "8.5",
        "started": "2022-10",
        "finished": "",
        "rewatches": "1",
        "state": "paused",
        "seen": "4",
    }
    client.post(url, data=form(client, **details), follow_redirects=True)
    advanced = client.post(url, data=form(client, action="advance"), follow_redirects=True)
    target, data = undo(advanced)
    back = client.post(target, data=data, follow_redirects=True)
    assert "Cambio deshecho" in back.text and "En pausa" in back.text and "4 / 12 ep." in back.text
    assert "Nota 8.5" in back.text and 'value="2022-10"' in back.text
    assert ">Deshacer<" not in back.text
    assert client.post(target, data=data).status_code == 409
    removed = client.post(url, data=form(client, action="remove", confirm="yes"), follow_redirects=True)
    target, data = undo(removed)
    client.post(target, data=data)
    assert "4 / 12 ep." in client.get("/list").text and "Nota 8.5" in client.get("/list").text


def test_removing_a_record_without_an_entry_does_not_offer_an_impossible_undo(client, small_release):
    client.post(f"/list/{entry_id('Q2')}", data=form(client))
    client.get("/")
    with closing(library.connect(small_release)) as db, db:
        db.execute("UPDATE tracking SET id='ani_aaaaaaaaaaaa'")
    fields = hidden(client.get("/list").text.split('class="retired"', 1)[1])
    page = client.post("/list/ani_aaaaaaaaaaaa", data={**fields, "confirm": "yes"}, follow_redirects=True)
    assert "Se quitó de tu lista" in page.text or "Aún no guardaste" in page.text
    assert ">Deshacer<" not in client.get("/list").text


@pytest.mark.parametrize(
    "changes", [{"score": "11"}, {"score": "8.55"}, {"score": "x"}, {"rewatches": "-1"}, {"started": "ayer"}]
)
def test_wrong_details_are_explained(client, changes):
    valid = {"score": "8", "started": "", "finished": "", "rewatches": "0"}
    reply = client.post(f"/list/{entry_id('Q2')}", data=form(client, **{**valid, **changes}))
    assert reply.status_code == 400 and "Aún no guardaste" in client.get("/list").text


def test_home_offers_to_continue_and_comes_back_home(client):
    assert "Seguir viendo" not in client.get("/").text
    client.post(f"/list/{entry_id('Q2')}", data=form(client))
    home = client.get("/")
    assert "Seguir viendo" in home.text and "2 de 12 episodios vistos" in home.text
    assert "Seguir viendo" not in client.get("/?q=orbits").text
    fields = hidden(home.text.split('class="resume"', 1)[1].split("</form>", 1)[0])
    reply = client.post(f"/list/{entry_id('Q2')}", data={**fields, "action": "advance"})
    assert reply.location == "/"
    assert "3 de 12 episodios vistos" in client.get("/").text


# Import


def send(client, content, name="animelist.xml", **fields):
    client.get("/import")
    with client.session_transaction() as session:
        token = session["csrf"]
    data = {"csrf": token, "file": (io.BytesIO(content), name), **fields}
    return client.post("/import", data=data, content_type="multipart/form-data")


def listing(*rows):
    fields = (
        "series_animedb_id",
        "series_title",
        "series_type",
        "series_episodes",
        "my_watched_episodes",
        "my_status",
    )
    body = "".join(
        "<anime>"
        + "".join(f"<{f}>{escape(str(v))}</{f}>" for f, v in zip(fields, r, strict=True))
        + "</anime>"
        for r in rows
    )
    return f"<myanimelist>{body}</myanimelist>".encode()


ROWS = [(1, "Orbits II", "TV", 9, 4, "Watching"), (2, "Nowhere <b>", "TV", 12, 5, "On-Hold")]


def test_import_preview_confirm_resolve_and_export(client):
    assert "Importar una lista" in client.get("/import").text
    assert client.get("/import/preview").location == "/import"
    reply = send(client, gzip.compress(listing(*ROWS, ROWS[0])))
    assert reply.location == "/import/preview?repeated=1"
    preview = client.get(reply.location)
    assert "Todavía no se ha guardado nada" in preview.text and "1 estaba repetida" in preview.text
    assert "Aún no guardaste" in client.get("/list").text
    assert "sin confirmar" in client.get("/import").text
    pending = client.get("/import/preview?show=pending").text
    assert "Nowhere &lt;b&gt;" in pending and "No hay ninguna ficha" in pending
    done = client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm"})
    assert done.location == "/import/pending"
    page = client.get(done.location)
    assert "1 añadida, 1 por identificar" in page.text and "Nowhere &lt;b&gt;" in page.text
    assert (
        client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm"}).status_code == 409
    )
    mine = client.get("/list").text
    assert "4 / 9 ep." in mine and "por identificar" in mine
    number = re.search(r'href="(/import/pending/\d+)"', page.text)[1]
    search = client.get(number + "?q=orbitas")
    assert "Elige una de sus temporadas" in search.text and "5" in search.text
    fields = {**hidden(search.text), "action": "link", "entry": entry_id("Q2")}
    assert client.post(number, data=fields).status_code == 303
    assert "No queda nada por identificar" in client.get("/import/pending").text
    assert "5 / 12 ep." in client.get("/list").text
    export = client.get("/export")
    assert export.mimetype == "application/json" and "attachment" in export.headers["Content-Disposition"]
    again = send(client, export.data, "mine.json")
    assert "Sin novedades" in client.get(again.location).text


def test_import_conflict_asks_and_cancel_discards(client):
    client.post(f"/list/{entry_id('Q3')}", data=form(client, "Q3", seen="2"))
    preview = client.get(send(client, listing(ROWS[0])).location)
    assert "Ya las cambiaste aquí" in preview.text and 'value="keep" checked' in preview.text
    assert (
        client.post("/import/confirm", data={**hidden(preview.text), "action": "cancel"}).location
        == "/import"
    )
    assert client.get("/import/preview").location == "/import"
    preview = client.get(send(client, listing(ROWS[0])).location)
    client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm", "policy": "replace"})
    assert "4 / 9 ep." in client.get("/list").text


def test_import_discards_and_recovers_a_pending_work(client):
    preview = client.get(send(client, listing(ROWS[1])).location)
    client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm"})
    number = re.search(r'href="(/import/pending/\d+)"', client.get("/import/pending").text)[1]
    token = {"csrf": hidden(client.get(number).text)["csrf"]}
    client.post(number, data={**token, "action": "ignore"})
    assert "Nowhere" in client.get("/import/pending?show=ignored").text
    client.post(number, data={**token, "action": "restore"})
    assert "Nowhere" in client.get("/import/pending").text
    assert client.post(number, data={**token, "action": "link", "entry": entry_id("Q1")}).status_code == 400
    assert (
        client.post(number, data={**token, "action": "link", "entry": "ani_000000000000"}).status_code == 409
    )
    assert client.get("/import/pending/999").location == "/import/pending"


def test_import_refuses_bad_files_foreign_requests_and_large_uploads(client):
    bad = send(client, b"<!DOCTYPE x [<!ENTITY a 'b'>]><myanimelist/>")
    assert bad.status_code == 400 and "entidades" in bad.text and 'aria-invalid="true"' in bad.text
    assert send(client, b"").status_code == 400
    large = send(client, b"<" * (web.UPLOAD + 1))
    assert large.status_code == 413 and "8 MB" in large.text and 'href="/import"' in large.text
    assert send(client, listing(ROWS[0]), csrf="bad").status_code == 403
    data = {"csrf": "x", "file": (io.BytesIO(listing(ROWS[0])), "a.xml")}
    foreign = {"Origin": "https://bad.test"}
    assert (
        client.post("/import", data=data, headers=foreign, content_type="multipart/form-data").status_code
        == 403
    )
    assert client.post("/import", data={"csrf": "x"}).status_code == 400
    assert client.post("/import/confirm", data={"token": "x"}).status_code == 403
    url = f"/list/{entry_id('Q2')}"
    assert client.post(url, data=form(client), content_type="multipart/form-data").status_code == 400
    assert client.get("/import/preview").location == "/import"
    for path in (
        "/import/preview?show=zzz&page=-4",
        "/import/pending?page=99999999",
        "/import/pending?show=x",
    ):
        assert client.get(path).status_code in (200, 303)


def test_lists_of_a_normal_size_arrive_whole(client):
    """Over HTTP, with files larger than the limit of the other forms."""
    rows = [(n, f"Invented work number {n}", "TV", 12, 3, "Watching") for n in range(1, 2001)]
    for content in (listing(*rows[:60]), listing(*rows), gzip.compress(listing(*rows), 0)):
        reply = send(client, content)
        assert reply.status_code == 303, len(content)
    preview = client.get(reply.location).text
    assert "2.000 obras" in preview
    client.post("/import/confirm", data={**hidden(preview), "action": "confirm"})
    exported = client.get("/export").data
    assert len(exported) > 100_000
    again = send(client, exported, "mine.json")
    assert again.status_code == 303 and "2.000 sin identificar" in client.get(again.location).text


def test_undoing_a_removal_never_moves_the_progress_to_another_season(client, small_release):
    client.post(f"/list/{entry_id('Q2')}", data=form(client, seen="7"))
    with closing(library.connect(small_release)) as db, db:
        db.execute("UPDATE tracking SET ordinal=8")  # the record is of a season that is no longer that one
        revision = db.execute("SELECT revision FROM tracking").fetchone()[0]
    token = hidden(client.get("/import").text)["csrf"]
    data = {"csrf": token, "action": "remove", "confirm": "yes", "revision": revision}
    removed = client.post(f"/list/{entry_id('Q2')}", data=data, follow_redirects=True)
    assert removed.status_code == 200 and "Deshacer" not in removed.text


def test_an_edit_after_the_preview_is_not_overwritten(client):
    client.post(f"/list/{entry_id('Q3')}", data=form(client, "Q3", seen="2"))
    preview = client.get(send(client, listing(ROWS[0])).location)
    client.post(f"/list/{entry_id('Q3')}", data=form(client, "Q3", seen="9", state="completed", score="9"))
    data = {**hidden(preview.text), "action": "confirm", "policy": "replace"}
    refused = client.post("/import/confirm", data=data)
    assert refused.status_code == 409 and 'href="/import/preview"' in refused.text
    assert "9 / 9 ep." in client.get("/list").text
    preview = client.get("/import/preview")
    client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm", "policy": "replace"})
    assert "4 / 9 ep." in client.get("/list").text


def test_a_season_outside_the_filters_is_not_called_unknown(client):
    unknown = "no está identificada"
    assert unknown in client.get("/?q=orbitas+t7").text
    filtered = client.get("/?q=orbitas+t2&year=2022").text
    assert unknown not in filtered and "La temporada 2 no cumple estos filtros" in filtered
    client.post(f"/list/{entry_id('Q2')}", data=form(client))
    mine = client.get("/list?q=orbitas+t2").text
    assert unknown not in mine and "La temporada 2 no está en tu lista" in mine


def test_an_unknown_state_is_asked_and_never_chosen_for_the_viewer(client):
    preview = client.get(send(client, listing((9, "Orbits II", "TV", 9, 4, "Rewatching"))).location)
    client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm"})
    number = re.search(r'href="(/import/pending/\d+)"', client.get("/import/pending").text)[1]
    page = client.get(number + "?q=orbits").text
    select = page.split('name="state"', 1)[1].split("</select>", 1)[0]
    assert '<option value="">Elige un estado</option>' in select and "selected" not in select
    assert "required" in select.split(">", 1)[0]


def test_numbers_beyond_the_database_are_not_an_error(client):
    huge = f"/import/pending/{10**30}"
    assert client.get(huge).status_code == 404
    assert client.post(huge, data={"csrf": hidden(client.get("/import").text)["csrf"]}).status_code == 404


def test_an_entry_with_fewer_episodes_is_named_but_not_offered(client):
    exported = client.get("/export").json
    row = {
        "wikidata": "Q2",
        "title": "x",
        "kind": "season",
        "series": "Q1",
        "ordinal": 1,
        "state": "watching",
        "seen": 30,
    }
    content = json.dumps({**exported, "entries": [row]}).encode()
    preview = client.get(send(client, content, "mine.json").location)
    client.post("/import/confirm", data={**hidden(preview.text), "action": "confirm"})
    page = client.get("/import/pending").text
    assert "más episodios vistos" in page and "Es esta" not in page
    assert f'href="/anime/{entry_id("Q2")}"' in page and "12 episodios" in page
