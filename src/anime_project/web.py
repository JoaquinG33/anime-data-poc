"""Local HTML views. No JSON API or outbound requests while browsing."""

from __future__ import annotations

import re
import secrets
import sqlite3
from pathlib import Path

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

from . import library, presentation, queries
from .queries import Filters

ENTRY = re.compile(r"ani_[a-f0-9]{12}")
HOST = re.compile(r"(?:127\.0\.0\.1|localhost)(?::[0-9]{1,5})?")
ERRORS = {
    400: "No pudimos interpretar la solicitud. Revisa los filtros y vuelve a intentarlo.",
    403: "El formulario ya no es válido. Recarga la página y vuelve a intentarlo.",
    404: "Esta ficha o página no está disponible en la copia actual.",
    405: "Usa los controles de la ficha para cambiar tu lista.",
    413: "La solicitud es demasiado grande. Prueba con un texto más corto.",
    503: "No se pudo abrir la base local. Comprueba los permisos y vuelve a intentarlo.",
}
MESSAGES = {
    "planned": "Guardado en Por ver.",
    "watching": "Progreso guardado.",
    "completed": "Marcado como completado.",
    "removed": "Se quitó de tu lista.",
}


def _filters(is_list: bool) -> Filters:
    try:
        return Filters.parse(request.args, library=is_list)
    except ValueError as exc:
        abort(400, description=str(exc))


def _context(filters: Filters, is_list: bool) -> dict:
    def results_url(**changes):
        return url_for("watchlist" if is_list else "catalog", **filters.params(**changes))

    def entry_url(eid, anchor=None):
        return url_for(
            "entry", eid=eid, origin="list" if is_list else None, _anchor=anchor, **filters.params()
        )

    def post_url(eid):
        return url_for("update", eid=eid, origin="list" if is_list else None, **filters.params())

    return {
        "filters": filters,
        "is_list": is_list,
        "results_url": results_url,
        "entry_url": entry_url,
        "post_url": post_url,
    }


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
    app.jinja_env.globals.update(
        kinds=queries.KINDS,
        quarters=queries.QUARTERS,
        max_query=queries.MAX_QUERY,
        states=library.STATES,
        notes=presentation.NOTES,
        fields=presentation.FIELDS,
        display_title=presentation.display_title,
    )
    app.jinja_env.filters.update(
        number=presentation.number,
        date_es=presentation.readable_date,
        glyph=presentation.glyph,
        future=presentation.future,
        fact_value=presentation.fact_value,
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
            if request.mimetype != "application/x-www-form-urlencoded":
                abort(400)
            token = request.form.get("csrf", "")
            if not token.isascii() or not token or not secrets.compare_digest(token, session.get("csrf", "")):
                abort(403)
        if request.endpoint in {"static", "favicon", None}:
            return
        g.db = library.connect(root)
        g.edition = g.db.execute("SELECT * FROM edition").fetchone()
        g.totals = library.totals(g.db)
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)

    @app.teardown_appcontext
    def close_database(_error):
        if db := g.pop("db", None):
            db.close()

    @app.after_request
    def protect(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; "
            "form-action 'self'; frame-ancestors 'none'; base-uri 'none'"
        )
        # A stricter "no-referrer" makes browsers send Origin: null on local POSTs.
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        status = error.code or 500
        if not HOST.fullmatch(request.headers.get("Host", "")):
            return "Servidor local. Usa 127.0.0.1.", 400
        message = ERRORS.get(status, "No pudimos abrir esta página. Inténtalo de nuevo.")
        return render_template("error.html", message=message, status=status), status

    @app.errorhandler(UnsafeUpdate)
    @app.errorhandler(sqlite3.Error)
    @app.errorhandler(OSError)
    def storage_error(error):
        app.logger.warning("Local storage error: %s", type(error).__name__)
        return render_template("error.html", message=ERRORS[503], status=503), 503

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    def listings(is_list: bool):
        filters = _filters(is_list)
        results = queries.browse(g.db, filters, library=is_list)
        order = dict(queries.SORTS)
        if is_list:
            order = {"": "Actividad reciente", **order}
        elif filters.q:
            order = {"": "Relevancia", **order}
        if (is_list or filters.kind not in {"", "tv"}) and filters.sort != "seasons":
            order.pop("seasons")
        selected = filters.sort or ("" if "" in order else next(iter(order)))
        return render_template(
            "list.html",
            results=results,
            order=order,
            selected=selected,
            years=queries.years(g.db),
            shortcuts=queries.shortcuts(g.db, results.rows),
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
            **_context(_filters(is_list), is_list),
        )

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
        context = _context(filters, is_list)
        data = request.form
        action = data.get("action", "")
        on_detail = data.get("return_page") == "entry"
        target = context["entry_url"](eid) if on_detail else context["results_url"]()
        try:
            raw = data.get("seen", "0")
            if not re.fullmatch("[0-9]{1,6}", raw):
                raise library.InvalidProgress("Escribe un número entero de episodios entre 0 y 999999.")
            if action == "remove" and data.get("confirm") != "yes":
                raise library.InvalidProgress("Confirma que quieres quitar la ficha de tu lista.")
            if action == "save" and "seen" not in data:
                raise library.InvalidProgress("Indica cuántos episodios viste.")
            status = library.change(
                g.db,
                eid,
                action,
                data.get("revision", ""),
                state=data.get("state", ""),
                seen=int(raw),
                edition=data.get("edition", ""),
            )
        except library.InvalidProgress as exc:
            code = 409 if isinstance(exc, library.StaleProgress) else 400
            return render_template("error.html", message=str(exc), status=code, back=target), code
        flash(MESSAGES[status])
        if not on_detail and action != "remove" and not (filters.state and status != filters.state):
            target += "#row-" + eid
        return redirect(target, code=303)

    return app
