"""Run with a prepared catalogue. Copies only the public-data index, never a viewer's library."""

from __future__ import annotations

import argparse
import shutil
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit
from xml.sax.saxutils import escape

from playwright.sync_api import Page, expect, sync_playwright
from waitress import create_server, wasyncore

from anime_project import audit, library, release
from anime_project.web import UPLOAD, create_app

WIDTHS = (320, 360, 390, 768, 1024, 1440, 1920)


@contextmanager
def serve(root):
    channels = {}
    server = create_server(
        create_app(root),
        host="127.0.0.1",
        port=0,
        map=channels,
        asyncore_loop_timeout=1,
        max_request_body_size=4 * UPLOAD,
    )
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.effective_port}"
    finally:
        server.task_dispatcher.shutdown()
        # A browser may keep idle HTTP connections after closing its last page.
        wasyncore.close_all(channels)
        thread.join(timeout=5)
        assert not thread.is_alive(), "El servidor de prueba no se cerró"


def examples(path):
    with closing(audit.read_only(path)) as db:
        # Prefer a stable id. Fall back to another multi-season work after a catalogue change.
        selection = db.execute("""
          SELECT p.id, p.japanese, p.title, p.premiere, first.id AS first, second.id AS second,
                 first.episodes, second.episodes AS more, f.value AS alias
          FROM entry p JOIN entry first ON first.parent=p.id AND first.ordinal=1
          JOIN entry second ON second.parent=p.id AND second.ordinal=2
          JOIN fact f ON f.entity_id=p.id AND f.name LIKE 'title_%' AND f.lang='en'
          WHERE first.episodes>3 AND length(p.premiere)=10
          AND p.japanese IS NOT NULL AND p.title<>f.value AND length(f.value) BETWEEN 5 AND 70
          AND length(p.title)<80 AND length(p.japanese)<80
          ORDER BY (p.source_id='Q115792176') DESC, p.id, length(f.value) DESC LIMIT 1""").fetchone()
        assert selection, "Falta una serie de prueba con dos temporadas y títulos en varios idiomas"
        ids = dict(selection)
        for label, sql in {
            "long": "SELECT id FROM entry WHERE parent IS NULL ORDER BY length(title) DESC,id",
            "unknown": "SELECT id FROM entry WHERE kind='season' AND episodes IS NULL ORDER BY id",
            "conflict": "SELECT id FROM caution WHERE level='warning' ORDER BY id",
            "film": "SELECT id FROM entry WHERE kind='movie' AND studio IS NOT NULL ORDER BY id",
            "number": f"""SELECT value FROM fact WHERE entity_id='{ids["second"]}' AND name='external_id'
               AND qualifier='myanimelist' ORDER BY value""",
            "seasons": """SELECT parent FROM entry WHERE parent IS NOT NULL GROUP BY parent
               ORDER BY count(*) DESC, parent""",
            "franchise": """SELECT a.entity_id FROM fact a JOIN fact b ON a.value=b.value
               AND a.entity_id<>b.entity_id JOIN entry e ON e.id=b.entity_id
               WHERE a.qualifier='franchise' AND b.qualifier='franchise' AND e.parent IS NULL
               AND a.entity_id IN (SELECT id FROM entry WHERE parent IS NULL) ORDER BY a.entity_id""",
            "sequel": """SELECT f.entity_id FROM fact f JOIN entry t ON t.source_id=f.value
               WHERE f.qualifier IN ('follows','followed_by') AND f.entity_id<>t.id ORDER BY f.entity_id""",
        }.items():
            row = db.execute(sql + " LIMIT 1").fetchone()
            ids[label] = row[0] if row else None
        return ids


class Review:
    def __init__(self, shots, axe):
        self.shots = shots
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
        self.script = axe.read_text(encoding="utf-8") if axe else None
        self.failures = []
        self.external = []
        self.errors = []
        self.views = 0
        self.scans = 0
        self.posts = 0

    @contextmanager
    def open(self, browser, url, width, *, js=True):
        context = browser.new_context(
            base_url=url,
            java_script_enabled=js,
            locale="es-UY",
            reduced_motion="reduce",
            viewport={"width": width, "height": 850 if width < 600 else 900},
            has_touch=width < 600,
            is_mobile=width < 600 and browser.browser_type.name != "firefox",
            service_workers="block",
        )

        def local_only(route):
            request = route.request
            if not request.url.startswith(url + "/"):
                self.external.append(urlsplit(request.url).netloc)
                route.abort()
                return
            if request.method == "POST":
                self.posts += 1
            route.continue_()

        context.route("**/*", local_only)
        page = context.new_page()
        page.on("pageerror", lambda exc: self.errors.append(str(exc)))
        page.set_default_timeout(6000)
        try:
            yield page
        finally:
            context.close()

    def inspect(self, page: Page, label, *, scan=True, capture=True):
        page.wait_for_load_state("load")  # after a form, the text can be there before the styles
        width = page.viewport_size["width"]
        name = f"{label}-{width}"
        self.views += 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert page.locator("h1").count() == 1, name
        assert not page.evaluate("""() => Array.from(document.querySelectorAll(
            'button, input, select, .season-link, .states a, .tracker, .spine, .candidate, h1, h2')).some(el => {
            const box = el.getBoundingClientRect();
            return box.width && (box.right > innerWidth + .5 || box.left < -.5);
        })"""), name
        small = page.evaluate("""() => Array.from(document.querySelectorAll(
            '.button, .step, .apply, .season-link, .season-row, .candidate, summary, select, main nav a, header a, .back, '
            + 'input:not([type=hidden], [type=radio]), .undo, [data-dismiss]')).filter(el => {
            const box = el.getBoundingClientRect();
            return box.width > 1 && !el.matches('.sr-only, .skip-link') && (box.height < 43.5 || box.width < 24);
        }).map(el => el.className + ' ' + el.textContent.trim().slice(0, 30))""")
        assert not small, (name, small)
        # Text that leaves its own block ends up under its neighbour, even when the page does not scroll.
        loose = page.evaluate("""() => Array.from(document.querySelectorAll('main :is(span, a, p, strong, h1, h2, dd)'))
          .filter(el => {
            const block = el.parentElement.closest('div, li, section, form, dl, td');
            const box = el.getBoundingClientRect();
            return block && box.width > 1 && !el.closest('.spine, .sr-only, .compact-sort')
              && box.right > block.getBoundingClientRect().right + 1;
        }).map(el => el.className + ' ' + el.textContent.trim().slice(0, 40))""")
        assert not loose, (name, loose)
        if capture and self.shots:
            page.screenshot(path=self.shots / (name + ".png"), animations="disabled")
        if scan and self.script:
            if not page.evaluate("!!window.axe"):
                page.evaluate(self.script)
            findings = page.evaluate("""async () => {
                const result = await axe.run(document, {
                  runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa']}
                });
                return result.violations.map(v => [v.id, v.nodes.length, v.nodes[0].target,
                  v.nodes[0].failureSummary]);
            }""")
            self.scans += 1
            if findings:
                self.failures.append((name, findings))
                print(name, findings, flush=True)

    def finish(self):
        print(
            f"{self.views} vistas. {self.scans} análisis axe. {self.posts} envíos. "
            f"{len(self.external)} solicitudes externas. {len(self.errors)} errores JavaScript."
        )
        assert not self.external, self.external
        assert not self.errors, self.errors
        assert not self.failures, f"Vistas con infracciones automáticas: {len(self.failures)}"


def wait_filters(page, **filters):
    page.wait_for_url(lambda url: parse_qs(urlsplit(url).query) == {k: [v] for k, v in filters.items()})


def navigate(page, info, review, width):
    assert page.goto("/").ok
    review.inspect(page, "catalog")
    page.keyboard.press("Tab")
    expect(page.locator(".skip-link")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    page.keyboard.press("Tab")
    expect(page.locator("#q")).to_be_focused()
    assert page.locator("#q").evaluate("e => parseFloat(getComputedStyle(e).outlineWidth)") >= 2
    review.inspect(page, "focus", scan=False)
    first = page.locator(".result").first.get_attribute("id")
    page.locator('[rel="next"]').click()
    expect(page.locator('[rel="prev"]')).to_be_visible()
    assert page.locator(".result").first.get_attribute("id") != first
    page.locator('[rel="prev"]').click()
    expect(page.locator(".result").first).to_have_attribute("id", first)
    if width <= 680:
        page.locator(".compact-sort summary").click()
    page.locator('.sort a[href*="sort=oldest"]:visible').click()
    wait_filters(page, sort="oldest")
    page.locator("#q").fill("zzzzzzzzzzzzzzzzzzzzzz")
    page.locator("#q").press("Enter")
    expect(page.locator(".empty")).to_be_visible()
    review.inspect(page, "no-results")
    page.locator(".quiet-link").click()
    page.wait_for_url("/")
    row = page.locator("#row-" + info["id"])
    for term in (info["alias"], info["title"], info["japanese"]):
        page.locator("#q").fill(term)
        page.locator("#q").press("Enter")
        wait_filters(page, q=term)
        expect(row).to_be_visible()
    page.locator("#kind").select_option("tv")
    page.locator("#year").select_option(info["premiere"][:4])
    quarter = (int(info["premiere"][5:7]) + 2) // 3
    page.locator("#quarter").select_option(str(quarter))
    page.locator(".apply").click()
    wait_filters(page, q=info["japanese"], kind="tv", year=info["premiere"][:4], quarter=str(quarter))
    expect(row).to_be_visible()
    review.inspect(page, "search")
    row.locator("h2 a").click()
    expect(page.locator(".siblings")).to_be_visible()
    expect(page.locator("form[data-track]")).to_have_count(0)
    review.inspect(page, "series")
    if page.locator(".date-note").count():
        page.locator(".date-note").first.scroll_into_view_if_needed()
        review.inspect(page, "dates", scan=False)
    page.locator(".back").click()
    expect(page.locator("#q")).to_have_value(info["japanese"])
    expect(page.locator("#year")).to_have_value(info["premiere"][:4])
    row.locator(".season-link").first.click()
    expect(page.locator("#seen")).to_have_attribute("max", str(info["episodes"]))
    assert info["first"] in page.url
    review.inspect(page, "season")
    page.locator('a[href="#source"]').click()
    expect(page.locator("#source dl")).to_be_visible()
    expect(page.locator("#source")).to_contain_text("P179/P1545")
    expect(page.locator("#source")).to_contain_text("CC0")
    review.inspect(page, "source")


def edit(page):
    """Open the whole form unless it is already open."""
    if page.locator(".edit").get_attribute("open") is None:
        page.locator(".edit > summary").click()


def track(page, info, review):
    seen = page.locator("#seen")
    edit(page)
    review.inspect(page, "first-record")
    seen.fill(str(info["episodes"] + 1))
    assert not seen.evaluate("e => e.validity.valid")
    seen.fill("0")
    page.locator('[data-step="1"]').click()
    expect(page.locator("#state")).to_have_value("watching")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("guardado")
    expect(seen).to_have_value("1")
    review.inspect(page, "saved")
    page.locator(".undo").click()
    expect(page.locator(".notice")).to_contain_text("Cambio deshecho")
    expect(page.locator(".tracker .add")).to_be_visible()
    expect(page.locator(".undo")).to_have_count(0)
    page.locator(".tracker .add").click()
    # Two quick presses are one episode.
    page.locator(".tracker .increment").dblclick()
    expect(page.locator(".tracker .episode-count")).to_contain_text("1 /")
    page.locator("[data-dismiss]").click()
    page.locator(f'.switch .season-link[href*="{info["second"]}"]').click()
    expect(seen).to_have_value("0")
    page.locator(".tracker .add").click()
    expect(page.locator(".notice")).to_contain_text("Por ver")
    page.locator('.main-nav [href="/list"]').click()
    expect(page.locator(".result")).to_have_count(2)
    review.inspect(page, "list")
    page.locator(".list-search summary").click()
    page.locator("#q").fill(info["japanese"] + " T1")
    page.locator(".term-line button").click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator("#q")).to_be_visible()
    page.locator(".quiet-link").click()
    page.wait_for_url("/list")
    row = page.locator("#row-" + info["first"])
    row.locator(".increment").click()
    expect(row.locator(".episode-count")).to_contain_text("2 /")
    expect(row.locator(".notice")).to_be_visible()
    review.inspect(page, "advance")
    page.goto("/")
    resume = page.locator(".resume li")
    expect(resume).to_have_count(1)
    expect(resume).to_contain_text("2 de")
    review.inspect(page, "resume")
    page.goto("/list")
    page.locator('.states a[href*="state=planned"]').click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".result")).to_have_attribute("id", "row-" + info["second"])

    page.locator('.states a[href*="state=watching"]').click()
    row.locator("h2 a").click()
    expect(seen).to_have_value("2")
    edit(page)
    page.locator(".more-fields summary").click()
    page.locator("#score").fill("8.5")
    page.locator("#started").fill("2024-01-31")
    page.locator("#state").select_option("completed")
    expect(seen).to_have_value(str(info["episodes"]))
    page.locator('[data-step="-1"]').click()
    expect(page.locator("#state")).to_have_value("watching")
    page.locator("#state").select_option("paused")
    page.locator('[data-step="1"]').click()
    expect(page.locator("#state")).to_have_value("completed")
    review.inspect(page, "details")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("completado")
    expect(page.locator("#tracking .progress")).to_contain_text("Nota 8.5")
    expect(page.locator("#tracking progress")).to_have_attribute("value", str(info["episodes"]))
    edit(page)
    page.locator(".remove summary").click()
    expect(page.locator(".remove form")).to_be_visible()
    page.locator("[data-dismiss]").click()
    page.locator(".remove button").scroll_into_view_if_needed()
    review.inspect(page, "remove")
    page.locator(".remove button").click()
    expect(page.locator(".notice")).to_contain_text("quitó")
    page.goto("/list")
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".result")).to_have_attribute("id", "row-" + info["second"])


def listing(*rows):
    """An invented list in the format of MyAnimeList."""
    fields = ("series_animedb_id", "series_title", "series_type", "series_episodes",
              "my_watched_episodes", "my_status", "my_score")  # fmt: skip
    body = "".join(
        "<anime>"
        + "".join(f"<{f}>{escape(str(v))}</{f}>" for f, v in zip(fields, r, strict=True))
        + "</anime>"
        for r in rows
    )
    return f'<?xml version="1.0" encoding="UTF-8"?><myanimelist>{body}</myanimelist>'.encode()


def transfer(page, info, review):
    """Choose a file, look at the preview, confirm, and give an entry to what was not clear."""
    page.goto("/list")
    page.locator('.empty a[href="/import"]').click()
    review.inspect(page, "import")
    file = {"name": "animelist.xml", "mimeType": "text/xml"}
    page.locator("#file").set_input_files({**file, "buffer": b"<myanimelist><anime>"})
    page.locator(".upload button").click()
    expect(page.locator("#problem")).to_contain_text("incompleto")
    review.inspect(page, "import-error")
    # As large as the list of somebody who has watched anime for years.
    many = [(999100000 + n, f"An invented work, number {n}", "TV", 12, 3, "Watching", 7) for n in range(1500)]
    page.locator("#file").set_input_files({**file, "buffer": listing(*many)})
    page.locator(".upload button").click()
    expect(page.locator(".lead")).to_contain_text("1.500 obras")
    page.goto("/import")
    rows = [
        (info["number"] or 999000001, info["alias"] + " Season 2", "TV", info["more"] or 0, 1, "Watching", 8),
        (
            999000002,
            "An invented work with a very long name that no catalogue has " * 3,
            "TV",
            12,
            5,
            "Dropped",
            3,
        ),
        (999000003, info["title"], "TV", 999, 3, "On-Hold", 0),
    ]
    page.locator("#file").set_input_files({**file, "buffer": listing(*rows)})
    page.locator(".upload button").click()
    expect(page.locator("h1")).to_have_text("Vista previa")
    review.inspect(page, "import-preview")
    page.locator(".states a").last.click()
    review.inspect(page, "import-preview-pending")
    page.locator(".confirm .primary").click()
    page.wait_for_url("/import/pending")
    expect(page.locator(".notice")).to_contain_text("Importación terminada")
    review.inspect(page, "import-pending")
    before = page.locator(".pending > li").count()
    page.locator(".pending .button.quiet").first.click()
    page.locator("#q").fill(info["japanese"] + " T1")
    page.locator(".term-line button").click()
    expect(page.locator(".result")).to_have_count(1)
    review.inspect(page, "import-choose")
    page.locator(".result button").click()
    page.wait_for_url("/import/pending")
    expect(page.locator(".pending > li")).to_have_count(before - 1)
    page.goto("/list")
    expect(page.locator("#row-" + info["first"])).to_contain_text("5 /")
    with page.expect_download() as download:
        page.locator('a[href="/export"]').click()
    assert download.value.suggested_filename.endswith(".json")


def matrix(page, info, review):
    """The same pages with progress in the list at every width, and with the text at twice its size."""
    routes = {
        "home": "/",
        "search": "/?" + urlencode({"q": info["alias"]}),
        "filters": "/?kind=movie&year=2016&quarter=3",
        "nothing": "/?q=zzzzzzzzzzzzzzz",
        "series": "/anime/" + info["id"],
        "season": "/anime/" + info["first"],
        "seasons": "/anime/" + info["seasons"],
        "long": "/anime/" + info["long"],
        "film": "/anime/" + info["film"],
        "list": "/list",
        "import": "/import",
        "preview": "/import/preview",
        "pending": "/import/pending",
        "about": "/about",
    }
    for width in WIDTHS:
        page.set_viewport_size({"width": width, "height": 850})
        for name, route in routes.items():
            page.goto(route)
            assert name != "preview" or page.url.endswith(route), "there is no preview to look at"
            review.inspect(page, "size-" + name, scan=width in (320, 1920))
    for width in (768, 1440):
        page.set_viewport_size({"width": width, "height": 850})
        for name, route in routes.items():
            page.goto(route)
            page.evaluate("document.documentElement.style.fontSize = '200%'")
            review.inspect(page, "text-200-" + name, scan=False)


def extra_views(page, info, review):
    page.goto("/list")
    expect(page.locator(".empty")).to_be_visible()
    review.inspect(page, "empty-list")
    page.locator(".foot a").click()
    page.wait_for_url("/about")
    review.inspect(page, "about")
    page.locator(".overview a").first.click()
    page.wait_for_url("**/?kind=*")
    expect(page.locator(".result").first).to_be_visible()
    page.goto("/anime/" + info["long"])
    review.inspect(page, "long")
    if info["unknown"]:
        # Without a known total, the count does not change what the viewer chose.
        page.goto("/anime/" + info["unknown"])
        edit(page)
        page.locator("#state").select_option("completed")
        page.locator("#seen").fill("5")
        expect(page.locator("#state")).to_have_value("completed")
    if info["conflict"]:
        page.goto("/anime/" + info["conflict"])
        expect(page.locator("aside.warning")).to_be_visible()
        review.inspect(page, "conflict")
    for label, target in (
        ("franchise", 'section:has(h2:text("Franquicia"))'),
        ("sequel", 'section:has(h2:text("Continuidad"))'),
    ):
        if info[label]:
            page.goto("/anime/" + info[label])
            link = page.locator(target + " .linked-work").first
            link.scroll_into_view_if_needed()
            review.inspect(page, label, scan=False)
            next_url = link.get_attribute("href")
            link.click()
            page.wait_for_url(next_url)
            assert urlsplit(page.url).path == next_url
    assert page.goto("/anime/missing").status == 404
    review.inspect(page, "missing")


def without_js(page, info, review):
    page.goto("/list")
    expect(page.locator(".result")).to_have_attribute("id", "row-" + info["second"])
    page.locator(".result h2 a").click()
    expect(page.locator("#state")).to_have_value("planned")
    edit(page)
    page.locator("#state").select_option("watching")
    page.locator("#seen").fill("1")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("guardado")
    expect(page.locator("#seen")).to_have_value("1")
    page.goto("/")
    page.locator("#q").fill(info["japanese"] + " T2")
    page.locator(".term-line button").click()
    expect(page.locator("#row-" + info["second"])).to_be_visible()
    page.goto("/anime/" + info["unknown"])
    expect(page.locator("#hint")).to_contain_text("Sin total confirmado")
    edit(page)
    page.locator("#state").select_option("watching")
    page.locator("#seen").fill("101")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator("#seen")).to_have_value("101")
    expect(page.locator("#state")).to_have_value("watching")
    review.inspect(page, "unknown-no-js", scan=False)


@contextmanager
def profile(path):
    with TemporaryDirectory(prefix="anime-browser-") as tmp:
        root = Path(tmp)
        (root / "a").mkdir()
        shutil.copyfile(path, root / "a" / "catalog.sqlite")
        (root / "current").write_text("a", encoding="ascii")
        yield root


def run(browser, review, path, info, width):
    with profile(path) as root:
        with serve(root) as url, review.open(browser, url, width) as page:
            navigate(page, info, review, width)
            extra_views(page, info, review)
            page.goto("/anime/" + info["first"])
            track(page, info, review)
        with serve(root) as url, review.open(browser, url, width, js=False) as page:
            without_js(page, info, review)
        with closing(library.connect(root)) as db:
            assert library.totals(db)["watching"] == 2
    with profile(path) as root, serve(root) as url, review.open(browser, url, width) as page:
        transfer(page, info, review)
    print(f"Recorridos con y sin JavaScript correctos a {width} px.", flush=True)


def sizes(browser, review, path, info):
    """Every page with a list, a draft and pending works, at every width that the viewer may have."""
    with profile(path) as root, serve(root) as url, review.open(browser, url, 1280) as page:
        transfer(page, info, review)
        row = (7, "Nobody knows", "TV", 3, 1, "Watching", 5)
        page.goto("/import")
        page.locator("#file").set_input_files(
            {"name": "a.xml", "mimeType": "text/xml", "buffer": listing(row)}
        )
        page.locator(".upload button").click()
        expect(page.locator("h1")).to_have_text("Vista previa")
        page.goto("/anime/" + info["second"])
        if page.locator(".tracker .add").count():
            page.locator(".tracker .add").click()
        page.locator(".tracker .increment").click()
        expect(page.locator(".notice")).to_be_visible()
        matrix(page, info, review)
    print("Todas las páginas correctas en todos los anchos y con el texto al 200 %.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, help="Directorio privado para las capturas")
    parser.add_argument(
        "--axe", type=Path, help="Ruta local al archivo axe.min.js para las pruebas opcionales"
    )
    parser.add_argument(
        "--channel", choices=("chrome", "msedge", "chromium", "firefox", "webkit"), default="chrome"
    )
    parts = ("1280", "360", "sizes")
    parser.add_argument("--part", choices=parts, action="append", help="Una parte, para repartir el trabajo")
    args = parser.parse_args()
    active = release.active(release.home())
    if not active:
        parser.error("Primero ejecuta python -m anime_project prepare")
    path = active / "catalog.sqlite"
    info = examples(path)
    review = Review(args.screenshots, args.axe)
    with sync_playwright() as pw:
        if args.channel in ("firefox", "webkit"):
            browser = getattr(pw, args.channel).launch()
        else:
            browser = pw.chromium.launch(channel=args.channel)
        print(args.channel, browser.version, flush=True)
        with browser:
            for part in args.part or parts:
                if part == "sizes":
                    sizes(browser, review, path, info)
                else:
                    run(browser, review, path, info, int(part))
    review.finish()


if __name__ == "__main__":
    main()
