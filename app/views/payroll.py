"""Monthly payroll: calculate, review, approve, payslips and Excel."""
import json
from datetime import date, datetime

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from openpyxl import Workbook

from .. import calc, excel
from .. import db as dbm
from ..ui import lang, log, nm, roles, t

bp = Blueprint("payroll", __name__)

COLUMNS = [
    ("basic", "Basic"), ("allowances", "Allowances"), ("overtime", "Overtime"), ("bonus", "Bonus"),
    ("absence_deduction", "Absence"), ("unpaid_deduction", "Unpaid leave"),
    ("late_deduction", "Late / early"), ("penalty_deduction", "Penalties"), ("gross", "Gross"),
    ("insurance", "Insurance"), ("tax", "Income tax"), ("martyrs", "Martyrs fund"),
    ("health", "Health insurance"), ("other_deduction", "Other deductions"), ("loan", "Loans"),
    ("net", "Net salary"), ("employer_insurance", "Company insurance share"),
]
WARNINGS = {
    "penalty_capped": "Penalties capped at the monthly limit",
    "loan_partial": "Loan installment only partly deducted",
    "negative_net": "Net salary is negative",
    "no_attendance_data": "Some days have no attendance data (not counted as absence)",
    "missing_punch": "Has days with one punch only",
    "no_salary": "Basic salary is zero",
}


def lines_of(db, run):
    rows = db.execute("SELECT * FROM payroll_lines WHERE run_id=? ORDER BY id", (run["id"],)).fetchall()
    return [(r["employee_id"], json.loads(r["data"])) for r in rows]


def get_run(run_id):
    return dbm.get_db().execute("SELECT * FROM payroll_runs WHERE id=?", (run_id,)).fetchone() or abort(404)


@bp.route("/payroll")
@roles("hr", "finance")
def index():
    db = dbm.get_db()
    runs = []
    for r in db.execute("SELECT * FROM payroll_runs ORDER BY month DESC"):
        lines = [d for _, d in lines_of(db, r)]
        runs.append((r, len(lines), sum(x["net"] for x in lines),
                     sum(x["net"] + x["insurance"] + x["tax"] + x["martyrs"] + x["health"] + x["loan"]
                         + x["employer_insurance"] for x in lines)))
    return render_template("payroll.html", runs=runs, month=date.today().strftime("%Y-%m"))


@bp.route("/payroll/calculate", methods=["POST"])
@roles("hr", "finance")
def calculate():
    db = dbm.get_db()
    month = request.form.get("month", "")
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError:
        abort(400)
    run = db.execute("SELECT * FROM payroll_runs WHERE month=?", (month,)).fetchone()
    if run and run["status"] == "approved":
        flash(t("This month is approved. Reopen it before recalculating."), "error")
        return redirect(url_for(".view", run_id=run["id"]))
    cfg = dbm.settings(db)
    lines = calc.run_payroll(db, cfg, month)
    if run:
        run_id = run["id"]
        db.execute("DELETE FROM payroll_lines WHERE run_id=?", (run_id,))
        db.execute("DELETE FROM loan_payments WHERE run_id=?", (run_id,))
        dbm.update(db, "payroll_runs", run_id, {"created_at": dbm.now(), "created_by": g.user["username"]})
    else:
        run_id = dbm.insert(db, "payroll_runs", {"month": month, "status": "draft", "created_at": dbm.now(),
                                                 "created_by": g.user["username"]})
    for emp_id, data in lines:
        dbm.insert(db, "payroll_lines", {"run_id": run_id, "employee_id": emp_id,
                                         "data": json.dumps(data, ensure_ascii=False)})
        for loan_id, amount in data["loan_parts"]:
            dbm.insert(db, "loan_payments", {"loan_id": loan_id, "run_id": run_id, "amount": amount})
    log("calculate payroll", f"{month}: {len(lines)}")
    db.commit()
    if calc.period(month, cfg["payroll_start_day"])[1] >= date.today():
        flash(t("This period has not ended yet; recalculate after it ends."), "error")
    return redirect(url_for(".view", run_id=run_id))


@bp.route("/payroll/<int:run_id>")
@roles("hr", "finance")
def view(run_id):
    db = dbm.get_db()
    run = get_run(run_id)
    cfg = dbm.settings(db)
    lines = lines_of(db, run)
    totals = {k: sum(d[k] for _, d in lines) for k, _ in COLUMNS}
    start, end = calc.period(run["month"], cfg["payroll_start_day"])
    pending = db.execute("SELECT COUNT(*) FROM leaves WHERE status='pending' AND start<=? AND end>=?",
                         (end.isoformat(), start.isoformat())).fetchone()[0]
    shown = [c for c in COLUMNS if c[0] != "health" or totals["health"]]
    return render_template("run.html", run=run, lines=lines, totals=totals, columns=shown,
                           warnings=WARNINGS, start=start, end=end, pending=pending)


@bp.route("/payroll/<int:run_id>/<action>", methods=["POST"])
@roles("finance")
def decide(run_id, action):
    db = dbm.get_db()
    run = get_run(run_id)
    if action == "approve":
        dbm.update(db, "payroll_runs", run_id, {"status": "approved", "approved_by": g.user["username"],
                                                "approved_at": dbm.now()})
    elif action == "reopen":
        dbm.update(db, "payroll_runs", run_id, {"status": "draft", "approved_by": "", "approved_at": ""})
    elif action == "delete" and run["status"] == "draft":
        db.execute("DELETE FROM payroll_runs WHERE id=?", (run_id,))
    else:
        abort(400)
    log(f"payroll {action}", run["month"])
    db.commit()
    flash(t("Saved"))
    return redirect(url_for(".index") if action == "delete" else url_for(".view", run_id=run_id))


@bp.route("/payroll/<int:run_id>/payslips")
@roles("hr", "finance")
def payslips(run_id):
    db = dbm.get_db()
    run = get_run(run_id)
    lines = lines_of(db, run)
    only = request.args.get("employee", type=int)
    if only:
        lines = [x for x in lines if x[0] == only]
    depts = {r["id"]: nm(r) for r in db.execute("SELECT * FROM departments")}
    return render_template("payslips.html", run=run, lines=lines, depts=depts)


@bp.route("/payroll/<int:run_id>/excel")
@roles("hr", "finance")
def export(run_id):
    db = dbm.get_db()
    run = get_run(run_id)
    lines = [d for _, d in lines_of(db, run)]
    rtl = lang() == "ar"
    name = lambda d: (d["name_ar"] or d["name_en"]) if rtl else (d["name_en"] or d["name_ar"])
    wb = Workbook()
    header = [t("Code"), t("Name")] + [t(label) for _, label in COLUMNS]
    ws = excel.sheet(wb, t("Payroll"), header, [[d["code"], name(d)] + [d[k] for k, _ in COLUMNS] for d in lines],
                     rtl, first=True)
    for row in ws.iter_rows(min_row=2, min_col=3):
        for cell in row:
            cell.number_format = "#,##0.00"
    excel.sheet(wb, t("Bank transfer"), [t("Code"), t("Name"), t("Bank"), t("Bank account / IBAN"), t("Net salary")],
                [[d["code"], name(d), d["bank_name"], d["bank_account"], d["net"]] for d in lines], rtl)
    excel.sheet(wb, t("Social insurance"),
                [t("Code"), t("Name"), t("Insurance number"), t("National ID"), t("Insurable wage"),
                 t("Insurance"), t("Company insurance share")],
                [[d["code"], name(d), d["insurance_no"], d["national_id"], d["insurable_wage"], d["insurance"],
                  d["employer_insurance"]] for d in lines if d["insurable_wage"]], rtl)
    log("export payroll", run["month"])
    db.commit()
    return excel.send(wb, f"payroll_{run['month']}.xlsx")
