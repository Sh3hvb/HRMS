"""Company set-up: departments, shifts, holidays, rules, users, backup and audit log."""
import io
import json
import sqlite3
import tempfile
import zipfile
from datetime import date, datetime
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_file, url_for
from werkzeug.security import generate_password_hash

from .. import db as dbm
from ..ui import F, crud, form_page, log, nm, read_form, roles, t
from .employees import DOC_TYPES

bp = Blueprint("admin", __name__)

WEEKDAYS = [("5", "Saturday"), ("6", "Sunday"), ("0", "Monday"), ("1", "Tuesday"), ("2", "Wednesday"),
            ("3", "Thursday"), ("4", "Friday")]
ROLES = [("admin", "System administrator"), ("hr", "HR"), ("finance", "Finance / payroll")]


def day_names(value):
    names = dict(WEEKDAYS)
    return "، ".join(t(names[d]) for d in value.split(",") if d in names)


crud(bp, "departments", "dept", "departments",
     [F("name_en", "Name (English)", required=True), F("name_ar", "Name (Arabic)", required=True)],
     [("Name", nm)], ("hr",), "Departments", "id")

crud(bp, "shifts", "shift", "shifts", [
    F("name_en", "Name (English)", required=True), F("name_ar", "Name (Arabic)", required=True),
    F("start", "Starts", "time", required=True, default="08:00"),
    F("end", "Ends", "time", required=True, default="16:00", help="Earlier than the start means a night shift"),
    F("grace", "Grace period (minutes)", "number", default=15),
    F("rest_days", "Weekly rest days", "multi", lambda: [(k, t(v)) for k, v in WEEKDAYS], default="4"),
], [("Name", nm), ("Starts", lambda r: r["start"]), ("Ends", lambda r: r["end"]),
    ("Grace period (minutes)", lambda r: r["grace"]), ("Weekly rest days", lambda r: day_names(r["rest_days"]))],
    ("hr",), "Shifts", "id")

crud(bp, "holidays", "holiday", "holidays", [
    F("date", "Date", "date", required=True), F("name_en", "Name (English)", required=True),
    F("name_ar", "Name (Arabic)", required=True),
], [("Date", lambda r: r["date"]), ("Name", nm)], ("hr",), "Official holidays", "date DESC")

crud(bp, "insurance-years", "ins", "insurance_years", [
    F("year", "Year", "number", required=True), F("min_wage", "Minimum insurable wage", "number", required=True),
    F("max_wage", "Maximum insurable wage", "number", required=True),
    F("emp_rate", "Employee share %", "number", required=True),
    F("co_rate", "Company share %", "number", required=True),
], [("Year", lambda r: r["year"]), ("Minimum insurable wage", lambda r: f"{r['min_wage']:,.0f}"),
    ("Maximum insurable wage", lambda r: f"{r['max_wage']:,.0f}"), ("Employee share %", lambda r: r["emp_rate"]),
    ("Company share %", lambda r: r["co_rate"])], ("admin",), "Social insurance by year", "year DESC")


def yes_no():
    return [("0", t("No")), ("1", t("Yes"))]


SETTINGS = [
    F("company_en", "Company name (English)", required=True),
    F("company_ar", "Company name (Arabic)", required=True),
    F("payroll_start_day", "Payroll month starts on day", "number",
      help="1 = calendar month. 21 = from the 21st of last month to the 20th"),
    F("attendance_from", "Count attendance from", "date", help="Days before this are never counted as absence"),
    F("sync_minutes", "Read fingerprint devices every (minutes)", "number"),
    F("days_per_month", "Days per month for daily rate", "number"),
    F("hours_per_day", "Working hours per day", "number"),
    F("deduction_base", "Absence, lateness and overtime are priced on", "select",
      lambda: [("basic", t("Basic salary")), ("gross", t("Basic + allowances"))]),
    F("absence_factor", "Days deducted for one absence day", "number"),
    F("late_rule", "Lateness deduction", "select", lambda: [
        ("minutes", t("Actual late minutes")), ("tiers", t("Fixed steps (below)")), ("none", t("No deduction"))]),
    F("late_tiers", "Lateness steps (minutes:days)", help="Example: 15:0.25, 30:0.5, 60:1"),
    F("penalty_cap_days", "Maximum penalty days per month", "number", help="Labour Law: 5 days"),
    F("auto_overtime", "Pay overtime automatically from fingerprint", "select", yes_no),
    F("min_overtime", "Ignore overtime shorter than (minutes)", "number"),
    F("ot_day", "Day overtime rate (× hour)", "number"), F("ot_night", "Night overtime rate (× hour)", "number"),
    F("ot_rest", "Rest day work rate (× hour)", "number"), F("ot_holiday", "Holiday work rate (× hour)", "number"),
    F("night_start", "Night starts", "time"), F("night_end", "Night ends", "time"),
    F("casual_limit", "Casual leave days per year", "number"),
    F("casual_max_consecutive", "Casual leave days in a row", "number"),
    F("tax_exemption", "Annual personal tax exemption", "number"),
    F("tax_brackets", "Tax brackets [upper limit, %]", "textarea", help="Change only when the tax law changes"),
    F("tax_phase_out", "Income levels that remove lower brackets", "textarea"),
    F("martyrs_rate", "Martyrs fund % of salary", "number"),
    F("health_rate", "Universal health insurance, employee %", "number",
      help="Keep 0 unless it applies in your governorate"),
    F("required_docs", "Required employee papers", "multi", lambda: [(k, t(v)) for k, v in DOC_TYPES]),
]


def check_settings(data):
    errors = []
    try:
        brackets = json.loads(data["tax_brackets"])
        phase = json.loads(data["tax_phase_out"])
        limits = [b[0] for b in brackets]
        assert limits[-1] is None and limits[:-1] == sorted(limits[:-1])
        assert all(len(b) == 2 and 0 <= float(b[1]) <= 100 for b in brackets)
        assert [float(x) for x in phase] == sorted(phase)
    except (ValueError, TypeError, AssertionError, IndexError, KeyError):
        errors.append(t("The tax tables are not valid"))
    for part in filter(None, (p.strip() for p in data["late_tiers"].split(","))):
        try:
            a, b = part.split(":")
            float(a), float(b)
        except ValueError:
            errors.append(t("Lateness steps must look like 15:0.25, 30:0.5"))
            break
    if not 1 <= data["payroll_start_day"] <= 28:
        errors.append(t("Payroll start day must be between 1 and 28"))
    if data["days_per_month"] <= 0 or data["hours_per_day"] <= 0:
        errors.append(t("Days per month and hours per day must be more than zero"))
    if not data["night_start"] or not data["night_end"]:
        errors.append(t("Enter when the night starts and ends"))
    return errors


@bp.route("/settings", methods=["GET", "POST"])
@roles("admin")
def settings():
    db = dbm.get_db()
    values = dbm.settings(db)
    if request.method == "POST":
        data, errors = read_form(SETTINGS)
        values = data
        errors += [] if errors else check_settings(data)
        if not errors:
            old = dbm.settings(db)
            changed = []
            for k, v in data.items():
                v = f"{v:g}" if isinstance(v, float) else str(v)
                if old.get(k) != v:
                    changed.append(k)
                dbm.set_setting(db, k, v)
            log("change settings", ", ".join(changed))
            db.commit()
            flash(t("Saved"))
            return redirect(url_for(".settings"))
        for e in errors:
            flash(e, "error")
    return form_page("Company rules", SETTINGS, values)


# ------------------------------------------------------------ users

@bp.route("/users")
@roles("admin")
def users():
    names = dict(ROLES)
    items = [{"cells": [u["username"], u["name"], t(names[u["role"]]), t("Active") if u["active"] else t("Stopped")],
              "edit": url_for(".user_edit", row_id=u["id"])}
             for u in dbm.get_db().execute("SELECT * FROM users ORDER BY id")]
    return render_template("list.html", title="Users", headers=["Username", "Name", "Role", "Status"], items=items,
                           add=url_for(".user_edit", row_id=0))


@bp.route("/users/<int:row_id>", methods=["GET", "POST"])
@roles("admin")
def user_edit(row_id):
    db = dbm.get_db()
    row = db.execute("SELECT * FROM users WHERE id=?", (row_id,)).fetchone() if row_id else None
    if row_id and not row:
        abort(404)
    fields = [F("username", "Username", required=True), F("name", "Name", required=True),
              F("role", "Role", "select", lambda: [(k, t(v)) for k, v in ROLES], required=True),
              F("password", "Password", "password", required=not row,
                help="Leave empty to keep the current one" if row else "At least 8 characters"),
              F("active", "Active", "checkbox")]
    values = dict(row) if row else {"role": "hr", "active": 1}
    if request.method == "POST":
        data, errors = read_form(fields)
        values = data
        password = data.pop("password", "")
        if password and len(password) < 8:
            errors.append(t("Password must be at least 8 characters"))
        if row and row["id"] == g.user["id"] and (data["role"] != "admin" or not data["active"]):
            errors.append(t("You cannot remove your own administrator access"))
        if not errors:
            if password:
                data["password"] = generate_password_hash(password)
            try:
                if row:
                    dbm.update(db, "users", row_id, data)
                else:
                    dbm.insert(db, "users", data)
                log("save user", data["username"])
                db.commit()
                flash(t("Saved"))
                return redirect(url_for(".users"))
            except sqlite3.IntegrityError:
                db.rollback()
                errors.append(t("This record already exists"))
        for e in errors:
            flash(e, "error")
    values = dict(values, password="")
    return form_page("Users", fields, values, back=url_for(".users"))


# ------------------------------------------------------------ backup and audit

@bp.route("/backup")
@roles("admin")
def backup():
    data = Path(current_app.config["DATA_DIR"])
    buf = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "hrms.db"
        target = sqlite3.connect(copy)
        dbm.get_db().backup(target)
        target.close()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(copy, "hrms.db")
            for f in (data / "uploads").iterdir():
                z.write(f, f"uploads/{f.name}")
    buf.seek(0)
    db = dbm.get_db()
    log("download backup")
    db.commit()
    return send_file(buf, as_attachment=True, download_name=f"hrms_backup_{date.today()}.zip",
                     mimetype="application/zip")


@bp.route("/audit")
@roles("admin")
def audit():
    rows = dbm.get_db().execute("SELECT * FROM audit ORDER BY id DESC LIMIT 500").fetchall()
    return render_template("list.html", title="Activity log", headers=["Time", "User", "Action", "Details"],
                           items=[{"cells": [r["at"], r["user"], r["action"], r["detail"]]} for r in rows])
