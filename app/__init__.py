"""HRMS web application."""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from flask import Flask, abort, g, redirect, render_template, request, session, url_for

from . import db as dbm
from . import ui

ROOT = Path(__file__).resolve().parent.parent


def create_app(data_dir=None):
    data = Path(data_dir or os.environ.get("HRMS_DATA") or ROOT / "data")
    (data / "uploads").mkdir(parents=True, exist_ok=True)
    key_file = data / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))

    app = Flask(__name__)
    app.config.update(
        DATA_DIR=str(data), DB_PATH=str(data / "hrms.db"), SECRET_KEY=key_file.read_text(),
        MAX_CONTENT_LENGTH=20 * 1024 * 1024, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_NAME="hrms", PERMANENT_SESSION_LIFETIME=timedelta(hours=10),
    )
    dbm.init_db(app.config["DB_PATH"])
    app.teardown_appcontext(dbm.close_db)

    from .views import core, employees, attendance, leaves, entries, payroll, reports, admin
    for module in (core, employees, attendance, leaves, entries, payroll, reports, admin):
        app.register_blueprint(module.bp)

    @app.before_request
    def guard():
        g.user = None
        endpoint = request.endpoint or ""
        if endpoint == "static" or request.path.startswith("/iclock/"):
            return None
        db = dbm.get_db()
        if session.get("uid"):
            g.user = db.execute("SELECT * FROM users WHERE id=? AND active=1", (session["uid"],)).fetchone()
        session.setdefault("csrf", secrets.token_hex(16))
        if request.method == "POST" and not secrets.compare_digest(
                request.form.get("csrf", "").encode(), session["csrf"].encode()):
            abort(400, "Your session expired. Go back, reload the page and try again.")
        if endpoint == "core.set_lang":
            return None
        if not db.execute("SELECT 1 FROM users").fetchone():
            return None if endpoint == "core.setup" else redirect(url_for("core.setup"))
        if not g.user and endpoint != "core.login":
            return redirect(url_for("core.login"))
        return None

    @app.context_processor
    def inject():
        company = None
        if "db" in g:
            cfg = dbm.settings(g.db)
            company = cfg["company_ar"] if ui.lang() == "ar" else cfg["company_en"]
        return {"t": ui.t, "lang": ui.lang(), "nm": ui.nm, "can": ui.can, "company": company,
                "user": g.get("user"), "csrf": session.get("csrf", "")}

    @app.template_filter("money")
    def money_filter(v):
        return f"{v or 0:,.2f}"

    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(400)
    def error_page(err):
        g.setdefault("user", None)
        return render_template("error.html", code=err.code, message=err.description), err.code

    return app
