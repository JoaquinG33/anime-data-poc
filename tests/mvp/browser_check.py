"""Run with a prepared catalogue. Copies only the public-data index, never a viewer's library."""

from __future__ import annotations

import argparse
import shutil
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Page, expect, sync_playwright
from waitress import create_server, wasyncore

from anime_project import audit, library, release
from anime_project.web import create_app


@contextmanager
def serve(root):
    channels = {}
    server = create_server(create_app(root), host="127.0.0.1", port=0, map=channels, asyncore_loop_timeout=1)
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
                 first.episodes, f.value AS alias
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
            "conflict": "SELECT id FROM caution WHERE reason='episode_count' ORDER BY id",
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
        width = page.viewport_size["width"]
        name = f"{label}-{width}"
        self.views += 1
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
        assert page.locator("h1").count() == 1, name
        assert not page.evaluate("""() => Array.from(document.querySelectorAll(
            'button, input, select, .season-link, .states a, .tracker, h1, h2')).some(el => {
            const box = el.getBoundingClientRect();
            return box.width && (box.right > innerWidth + .5 || box.left < -.5);
        })"""), name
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
    page.locator(".search-form button").click()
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


def track(page, info, review):
    seen = page.locator("#seen")
    seen.fill(str(info["episodes"] + 1))
    assert not seen.evaluate("e => e.validity.valid")
    seen.fill("0")
    page.locator('[data-step="1"]').click()
    expect(page.locator("#state")).to_have_value("watching")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("guardado")
    expect(seen).to_have_value("1")
    review.inspect(page, "saved", scan=False)
    page.locator("[data-dismiss]").click()
    page.locator(f'.season-row[href*="{info["second"]}"]').click()
    expect(seen).to_have_value("0")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("Por ver")
    page.locator('.main-nav [href="/list"]').click()
    expect(page.locator(".result")).to_have_count(2)
    review.inspect(page, "list")
    page.locator(".list-search summary").click()
    page.locator("#q").fill(info["japanese"] + " T1")
    page.locator(".search-form button").click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator("#q")).to_be_visible()
    page.locator(".quiet-link").click()
    page.wait_for_url("/list")
    row = page.locator("#row-" + info["first"])
    row.locator(".increment").click()
    expect(row.locator(".episode-count")).to_contain_text("2 /")
    expect(row.locator(".notice")).to_be_visible()
    review.inspect(page, "advance")
    page.locator('.states a[href*="state=planned"]').click()
    expect(page.locator(".result")).to_have_count(1)
    expect(page.locator(".result")).to_have_attribute("id", "row-" + info["second"])

    page.locator('.states a[href*="state=watching"]').click()
    row.locator("h2 a").click()
    expect(seen).to_have_value("2")
    page.locator("#state").select_option("completed")
    expect(seen).to_have_value(str(info["episodes"]))
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("completado")
    expect(page.locator("#tracking progress")).to_have_attribute("value", str(info["episodes"]))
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


def extra_views(page, info, review):
    page.goto("/list")
    expect(page.locator(".empty")).to_be_visible()
    review.inspect(page, "empty-list")
    page.locator(".about-link").click()
    page.wait_for_url("/about")
    review.inspect(page, "about")
    page.locator(".overview a").first.click()
    page.wait_for_url("**/?kind=*")
    expect(page.locator(".result").first).to_be_visible()
    page.goto("/anime/" + info["long"])
    review.inspect(page, "long")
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
    page.locator("#state").select_option("watching")
    page.locator("#seen").fill("1")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator(".notice")).to_contain_text("guardado")
    expect(page.locator("#seen")).to_have_value("1")
    page.goto("/")
    page.locator("#q").fill(info["japanese"] + " T2")
    page.locator(".search-form button").click()
    expect(page.locator("#row-" + info["second"])).to_be_visible()
    page.goto("/anime/" + info["unknown"])
    expect(page.locator("#hint")).to_contain_text("Sin total confirmado")
    page.locator("#state").select_option("watching")
    page.locator("#seen").fill("101")
    page.locator(".tracker-form [type=submit]").click()
    expect(page.locator("#seen")).to_have_value("101")
    expect(page.locator("#state")).to_have_value("watching")
    review.inspect(page, "unknown-no-js", scan=False)


def run(browser, review, path, info, width):
    with TemporaryDirectory(prefix="anime-browser-") as tmp:
        root = Path(tmp)
        (root / "a").mkdir()
        shutil.copyfile(path, root / "a" / "catalog.sqlite")
        (root / "current").write_text("a", encoding="ascii")
        with serve(root) as url, review.open(browser, url, width) as page:
            if width == 1280:
                for other in (320, 390, 768, 1024, 1536):
                    page.set_viewport_size({"width": other, "height": 850})
                    for route in ("/", "/anime/" + info["long"], "/anime/" + info["first"]):
                        assert page.goto(route).ok
                        review.inspect(page, "resize", scan=False, capture=False)
                page.set_viewport_size({"width": width, "height": 900})
            navigate(page, info, review, width)
            extra_views(page, info, review)
            page.goto("/anime/" + info["first"])
            track(page, info, review)
        with serve(root) as url, review.open(browser, url, width, js=False) as page:
            without_js(page, info, review)
        with closing(library.connect(root)) as db:
            assert library.totals(db)["watching"] == 2
        print(f"Recorridos con y sin JavaScript correctos a {width} px.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--screenshots", type=Path, help="Directorio privado para las capturas")
    parser.add_argument(
        "--axe", type=Path, help="Ruta local al archivo axe.min.js para las pruebas opcionales"
    )
    parser.add_argument(
        "--channel", choices=("chrome", "msedge", "chromium", "firefox", "webkit"), default="chrome"
    )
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
            for width in (1280, 360):
                run(browser, review, path, info, width)
    review.finish()


if __name__ == "__main__":
    main()
