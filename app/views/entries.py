"""Penalties, bonuses, overtime, permissions (manual or Excel) and loans."""
from datetime import date

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .. import excel
from .. import db as dbm
from ..ui import F, crud, employee_options, form_page, lang, log, nm, read_form, roles, t
from .leaves import warn_if_closed

bp = Blueprint("entries", __name__)

GROUPS = {
    "penalties": {
        "title": "Penalties",
        "types": {"penalty_days": ("penalty", "days", "Penalty: days of salary"),
                  "penalty_amount": ("penalty", "amount", "Penalty: amount"),
                  "warning": ("penalty", "warning", "Written warning")},
    },
    "adjustments": {
        "title": "Bonuses and overtime",
        "types": {"bonus_amount": ("bonus", "amount", "Bonus: amount"),
                  "bonus_days": ("bonus", "days", "Bonus: days"),
                  "deduction_amount": ("deduction", "amount", "Other deduction: amount"),
                  "ot_day": ("overtime", "hours_day", "Overtime hours (day)"),
                  "ot_night": ("overtime", "hours_night", "Overtime hours (night)"),
                  "ot_rest": ("overtime", "hours_rest", "Work on rest day (hours)"),
                  "ot_holiday": ("overtime", "hours_holiday", "Work on holiday (hours)"),
                  "permission": ("permission", "hours", "Permission (hours excused)")},
    },
}


def label_of(category, unit):
    for group in GROUPS.values():
        for c, u, label in group["types"].values():
            if (c, u) == (category, unit):
                return t(label)
    return category


def group_or_404(name):
    return GROUPS.get(name) or abort(404)


def add_entry(db, emp, group, key, day, value, reason, source):
    category, unit, _ = group["types"][key]
    if unit == "warning":
        value = 0
    elif value <= 0:
        return [t("The value must be more than zero")], []
    limits = {"days": 31, "hours": 24, "hours_day": 24, "hours_night": 24, "hours_rest": 24, "hours_holiday": 24}
    if value > limits.get(unit, 10_000_000):
        return [t("The value is too large")], []
    if category == "penalty" and not reason:
        return [t("A penalty needs a reason")], []
    if db.execute("SELECT 1 FROM entries WHERE employee_id=? AND date=? AND category=? AND unit=? AND value=?"
                  " AND COALESCE(reason,'')=? AND status='active'",
                  (emp["id"], day, category, unit, value, reason)).fetchone():
        return [t("{code}: this record is already entered", code=emp["code"])], []
    warnings = []
    if category == "penalty" and unit == "days":
        cap = float(dbm.settings(db)["penalty_cap_days"] or 5)
        total = db.execute("SELECT COALESCE(SUM(value),0) FROM entries WHERE employee_id=? AND category='penalty'"
                           " AND unit='days' AND status='active' AND substr(date,1,7)=?",
                           (emp["id"], day[:7])).fetchone()[0]
        if total + value > cap:
            warnings.append(t("{code}: penalties pass {cap} days this month. Payroll deducts {cap} days at most.",
                              code=emp["code"], cap=f"{cap:g}"))
    dbm.insert(db, "entries", {
        "employee_id": emp["id"], "date": day, "category": category, "unit": unit, "value": value,
        "reason": reason, "source": source, "status": "active", "created_by": g.user["username"],
        "created_at": dbm.now()})
    return [], warnings


@bp.route("/records/<name>")
@roles("hr")
def index(name):
    group = group_or_404(name)
    db = dbm.get_db()
    month = request.args.get("month", date.today().strftime("%Y-%m"))
    cats = sorted({c for c, _, _ in group["types"].values()})
    sql = ("SELECT x.*, e.code, e.name_en, e.name_ar FROM entries x JOIN employees e ON e.id=x.employee_id"
           f" WHERE x.status='active' AND x.category IN ({','.join('?' * len(cats))})")
    args = list(cats)
    if month:
        sql += " AND substr(x.date,1,7)=?"
        args.append(month)
    rows = db.execute(sql + " ORDER BY x.date DESC, x.id DESC LIMIT 2000", args).fetchall()
    if request.args.get("export"):
        return excel.simple(f"{name}_{month}.xlsx",
                            [t(h) for h in ("Date", "Code", "Name", "Type", "Value", "Reason")],
                            [[r["date"], r["code"], nm(r), label_of(r["category"], r["unit"]), r["value"],
                              r["reason"]] for r in rows], lang() == "ar")
    return render_template("records.html", name=name, group=group, rows=rows, month=month, label_of=label_of)


@bp.route("/records/<name>/new", methods=["GET", "POST"])
@roles("hr")
def new(name):
    group = group_or_404(name)
    db = dbm.get_db()
    fields = [F("employee_id", "Employee", "select", employee_options(), required=True),
              F("kind", "Type", "select", lambda: [(k, t(v[2])) for k, v in group["types"].items()], required=True),
              F("date", "Date", "date", required=True),
              F("value", "Value", "number", help="Days, amount or hours, according to the type"),
              F("reason", "Reason", "textarea")]
    values = {"employee_id": request.args.get("employee_id", ""), "date": date.today().isoformat()}
    if request.method == "POST":
        data, errors = read_form(fields)
        values = data
        if not errors:
            emp = db.execute("SELECT * FROM employees WHERE id=?", (data["employee_id"],)).fetchone()
            errors, warnings = add_entry(db, emp, group, data["kind"], data["date"], data["value"],
                                         data["reason"], "manual")
            if not errors:
                log("add record", f"{emp['code']} {data['kind']} {data['value']} {data['date']}")
                db.commit()
                for w in warnings:
                    flash(w, "error")
                warn_if_closed(db, data["date"], data["date"])
                flash(t("Saved"))
                return redirect(url_for(".index", name=name, month=data["date"][:7]))
        for e in errors:
            flash(e, "error")
    note = ""
    if name == "penalties":
        note = t("Before a penalty: tell the employee in writing, hear them and keep the investigation record.")
    return form_page(group["title"], fields, values, back=url_for(".index", name=name), note=note)


@bp.route("/records/<name>/<int:row_id>/cancel", methods=["POST"])
@roles("hr")
def cancel(name, row_id):
    group_or_404(name)
    db = dbm.get_db()
    row = db.execute("SELECT * FROM entries WHERE id=?", (row_id,)).fetchone() or abort(404)
    dbm.update(db, "entries", row_id, {"status": "cancelled"})
    log("cancel record", f"#{row_id} employee {row['employee_id']} {row['category']} {row['value']}")
    db.commit()
    warn_if_closed(db, row["date"], row["date"])
    flash(t("Cancelled"))
    return redirect(url_for(".index", name=name, month=row["date"][:7]))


COLUMNS = [("code", "Code", "الكود", True), ("date", "Date", "التاريخ", True), ("kind", "Type", "النوع", True),
           ("value", "Value", "القيمة", True), ("reason", "Reason", "السبب", False)]


@bp.route("/records/<name>/template")
@roles("hr")
def template(name):
    group = group_or_404(name)
    wb_example = ["1001", "2026-12-01", list(group["types"])[0], 1, "Reason"]
    from openpyxl import Workbook
    wb = Workbook()
    header = [f"{en} | {ar}" for _, en, ar, _ in COLUMNS]
    excel.sheet(wb, "Data", header, [], lang() == "ar", first=True)
    excel.sheet(wb, "Example", header, [wb_example], lang() == "ar")
    excel.sheet(wb, "Types", ["Type | النوع", "Meaning | المعنى"],
                [[k, t(v[2])] for k, v in group["types"].items()], lang() == "ar")
    return excel.send(wb, f"{name}_template.xlsx")


@bp.route("/records/<name>/import", methods=["GET", "POST"])
@roles("hr")
def import_(name):
    group = group_or_404(name)
    errors, done, notes = [], None, []
    if request.method == "POST":
        from ..i18n import AR
        db = dbm.get_db()
        try:
            rows = excel.read_rows(request.files["file"], COLUMNS)
        except Exception as exc:
            rows, errors = [], [str(exc)]
        kinds = {}
        for k, (_, _, label) in group["types"].items():
            for alias in (k, label, AR.get(label, label)):
                kinds[alias.strip().lower()] = k
        count = 0
        for line, row in rows:
            try:
                emp = db.execute("SELECT * FROM employees WHERE code=?", (excel.text(row.get("code")),)).fetchone()
                if not emp:
                    raise excel.RowError(t("Unknown employee code"))
                kind = kinds.get(excel.text(row.get("kind")).lower())
                if not kind:
                    raise excel.RowError(t("Unknown type (see the Types sheet in the template)"))
                day = excel.to_date(row.get("date"))
                if not day:
                    raise excel.RowError(t("Date is required"))
                problems, warnings = add_entry(db, emp, group, kind, day, excel.to_number(row.get("value")),
                                               excel.text(row.get("reason")), "excel")
                if problems:
                    raise excel.RowError("; ".join(problems))
                notes += warnings
                count += 1
            except excel.RowError as exc:
                errors.append(f"{t('Row')} {line}: {exc}")
        if errors:
            db.rollback()
        else:
            log(f"import {name}", str(count))
            db.commit()
            done = t("Imported {n} records", n=count)
            for w in notes:
                flash(w, "error")
    return render_template("import.html", title=group["title"], errors=errors, done=done,
                           template_url=url_for(".template", name=name), back=url_for(".index", name=name),
                           help="If any row has an error, nothing is saved. Fix the file and upload it again.")


# ------------------------------------------------------------ loans

def _emp_name(emp_id):
    r = dbm.get_db().execute("SELECT * FROM employees WHERE id=?", (emp_id,)).fetchone()
    return f"{r['code']} - {nm(r)}" if r else ""


def _paid(loan_id):
    return dbm.get_db().execute(
        "SELECT COALESCE(SUM(p.amount),0) FROM loan_payments p JOIN payroll_runs r ON r.id=p.run_id"
        " WHERE p.loan_id=? AND r.status='approved'", (loan_id,)).fetchone()[0]


crud(bp, "loans", "loan", "loans", [
    F("employee_id", "Employee", "select", employee_options(False), required=True),
    F("date", "Date", "date", required=True, default=date.today().isoformat()),
    F("amount", "Loan amount", "number", required=True),
    F("installment", "Monthly installment", "number", required=True),
    F("start_month", "First deduction month", "month", required=True, default=date.today().strftime("%Y-%m")),
    F("status", "Status", "select", lambda: [("active", t("Active")), ("stopped", t("Stopped"))],
      required=True, default="active"),
    F("note", "Notes"),
], [("Employee", lambda r: _emp_name(r["employee_id"])), ("Loan amount", lambda r: f"{r['amount']:,.2f}"),
    ("Monthly installment", lambda r: f"{r['installment']:,.2f}"),
    ("Paid", lambda r: f"{_paid(r['id']):,.2f}"),
    ("Remaining", lambda r: f"{r['amount'] - _paid(r['id']):,.2f}"),
    ("Status", lambda r: t("Active") if r["status"] == "active" else t("Stopped"))],
    ("hr", "finance"), "Loans and advances")
