"""Vacations: manual entry, Excel import, approval and balances."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import calc, excel
from .. import db as dbm
from ..ui import F, crud, employee_options, form_page, lang, log, nm, options_from, read_form, roles, t

bp = Blueprint("leaves", __name__)


def add_leave(db, emp, leave_type, start, end, note, status, source):
    """Validate and insert one leave. Returns (errors, warnings)."""
    errors, warnings = [], []
    a, b = calc.parse_date(start), calc.parse_date(end)
    if b < a:
        return [t("End date is before start date")], []
    if (b - a).days > 366:
        return [t("Leave is longer than a year; check the dates")], []
    if emp["hire_date"] and start < emp["hire_date"]:
        return [t("Leave starts before the hire date")], []
    if db.execute("SELECT 1 FROM leaves WHERE employee_id=? AND status<>'rejected' AND start<=? AND end>=?",
                  (emp["id"], end, start)).fetchone():
        return [t("{code} already has a leave in these dates", code=emp["code"])], []
    days = calc.leave_days(db, emp, leave_type, a, b)
    if not days:
        return [t("These dates are all rest days or holidays")], []
    cfg = dbm.settings(db)
    if leave_type["uses_annual"]:
        bal = calc.leave_balance(db, emp, a.year)
        if days > bal["remaining"]:
            warnings.append(t("{code}: exceeds the annual balance ({left} days left)",
                              code=emp["code"], left=bal["remaining"]))
        if leave_type["code"] == "casual":
            if bal["casual"] + days > calc.num(cfg["casual_limit"], 7):
                warnings.append(t("{code}: casual leave limit for the year exceeded", code=emp["code"]))
            if days > calc.num(cfg["casual_max_consecutive"], 2):
                warnings.append(t("{code}: casual leave is limited to 2 consecutive days", code=emp["code"]))
    dbm.insert(db, "leaves", {
        "employee_id": emp["id"], "type_id": leave_type["id"], "start": start, "end": end, "days": days,
        "status": status, "note": note, "source": source, "created_by": g.user["username"],
        "created_at": dbm.now(), "decided_by": g.user["username"] if status == "approved" else ""})
    return errors, warnings


def statuses():
    return [("approved", t("Approved")), ("pending", t("Pending"))]


@bp.route("/leaves")
@roles("hr")
def index():
    db = dbm.get_db()
    status = request.args.get("status", "")
    month = request.args.get("month", "")
    sql = ("SELECT l.*, t.name_en AS type_en, t.name_ar AS type_ar, e.code, e.name_en, e.name_ar FROM leaves l"
           " JOIN leave_types t ON t.id=l.type_id JOIN employees e ON e.id=l.employee_id WHERE 1=1")
    args = []
    if status:
        sql += " AND l.status=?"
        args.append(status)
    if month:
        sql += " AND substr(l.start,1,7)<=? AND substr(l.end,1,7)>=?"
        args += [month, month]
    rows = db.execute(sql + " ORDER BY l.start DESC, l.id DESC LIMIT 1000", args).fetchall()
    return render_template("leaves.html", rows=rows, status=status, month=month)


@bp.route("/leaves/new", methods=["GET", "POST"])
@roles("hr")
def new():
    db = dbm.get_db()
    fields = [F("employee_id", "Employee", "select", employee_options(), required=True),
              F("type_id", "Leave type", "select", options_from("leave_types"), required=True),
              F("start", "From", "date", required=True), F("end", "To", "date", required=True),
              F("status", "Status", "select", statuses, required=True),
              F("note", "Notes", "textarea")]
    values = {"employee_id": request.args.get("employee_id", ""), "status": "approved",
              "start": date.today().isoformat(), "end": date.today().isoformat()}
    if request.method == "POST":
        data, errors = read_form(fields)
        values = data
        if not errors:
            emp = db.execute("SELECT * FROM employees WHERE id=?", (data["employee_id"],)).fetchone()
            kind = db.execute("SELECT * FROM leave_types WHERE id=?", (data["type_id"],)).fetchone()
            errors, warnings = add_leave(db, emp, kind, data["start"], data["end"], data["note"],
                                         data["status"], "manual")
            if not errors:
                log("add leave", f"{emp['code']} {data['start']}..{data['end']}")
                db.commit()
                for w in warnings:
                    flash(w, "error")
                warn_if_closed(db, data["start"], data["end"])
                flash(t("Saved"))
                return redirect(url_for(".index"))
        for e in errors:
            flash(e, "error")
    return form_page("Add vacation", fields, values, back=url_for(".index"))


def warn_if_closed(db, start, end):
    cfg = dbm.settings(db)
    for r in db.execute("SELECT month FROM payroll_runs WHERE status='approved'"):
        a, b = calc.period(r["month"], cfg["payroll_start_day"])
        if start <= b.isoformat() and end >= a.isoformat():
            flash(t("Payroll {month} is already approved; this change does not alter it.", month=r["month"]),
                  "error")


@bp.route("/leaves/<int:row_id>/<action>", methods=["POST"])
@roles("hr")
def decide(row_id, action):
    db = dbm.get_db()
    row = db.execute("SELECT * FROM leaves WHERE id=?", (row_id,)).fetchone() or abort(404)
    if action == "delete":
        db.execute("DELETE FROM leaves WHERE id=?", (row_id,))
    elif action == "approved" and db.execute(
            "SELECT 1 FROM leaves WHERE employee_id=? AND id<>? AND status='approved' AND start<=? AND end>=?",
            (row["employee_id"], row_id, row["end"], row["start"])).fetchone():
        flash(t("Another approved vacation covers these dates"), "error")
        return redirect(url_for(".index"))
    elif action in ("approved", "rejected"):
        dbm.update(db, "leaves", row_id, {"status": action, "decided_by": g.user["username"]})
    else:
        abort(404)
    log(f"leave {action}", f"#{row_id} employee {row['employee_id']} {row['start']}..{row['end']}")
    db.commit()
    warn_if_closed(db, row["start"], row["end"])
    flash(t("Saved"))
    return redirect(url_for(".index"))


COLUMNS = [("code", "Code", "الكود", True), ("type", "Leave type", "نوع الإجازة", True),
           ("start", "From", "من", True), ("end", "To", "إلى", True), ("note", "Notes", "ملاحظات", False)]


@bp.route("/leaves/template")
@roles("hr")
def template():
    return excel.template("vacations_template.xlsx", COLUMNS,
                          ["1001", "Annual leave", "2026-12-20", "2026-12-21", ""], lang() == "ar")


@bp.route("/leaves/import", methods=["GET", "POST"])
@roles("hr")
def import_():
    errors, done, notes = [], None, []
    if request.method == "POST":
        db = dbm.get_db()
        status = "pending" if request.form.get("pending") else "approved"
        try:
            rows = excel.read_rows(request.files["file"], COLUMNS)
        except Exception as exc:
            rows, errors = [], [str(exc)]
        types = {}
        for r in db.execute("SELECT * FROM leave_types"):
            for n in (r["code"], r["name_en"], r["name_ar"]):
                if n:
                    types[n.strip().lower()] = r
        count = 0
        for line, row in rows:
            try:
                emp = db.execute("SELECT * FROM employees WHERE code=?", (excel.text(row.get("code")),)).fetchone()
                if not emp:
                    raise excel.RowError(t("Unknown employee code"))
                kind = types.get(excel.text(row.get("type")).lower())
                if not kind:
                    raise excel.RowError(t("Unknown leave type"))
                start, end = excel.to_date(row.get("start")), excel.to_date(row.get("end"))
                if not start or not end:
                    raise excel.RowError(t("Both dates are required"))
                problems, warnings = add_leave(db, emp, kind, start, end, excel.text(row.get("note")),
                                               status, "excel")
                if problems:
                    raise excel.RowError("; ".join(problems))
                notes += warnings
                count += 1
            except excel.RowError as exc:
                errors.append(f"{t('Row')} {line}: {exc}")
        if errors:
            db.rollback()
        else:
            log("import leaves", str(count))
            db.commit()
            done = t("Imported {n} records", n=count)
            for w in notes:
                flash(w, "error")
    return render_template("import.html", title="Import vacations", errors=errors, done=done, pending_box=True,
                           template_url=url_for(".template"), back=url_for(".index"),
                           help="If any row has an error, nothing is saved. Fix the file and upload it again.")


@bp.route("/leaves/balances")
@roles("hr")
def balances():
    db = dbm.get_db()
    year = request.args.get("year", date.today().year, type=int)
    year = min(2100, max(2000, year))
    emps = db.execute("SELECT * FROM employees WHERE status='active' ORDER BY code").fetchall()
    rows = [(e, calc.leave_balance(db, e, year)) for e in emps]
    header = ["Code", "Name", "Entitlement", "Adjustment", "Used", "Of which casual", "Remaining"]
    cells = [[e["code"], nm(e), b["entitlement"], b["adjustment"], b["used"], b["casual"], b["remaining"]]
             for e, b in rows]
    if request.args.get("export"):
        return excel.simple(f"leave_balances_{year}.xlsx", [t(h) for h in header], cells, lang() == "ar")
    return render_template("list.html", title="Leave balances", headers=header,
                           items=[{"cells": c} for c in cells], note=str(year),
                           actions=[("Export to Excel", url_for(".balances", year=year, export=1)),
                                    ("Carry over / adjust", url_for(".adjust_list"))])


crud(bp, "leaves/adjustments", "adjust", "leave_adjustments", [
    F("employee_id", "Employee", "select", employee_options(False), required=True),
    F("year", "Year", "number", required=True, default=date.today().year),
    F("days", "Days (+ adds, − removes)", "signed", required=True), F("note", "Reason"),
], [("Employee", lambda r: _emp_name(r["employee_id"])), ("Year", lambda r: r["year"]),
    ("Days", lambda r: r["days"]), ("Reason", lambda r: r["note"])], ("hr",), "Balance adjustments")


def _emp_name(emp_id):
    r = dbm.get_db().execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    return f"{r['code']} - {nm(r)}" if r else ""


crud(bp, "leave-types", "type", "leave_types", [
    F("name_en", "Name (English)", required=True), F("name_ar", "Name (Arabic)", required=True),
    F("code", "Short code"), F("paid_percent", "Paid %", "number", default=100),
    F("uses_annual", "Taken from annual balance", "checkbox"),
    F("calendar_days", "Counts rest days and holidays", "checkbox"),
], [("Name", nm), ("Paid %", lambda r: r["paid_percent"]),
    ("Taken from annual balance", lambda r: "✓" if r["uses_annual"] else "—")], ("admin",), "Leave types", "id")
