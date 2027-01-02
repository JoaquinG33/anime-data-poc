"""Local HTML views. No JSON API or outbound requests while browsing."""

from __future__ import annotations

import re
import secrets
import sqlite3
from datetime import date
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.exceptions import HTTPException

from anime_poc.poc2.sync import UnsafeUpdate

from . import art, discovery, library, presentation, queries
from .queries import Filters
from .transfer import exporting, formats, importing

ENTRY = re.compile(r"ani_[a-f0-9]{12}")
HOST = re.compile(r"(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?")
ERRORS = {
    400: "No pudimos interpretar la solicitud. Revisa los filtros y vuelve a intentarlo.",
    403: "El formulario ya no es válido. Recarga la página y vuelve a intentarlo.",
    404: "Esta ficha o página no está disponible en la copia actual.",
    405: "Usa los controles de la ficha para cambiar tu lista.",
    413: "La solicitud es demasiado grande. Prueba con un texto más corto.",
    411: "No se pudo saber el tamaño del archivo. Elígelo de nuevo.",
    503: "No se pudo abrir la base local. Comprueba los permisos y vuelve a intentarlo.",
}
MESSAGES = {
    "planned": "Guardado en Por ver.",
    "watching": "Progreso guardado.",
    "paused": "Guardado en pausa.",
    "completed": "Marcado como completado.",
    "dropped": "Marcado como abandonado.",
    "removed": "Se quitó de tu lista.",
}
UPLOAD = formats.MAX_FILE + 64 * 1024  # the file and the fields around it
PAGE_STEPS = 50
SCOPE = ("source_id", "kind", "parent", "ordinal")
THEMES = ("light", "dark")
YEAR_SECONDS = 31_536_000


def _filters(is_list: bool) -> Filters:
    try:
        return Filters.parse(request.args, library=is_list)
    except ValueError as exc:
        abort(400, description=str(exc))


def _details(data) -> dict | None:
    """Score and dates of the full form. The quick buttons do not send them, and then they stay as they were."""
    if "score" not in data:
        return None
    score = data["score"].strip().replace(",", ".")
    if score and not re.fullmatch(r"[0-9]{1,2}(\.[0-9])?", score):
        raise library.InvalidProgress("La puntuación va de 0,1 a 10, con un decimal como máximo.")
    rewatches = data.get("rewatches", "") or "0"
    if not re.fullmatch("[0-9]{1,4}", rewatches):
        raise library.InvalidProgress("Indica cuántas veces la volviste a ver, entre 0 y 9999.")
    return {
        "score": round(float(score) * 10) if score else None,
        "started": data.get("started", "").strip(),
        "finished": data.get("finished", "").strip(),
        "rewatches": int(rewatches),
    }


def _undo(before: sqlite3.Row | None, after: sqlite3.Row | None) -> dict:
    """The form that puts the record back. It carries the new revision, so a later edit makes it expire."""
    if before is None:
        return {"action": "remove", "confirm": "yes", "revision": after["revision"]}
    return {
        "action": "save",
        "revision": after["revision"] if after else "",
        "state": before["state"],
        "seen": before["seen"],
        "score": presentation.score(before["score"]),
        **{k: before[k] or "" for k in ("started", "finished", "rewatches")},
    }


def _context(filters: Filters, is_list: bool, via: str | None = None) -> dict:
    origin = {"origin": "list" if is_list else None, "via": via}

    def results_url(**changes):
        return url_for("watchlist" if is_list else "catalog", **filters.params(**changes))

    def entry_url(eid, anchor=None):
        return url_for("entry", eid=eid, _anchor=anchor, **origin, **filters.params())

    def post_url(eid):
        return url_for("update", eid=eid, **origin, **filters.params())

    return {
        "filters": filters,
        "is_list": is_list,
        "results_url": results_url,
        "entry_url": entry_url,
        "post_url": post_url,
    }


def _via() -> str | None:
    """The collection that the viewer comes from, to take them back."""
    value = request.args.get("via", "")
    return value if discovery.VIA.fullmatch(value) else None


def create_app(root: Path) -> Flask:
    library.initialize(root)
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=secrets.token_bytes(32),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        SESSION_COOKIE_NAME="anime_project",
        TRUSTED_HOSTS=["127.0.0.1", "localhost"],
        MAX_CONTENT_LENGTH=16384,
        MAX_FORM_MEMORY_SIZE=16384,
        MAX_FORM_PARTS=12,
    )
    versions = {
        file.relative_to(app.static_folder).as_posix(): sha256(file.read_bytes()).hexdigest()[:10]
        for file in Path(app.static_folder).rglob("*")
        if file.is_file()
    }

    def asset(name: str) -> str:
        """The address changes with the content: browsers keep the fonts between pages and never an old style."""
        return url_for("static", filename=name, v=versions[name])

    app.jinja_env.globals.update(
        kinds=queries.KINDS,
        quarters=queries.QUARTERS,
        max_query=queries.MAX_QUERY,
        states=library.STATES,
        notes=presentation.NOTES,
        fields=presentation.FIELDS,
        display_title=presentation.display_title,
        sites=presentation.SITES,
        reasons=presentation.REASONS,
        adjustments=presentation.ADJUSTMENTS,
        art=art,
        stamps=presentation.STAMPS,
        season_signs=presentation.SEASONS,
        cover_of=presentation.cover,
        asset=asset,
    )
    app.jinja_env.filters.update(
        number=presentation.number,
        date_es=presentation.readable_date,
        future=presentation.future,
        fact_value=presentation.fact_value,
        score=presentation.score,
        day_label=presentation.day_label,
        paint=lambda row: presentation.paint(row["state"], row["seen"], row["episodes"]),
        paint_before=lambda row, seen: presentation.paint("watching", seen, row["episodes"]) or 0,
        paint_series=presentation.paint_series,
        single=presentation.single,
        years_ago=presentation.years_ago,
        size_of=presentation.size_of,
    )

    @app.before_request
    def open_database():
        if not HOST.fullmatch(request.headers.get("Host", "")):
            abort(400)
        if request.method == "POST":
            if request.headers.get("Sec-Fetch-Site", "same-origin") not in {"same-origin", "none"}:
                abort(403)
            if request.headers.get("Origin", request.host_url.rstrip("/")) != request.host_url.rstrip("/"):
                abort(403)
            upload = request.endpoint == "import_file"
            if request.mimetype != ("multipart/form-data" if upload else "application/x-www-form-urlencoded"):
                abort(400)
            if upload:
                # The second limit counts each piece of a file too, not only the fields of the form.
                request.max_content_length = request.max_form_memory_size = UPLOAD
            token = request.form.get("csrf", "")
            if not token.isascii() or not token or not secrets.compare_digest(token, session.get("csrf", "")):
                abort(403)
        if request.endpoint in {"static", "favicon", None}:
            return
        g.db = library.connect(root)
        g.edition = g.db.execute("SELECT * FROM edition").fetchone()
        g.totals = library.totals(g.db)
        theme = request.cookies.get("theme", "")
        g.theme = theme if theme in THEMES else None
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)

    @app.teardown_appcontext
    def close_database(_error):
        if db := g.pop("db", None):
            db.close()

    @app.after_request
    def protect(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; font-src 'self'; img-src 'self'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        # A stricter "no-referrer" makes browsers send Origin: null on local POSTs.
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        named = "v" in request.args or request.path.startswith("/static/fonts/")
        keep = request.endpoint == "static" and named and response.status_code in (200, 304)
        response.headers["Cache-Control"] = (
            f"private, max-age={YEAR_SECONDS}, immutable" if keep else "no-store"
        )
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        status = error.code or 500
        if not HOST.fullmatch(request.headers.get("Host", "")):
            return "Servidor local. Usa 127.0.0.1.", 400
        message = ERRORS.get(status, "No pudimos abrir esta página. Inténtalo de nuevo.")
        back = None
        if request.endpoint == "import_file":
            back = url_for("import_start")
            if status == 413:
                message = f"El archivo supera los {formats.MAX_FILE // 1024**2} MB. Comprueba que sea el que exportaste."
        return render_template("error.html", message=message, status=status, back=back), status

    @app.errorhandler(UnsafeUpdate)
    @app.errorhandler(sqlite3.Error)
    @app.errorhandler(OSError)
    def storage_error(error):
        app.logger.warning("Local storage error: %s", type(error).__name__)
        return render_template("error.html", message=ERRORS[503], status=503), 503

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    known: dict[tuple, dict] = {}

    def _totals() -> dict:
        """Counts of the whole catalogue. They only change with it, so they are worked out once."""
        today = date.today()
        key = (g.edition["fingerprint"], today)
        found = known.get(key)
        if found is None:
            found = {
                "skyline": discovery.skyline(g.db, today),
                "genres": discovery.genres(g.db),
                "studios": discovery.studios(g.db),
                "lengths": discovery.lengths(g.db),
            }
            known.clear()
            known[key] = found
        return found

    def _front() -> dict:
        """What the home page tells today."""
        today = date.today()
        return {
            **_totals(),
            "season": discovery.Season.of(today),
            "upcoming": discovery.upcoming(g.db, today),
            "anniversaries": discovery.anniversaries(g.db, today),
        }

    def _calendar(filters: Filters) -> dict:
        """A year, or one of its seasons, as a place to walk from."""
        season = discovery.Season(int(filters.year), int(filters.quarter)) if filters.quarter else None
        return {"season": season, "skyline": _totals()["skyline"]}

    def listings(is_list: bool):
        filters = _filters(is_list)
        results = queries.browse(g.db, filters, library=is_list)
        order = dict(queries.SORTS)
        if is_list and not filters.q:
            order = {"": "Por estado", **queries.LIST_SORTS, **order}
        elif is_list:
            order = {"": "Actividad reciente", **order}
        elif filters.q:
            order = {"": "Relevancia", **order}
        if (is_list or filters.kind not in {"", "tv"}) and filters.sort != "seasons":
            order.pop("seasons")
        if filters.sort == "activity":
            order["activity"] = queries.LIST_SORTS["activity"]
        selected = filters.sort or ("" if "" in order else next(iter(order)))
        pristine = not is_list and not filters.params()
        return render_template(
            "list.html",
            **(_front() if pristine else {}),
            **(_calendar(filters) if not is_list and filters.year and not filters.q else {}),
            seen_total=g.db.execute(
                "SELECT coalesce(sum(seen),0) FROM tracking WHERE kind<>'movie'"
            ).fetchone()[0]
            if is_list
            else 0,
            results=results,
            order=order,
            selected=selected,
            years=[(y, y) for y in sorted({*queries.years(g.db), filters.year} - {""}, reverse=True)],
            shortcuts=queries.shortcuts(g.db, results.rows),
            pristine=pristine,
            resume=queries.resume(g.db) if pristine else [],
            waiting=importing.waiting_count(g.db) if is_list else {},
            **_context(filters, is_list),
        )

    @app.get("/")
    def catalog():
        return listings(False)

    @app.get("/list")
    def watchlist():
        return listings(True)

    @app.get("/anime/<eid>")
    def entry(eid):
        item = queries.get_entry(g.db, eid)
        if not item:
            abort(404)
        is_list = request.args.get("origin") == "list"
        data = queries.detail(g.db, item)
        return render_template(
            "entry.html",
            **data,
            **presentation.describe(data["facts"], item),
            **_context(_filters(is_list), is_list, _via()),
            via=_via(),
            gaps=presentation.gaps(data["seasons"]),
        )

    @app.get("/collection/<path:via>")
    def collection(via):
        shelf = (
            discovery.collection(g.db, via, _page(), date.today()) if discovery.VIA.fullmatch(via) else None
        )
        if shelf is None:
            abort(404)
        return render_template("collection.html", shelf=shelf, via=via, **_context(Filters(), False, via))

    @app.post("/theme")
    def theme():
        """Day or night. A cookie and not a script, so that the first paint already has its colours."""
        chosen, target = request.form.get("theme", ""), request.form.get("next", "/")
        parts = urlsplit(target)
        if parts.scheme or parts.netloc or not target.startswith("/") or target[1:2] in ("/", "\\"):
            target = "/"
        response = redirect(target, code=303)
        if chosen in THEMES:
            response.set_cookie("theme", chosen, max_age=YEAR_SECONDS, samesite="Strict", httponly=True)
        else:
            response.delete_cookie("theme")
        return response

    @app.get("/about")
    def about():
        counts = dict(g.db.execute("SELECT kind,count(*) FROM entry GROUP BY kind ORDER BY kind"))
        return render_template(
            "about.html",
            counts=counts,
            total=sum(counts.values()),
            license=g.db.execute("SELECT * FROM license").fetchone(),
        )

    @app.post("/list/<eid>")
    def update(eid):
        if not ENTRY.fullmatch(eid):
            abort(404)
        is_list = request.args.get("origin") == "list"
        filters = _filters(is_list)
        context = _context(filters, is_list, _via())
        data = request.form
        action = data.get("action", "")
        on_detail, on_home = (data.get("return_page") == page for page in ("entry", "home"))
        target = context["entry_url"](eid) if on_detail else context["results_url"]()
        try:
            raw = data.get("seen", "0")
            if raw == "whole":  # a film, or anything that is seen in one go
                raw = "1" if data.get("state") == "completed" else "0"
            if not re.fullmatch("[0-9]{1,6}", raw):
                raise library.InvalidProgress("Escribe un número entero de episodios entre 0 y 999999.")
            if action == "remove" and data.get("confirm") != "yes":
                raise library.InvalidProgress("Confirma que quieres quitar la ficha de tu lista.")
            if action == "save" and "seen" not in data:
                raise library.InvalidProgress("Indica cuántos episodios viste.")
            before = g.db.execute("SELECT * FROM tracking WHERE id=?", (eid,)).fetchone()
            status = library.change(
                g.db,
                eid,
                action,
                data.get("revision", ""),
                state=data.get("state", ""),
                seen=int(raw),
                edition=data.get("edition", ""),
                details=_details(data),
            )
            after = g.db.execute("SELECT * FROM tracking WHERE id=?", (eid,)).fetchone()
        except library.InvalidProgress as exc:
            code = 409 if isinstance(exc, library.StaleProgress) else 400
            return render_template("error.html", message=str(exc), status=code, back=target), code
        page = "entry" if on_detail else "home" if on_home else "results"
        # Nothing to put back if the entry is gone, or if now it describes another season.
        now = queries.get_entry(g.db, eid) if after is None else None
        gone = after is None and (now is None or any(now[k] != before[k] for k in SCOPE))
        undo = (
            None if data.get("undo") or gone else {**_undo(before, after), "return_page": page, "undo": "yes"}
        )
        flash(
            {
                "text": "Cambio deshecho." if data.get("undo") else MESSAGES[status],
                "url": request.full_path,
                "undo": undo,
                "entry": eid,
                "state": status,
                "before": before["seen"] if before and after else 0,
            }
        )
        if (
            not on_detail
            and not on_home
            and action != "remove"
            and not (filters.state and status != filters.state)
        ):
            target += "#row-" + eid
        return redirect(target, code=303)

    def refuse(message: str, status: int = 400, back: str | None = None):
        return render_template("error.html", message=message, status=status, back=back), status

    @app.get("/export")
    def export_list():
        response = app.response_class(exporting.export(g.db), mimetype="application/json")
        response.headers["Content-Disposition"] = f'attachment; filename="anime-project-{date.today()}.json"'
        return response

    @app.get("/import")
    def import_start():
        draft = g.db.execute("SELECT created_at FROM import_draft").fetchone()
        return render_template(
            "import.html", draft=draft, waiting=importing.waiting_count(g.db), max_mb=UPLOAD // 1024**2
        )

    @app.post("/import")
    def import_file():
        try:
            # A file larger than the limit stops here, before it is stored.
            listing = formats.read(request.files["file"].read() if "file" in request.files else b"")
        except formats.BadFile as exc:
            return render_template("import.html", problem=str(exc), waiting={}, max_mb=UPLOAD // 1024**2), 400
        importing.save_draft(g.db, listing)
        return redirect(url_for("import_preview", repeated=listing.repeated or None), code=303)

    @app.get("/import/preview")
    def import_preview():
        draft = importing.load_draft(g.db)
        if draft is None:
            return redirect(url_for("import_start"), code=303)
        shown = request.args.get("show", "")
        if shown not in importing.STATUSES:
            shown = next((s for s in importing.STATUSES if draft.counts[s]), importing.ADD)
        steps = [s for s in draft.steps if s.status == shown]
        page = min(_page(), max(1, -(-len(steps) // PAGE_STEPS)))
        rows = [
            (s, importing.adapt(s.item, s.entry) if s.entry is not None else (s.item, ()))
            for s in steps[(page - 1) * PAGE_STEPS : page * PAGE_STEPS]
        ]
        # Each card as it would look in the list with the progress of the file.
        cards = {
            s.entry["id"]: {**queries.get_entry(g.db, s.entry["id"]), "state": item.state, "seen": item.seen}
            for s, (item, _) in rows
            if s.entry is not None
        }
        return render_template(
            "import_preview.html",
            cards=cards,
            draft=draft,
            shown=shown,
            rows=rows,
            page=page,
            pages=max(1, -(-len(steps) // PAGE_STEPS)),
            repeated=_number(request.args.get("repeated")),
            series=dict(g.db.execute("SELECT id,title FROM entry WHERE kind<>'season'")) if rows else {},
        )

    @app.post("/import/confirm")
    def import_confirm():
        if request.form.get("action") == "cancel":
            importing.discard(g.db)
            flash({"text": "Importación cancelada. Tu lista no cambió."})
            return redirect(url_for("import_start"), code=303)
        try:
            done = importing.confirm(
                g.db, root, request.form.get("token", ""), request.form.get("policy", "")
            )
        except library.InvalidProgress as exc:
            code = 409 if isinstance(exc, library.StaleProgress) else 400
            return refuse(str(exc), code, url_for("import_preview"))
        flash({"text": presentation.imported(done)})
        return redirect(url_for("import_pending" if done[importing.PENDING] else "watchlist"), code=303)

    @app.get("/import/pending")
    def import_pending():
        status = "ignored" if request.args.get("show") == "ignored" else "pending"
        counts = importing.waiting_count(g.db)
        pages = max(1, -(-counts.get(status, 0) // queries.PAGE_SIZE))
        page = min(_page(), pages)
        records = importing.waiting(
            g.db, status, limit=queries.PAGE_SIZE, offset=(page - 1) * queries.PAGE_SIZE
        )
        near = importing.candidates(g.db, records) if records else {}
        entries = {eid: queries.get_entry(g.db, eid) for ids in near.values() for eid in ids}
        return render_template(
            "import_pending.html",
            records=records,
            near={n: [entries[e] for e in ids] for n, ids in near.items()},
            counts=counts,
            status=status,
            page=page,
            pages=pages,
        )

    @app.get("/import/pending/<int:number>")
    def import_record(number):
        record = importing.get_waiting(g.db, _row(number))
        if record is None:
            flash({"text": "Esa obra ya estaba resuelta."})
            return redirect(url_for("import_pending"), code=303)
        query = request.args.get("q", record.item.title[: queries.MAX_QUERY])
        try:
            filters = Filters.parse({"q": query, "page": request.args.get("page", "1")})
        except ValueError as exc:
            abort(400, description=str(exc))
        results = queries.browse(g.db, filters) if filters.q else None
        return render_template(
            "import_record.html",
            record=record,
            filters=filters,
            results=results,
            shortcuts=queries.shortcuts(g.db, results.rows) if results else {},
        )

    @app.post("/import/pending/<int:number>")
    def import_resolve(number):
        data = request.form
        try:
            done = importing.resolve(
                g.db, _row(number), data.get("action", ""), data.get("entry", ""), data.get("state", "")
            )
        except library.InvalidProgress as exc:
            code = 409 if isinstance(exc, library.StaleProgress) else 400
            return refuse(str(exc), code, url_for("import_record", number=number))
        flash({"text": presentation.RESOLVED[done]})
        return redirect(url_for("import_pending"), code=303)

    return app


def _number(text: str | None) -> int:
    return int(text) if text and re.fullmatch("[0-9]{1,6}", text) else 0


def _row(number: int) -> int:
    """SQLite has no larger numbers than this."""
    return number if number < 2**63 else abort(404)


def _page() -> int:
    return max(1, _number(request.args.get("page")))
