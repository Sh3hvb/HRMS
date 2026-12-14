"""First-run setup, sign in, language, dashboard."""
import time
from datetime import date, timedelta

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .. import calc
from .. import db as dbm
from ..ui import F, form_page, log, nm, t

bp = Blueprint("core", __name__)
_failures = {}


@bp.route("/setup", methods=["GET", "POST"])
def setup():
    db = dbm.get_db()
    if db.execute("SELECT 1 FROM users").fetchone():
        return redirect(url_for("core.login"))
    fields = [F("company_en", "Company name (English)", required=True),
              F("company_ar", "Company name (Arabic)", required=True),
              F("username", "Username", required=True),
              F("password", "Password", "password", required=True, help="At least 8 characters")]
    values = {}
    if request.method == "POST":
        values = {f.name: request.form.get(f.name, "").strip() for f in fields}
        password = request.form.get("password", "")
        if len(password) < 8 or not values["username"]:
            flash(t("Enter a username and a password of at least 8 characters"), "error")
        else:
            db.execute("INSERT INTO users(username,name,password,role) VALUES(?,?,?,'admin')",
                       (values["username"], values["username"], generate_password_hash(password)))
            dbm.set_setting(db, "company_en", values["company_en"] or "My Company")
            dbm.set_setting(db, "company_ar", values["company_ar"] or "شركتي")
            db.commit()
            flash(t("Account created. Sign in."))
            return redirect(url_for("core.login"))
    return form_page("Set up your HR system", fields, values, submit="Create account")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = dbm.get_db()
        name = request.form.get("username", "").strip()
        key = (current_app.config["DB_PATH"], request.remote_addr, name.lower())
        count, since = _failures.get(key, (0, 0))
        if count >= 8 and time.time() - since < 300:
            flash(t("Too many attempts. Wait five minutes."), "error")
            return render_template("login.html")
        user = db.execute("SELECT * FROM users WHERE username=? AND active=1", (name,)).fetchone()
        if user and check_password_hash(user["password"], request.form.get("password", "")):
            _failures.pop(key, None)
            language = session.get("lang", "en")
            session.clear()
            session.permanent = True
            session["uid"], session["lang"] = user["id"], language
            return redirect(url_for("core.dashboard"))
        _failures[key] = (count + 1 if time.time() - since < 300 else 1, time.time())
        flash(t("Wrong username or password"), "error")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    language = session.get("lang", "en")
    session.clear()
    session["lang"] = language
    return redirect(url_for("core.login"))


@bp.route("/lang/<code>")
def set_lang(code):
    session["lang"] = "ar" if code == "ar" else "en"
    nxt = request.args.get("next", "/")
    safe = nxt.startswith("/") and not nxt.startswith("//") and "\\" not in nxt
    return redirect(nxt if safe else "/")


@bp.route("/password", methods=["GET", "POST"])
def password():
    fields = [F("current", "Current password", "password", required=True),
              F("new", "New password", "password", required=True, help="At least 8 characters")]
    if request.method == "POST":
        db = dbm.get_db()
        if not check_password_hash(g.user["password"], request.form.get("current", "")):
            flash(t("Wrong current password"), "error")
        elif len(request.form.get("new", "")) < 8:
            flash(t("Password must be at least 8 characters"), "error")
        else:
            dbm.update(db, "users", g.user["id"], {"password": generate_password_hash(request.form["new"])})
            log("change password")
            db.commit()
            flash(t("Saved"))
            return redirect(url_for("core.dashboard"))
    return form_page("Change password", fields, {})


@bp.route("/")
def dashboard():
    db = dbm.get_db()
    cfg = dbm.settings(db)
    today = date.today()
    emps = db.execute("SELECT * FROM employees WHERE status='active'").fetchall()
    stats = {"headcount": len(emps), "present": 0, "late": 0, "leave": 0, "absent": 0}
    trend, absent_today = [], []
    if can_see_hr():
        cal = calc.Calendar(db, cfg, today - timedelta(days=14), today, today)
        for emp in emps:
            rec = cal.day(emp, today)
            if rec["status"] == "present" and (rec["in"] or emp["attendance_exempt"] or rec["out"]):
                stats["present"] += 1
                stats["late"] += 1 if rec["late"] else 0
            elif rec["status"] == "leave":
                stats["leave"] += 1
            elif rec["status"] == "future":
                stats["absent"] += 1
                absent_today.append(emp)
        for i in range(14, 0, -1):
            d = today - timedelta(days=i)
            recs = [cal.day(e, d)["status"] for e in emps]
            absent = recs.count("absent")
            if d in cal.data_days and (absent or "present" in recs):
                trend.append({"label": d.strftime("%d/%m"), "value": absent,
                              "pct": round(100 * absent / len(emps), 1) if emps else 0})

    soon = (today + timedelta(days=45)).isoformat()
    alerts = []
    for e in emps:
        for col, label in (("contract_end", "Contract ends"), ("probation_end", "Probation ends")):
            if e[col] and e[col] <= soon:
                if col == "probation_end" and e[col] < today.isoformat():
                    continue
                alerts.append((e[col], t(label), e))
    for r in db.execute("SELECT d.doc_type, d.expiry, e.* FROM documents d JOIN employees e ON e.id=d.employee_id"
                        " WHERE e.status='active' AND d.expiry<>'' AND d.expiry<=?", (soon,)):
        alerts.append((r["expiry"], t("Document expires"), r))
    alerts.sort(key=lambda a: a[0])
    pending = db.execute("SELECT COUNT(*) FROM leaves WHERE status='pending'").fetchone()[0]
    pins = {calc.pin_of(e) for e in db.execute("SELECT * FROM employees")}
    unmatched = [r[0] for r in db.execute("SELECT DISTINCT pin FROM punches") if r[0] not in pins]
    depts = db.execute("SELECT d.*, COUNT(e.id) AS n FROM departments d JOIN employees e ON e.department_id=d.id"
                       " AND e.status='active' GROUP BY d.id ORDER BY n DESC").fetchall()
    return render_template("dashboard.html", stats=stats, trend=trend, absent_today=absent_today[:30],
                           alerts=alerts[:25], pending=pending, unmatched=unmatched, depts=depts,
                           today=today.isoformat(), nm=nm)


def can_see_hr():
    return g.user["role"] in ("admin", "hr")
