"""Exercise the real HTML and write boundary against an isolated synthetic snapshot."""

import re
import sqlite3
from contextlib import closing
from urllib.parse import parse_qs, urlsplit

import pytest

from anime_poc.catalog import entity_id
from anime_project import library, queries, release
from anime_project.web import create_app


def entry_id(sid):
    return entity_id([("wikidata", sid)])


def form(client, sid="Q2", **updates):
    page = client.get(f"/anime/{entry_id(sid)}")
    assert page.status_code == 200
    inputs = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', page.text))
    return {**inputs, "action": "save", "seen": "2", "state": "watching", **updates}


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
    assert 'aria-label="T2 · Órbitas, temporada 2"' in home.text
    assert "Aún no guardaste" in client.get("/list").text
    assert "Sin coincidencias" in client.get("/?q=absent").text
    assert "Fichas por formato" in client.get("/about").text
    assert "Wikidata" in client.get("/about").text
    assert "Temporada 2" in client.get("/?q=orbitas+t2").text
    assert "Temporada 1" not in client.get("/?q=orbitas+t2").text
    series = client.get(f"/anime/{entry_id('Q1')}?q=orbitas")
    assert "Elegir temporada" in series.text
    assert "21 episodios en la serie" in series.text
    assert "Registrar progreso" not in series.text
    assert "Continuidad" in series.text and "Las órbitas" in series.text
    assert f"/anime/{entry_id('Q4')}?q=orbitas" in series.text
    assert "P8345/label@es" in series.text
    season = client.get(f"/anime/{entry_id('Q3')}?q=orbitas&kind=season&year=2024")
    assert "Temporada 2" in season.text and "9 episodios" in season.text
    assert "21 episodios" not in season.text
    assert "enero de 2024" in season.text and "1 de enero" not in season.text
    assert "P179/P1545" in season.text and "CC0 1.0" in season.text
    assert "Wikidata · Q3" in season.text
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
    fields = dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', listing.text))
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
